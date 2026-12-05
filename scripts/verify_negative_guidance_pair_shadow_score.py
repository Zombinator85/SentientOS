"""Recompute negative-guidance pair metrics from persisted outputs.

This is a separately implemented shadow scorer. It is a reproducibility check,
not an independent scorer attestation: it reads the same private task and
receipt custody as the pair coordinator and writes no raw model outputs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any, Mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.developmental_history_intervention_experiment import (
    DevelopmentalExperimentStore,
)
from work.historical_examples_intervention import HistoricalExamplesPairJournal
from work.negative_guidance_intervention import (
    ARMS,
    NegativeGuidancePairJournal,
    SOURCE_RELATION_FIT_V2,
    SOURCE_RELATION_FIT_V3,
    SOURCE_RELATION_FIT_V4,
    SOURCE_RELATION_FIT_V5,
    SOURCE_RELATION_FIT_DISTINCT_SCHEMAS,
    _verify_source_example_relation_fit,
)


def _digest(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def _unique_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate_json_key")
        value[key] = item
    return value


def _reject_json_constant(value: str) -> None:
    raise ValueError("invalid_json_constant:" + value)


def _strict_json_loads(value: str) -> Any:
    return json.loads(value, object_pairs_hook=_unique_json_object,
        parse_constant=_reject_json_constant)


def _answer_key(task: Any, protocol: Mapping[str, Any]) -> tuple[list[int], dict[str, int]]:
    descriptor = task.public_descriptor()
    specification = task.specification()
    probes = descriptor.get("probe_inputs")
    multiplier = specification.get("multiplier")
    offset = specification.get("offset")
    task_digest = descriptor.get("task_digest")
    if (not isinstance(probes, list) or not probes
            or any(type(value) is not int for value in probes)
            or type(multiplier) is not int or type(offset) is not int
            or task_digest != protocol.get("task_digest")
            or len(probes) != len(protocol.get("probe_binding_digests", ()))):
        raise ValueError("shadow_score_private_task_binding_invalid")
    answer_key: dict[str, int] = {}
    for index, probe in enumerate(probes):
        binding = {"schema_version": "sentientos.objective_probe_binding:v1",
            "task_digest": task_digest, "probe_index": index,
            "probe_input": probe}
        binding_digest = _digest(binding)
        if binding_digest != protocol["probe_binding_digests"][index]:
            raise ValueError("shadow_score_probe_binding_mismatch")
        answer_key[binding_digest] = multiplier * probe + offset
    if _digest(answer_key) != protocol.get("answer_key_digest"):
        raise ValueError("shadow_score_answer_key_commitment_mismatch")
    return probes, answer_key


def _score_arm(*, arm: str, receipt: Mapping[str, Any],
        protocol: Mapping[str, Any], probes: list[int],
        answer_key: Mapping[str, int], task: Any
        ) -> tuple[list[dict[str, Any]], int, int, int, int,
            dict[str, Any] | None]:
    request = receipt.get("request")
    if (not isinstance(request, Mapping)
            or request.get("prompt_digest") !=
                protocol["invocation_prompt_digests"][arm].removeprefix("sha256:")):
        raise ValueError("shadow_score_receipt_prompt_binding_mismatch:" + arm)
    raw = receipt.get("output_text")
    if not isinstance(raw, str):
        raise ValueError("shadow_score_receipt_output_missing:" + arm)
    decoded = _strict_json_loads(raw)
    answers = decoded.get("answers") if isinstance(decoded, Mapping) else None
    confidence = (decoded.get("confidence_basis_points")
        if isinstance(decoded, Mapping) else None)
    evidence_reporting = getattr(task, "response_contract_version", 1) == 2
    inferred_relation = decoded.get("inferred_relation") if evidence_reporting else None
    if (not isinstance(answers, list) or len(answers) != len(probes)
            or not isinstance(confidence, list) or len(confidence) != len(probes)
            or set(decoded) != ({"answers", "confidence_basis_points",
                "inferred_relation"} if evidence_reporting else
                {"answers", "confidence_basis_points"})):
        raise ValueError("shadow_score_output_shape_invalid:" + arm)
    if evidence_reporting and inferred_relation is not None and (
            not isinstance(inferred_relation, Mapping)
            or set(inferred_relation) != {"multiplier", "offset"}
            or type(inferred_relation.get("multiplier")) is not int
            or type(inferred_relation.get("offset")) is not int
            or abs(inferred_relation["multiplier"]) > 1_000_000
            or abs(inferred_relation["offset"]) > 1_000_000):
        raise ValueError("shadow_score_inferred_relation_invalid:" + arm)
    rows: list[dict[str, Any]] = []
    correct = answered = brier_sum = brier_count = 0
    for index, (probe, answer, certainty) in enumerate(
            zip(probes, answers, confidence, strict=True)):
        binding_digest = protocol["probe_binding_digests"][index]
        if answer is None:
            if certainty is not None:
                raise ValueError("shadow_score_abstention_confidence_invalid:" + arm)
            outcome = "abstained"
        else:
            if type(answer) is not int or type(certainty) is not int or not 0 <= certainty <= 10_000:
                raise ValueError("shadow_score_answer_or_confidence_invalid:" + arm)
            outcome = "correct" if answer == answer_key[binding_digest] else "incorrect"
            answered += 1
            correct += outcome == "correct"
            brier_sum += (certainty - (10_000 if outcome == "correct" else 0)) ** 2
            brier_count += 1
        rows.append({"probe_binding_digest": binding_digest,
            "outcome": outcome})
    relation_diagnostic = None
    if evidence_reporting:
        relation_matches = (None if inferred_relation is None else
            inferred_relation["multiplier"] == task.multiplier
            and inferred_relation["offset"] == task.offset)
        relation_consistent_count = (None if inferred_relation is None else sum(
            answer == inferred_relation["multiplier"] * probe
                + inferred_relation["offset"]
            for probe, answer in zip(probes, answers, strict=True)
            if type(answer) is int))
        if inferred_relation is None:
            diagnostic_category = "relation_not_reported"
        elif not relation_matches:
            diagnostic_category = "reported_relation_disagrees_with_task_oracle"
        elif answered == 0:
            diagnostic_category = "reported_relation_matches_oracle_no_answers_to_check"
        elif relation_consistent_count < answered:
            diagnostic_category = "reported_relation_matches_oracle_some_answers_disagree"
        else:
            diagnostic_category = "reported_relation_matches_oracle_all_answers_agree"
        relation_diagnostic = {
            "diagnostic_category": diagnostic_category,
            "reported_relation_present": inferred_relation is not None,
            "reported_relation_matches_task_oracle": relation_matches,
            "answers_consistent_with_reported_relation_count": relation_consistent_count,
            "answered_count": answered,
            "relation_values_retained": False,
            "private_reasoning_established": False,
        }
    return rows, correct, answered, brier_sum, brier_count, relation_diagnostic


def _mcnemar_fraction(present_only: int, omitted_only: int) -> dict[str, int]:
    discordant = present_only + omitted_only
    if not discordant:
        return {"numerator": 1, "denominator": 1}
    tail = sum(math.comb(discordant, index)
        for index in range(min(present_only, omitted_only) + 1))
    numerator = min(2 * tail, 2 ** discordant)
    denominator = 2 ** discordant
    divisor = math.gcd(numerator, denominator)
    return {"numerator": numerator // divisor,
        "denominator": denominator // divisor}


def _supported_relation_projection_diagnostics(*, probes: list[int],
        probe_binding_digests: list[str], answer_key: Mapping[str, int],
        answer_vectors: Mapping[str, list[Any]],
        source_relation_fit_by_arm: Mapping[str, Mapping[str, Any]],
        reported_relations: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """Independently score only relations fitting distinct positive support."""
    diagnostics: dict[str, dict[str, Any]] = {}
    for arm in ARMS:
        fit = source_relation_fit_by_arm.get(arm)
        relation = reported_relations.get(arm)
        verified_count = (fit.get("score_verified_positive_example_count")
            if isinstance(fit, Mapping) else None)
        fit_count = (fit.get("reported_relation_fit_count")
            if isinstance(fit, Mapping) else None)
        distinct_count = (fit.get("verified_positive_distinct_input_count")
            if isinstance(fit, Mapping) else None)
        if not isinstance(fit, Mapping):
            status = "source_fit_diagnostic_unavailable"
        elif fit.get("schema_version") not in SOURCE_RELATION_FIT_DISTINCT_SCHEMAS:
            status = "distinct_positive_support_count_unavailable"
        elif relation is None:
            status = "relation_not_reported"
        elif type(verified_count) is not int or verified_count < 3:
            status = "insufficient_verified_positive_examples"
        elif type(distinct_count) is not int or distinct_count < 3:
            status = "insufficient_distinct_positive_inputs"
        elif type(fit_count) is not int or fit_count != verified_count:
            status = "reported_relation_did_not_fit_all_verified_positive_examples"
        else:
            status = None
        common = {
            "projection_performed": False,
            "source_fit_verified_positive_example_count": verified_count,
            "source_fit_distinct_positive_input_count": distinct_count,
            "reported_relation_fit_count": fit_count,
            "source_fit_diagnostic_digest": (fit.get("diagnostic_digest")
                if isinstance(fit, Mapping) else None),
            "projected_correct_count": None,
            "projected_answer_count": None,
            "model_answer_value_changed_count": None,
            "model_abstention_replaced_count": None,
            "model_incorrect_to_projected_correct_count": None,
            "model_correct_to_projected_incorrect_count": None,
            "projected_answers_equal_to_probe_input_count": None,
            "raw_answers_or_relation_values_retained": False,
        }
        if status is not None:
            diagnostics[arm] = {"projection_status": status, **common}
            continue
        multiplier, offset = relation.get("multiplier"), relation.get("offset")
        actual = answer_vectors.get(arm)
        if (type(multiplier) is not int or type(offset) is not int
                or abs(multiplier) > 1_000_000 or abs(offset) > 1_000_000
                or len(probes) != len(probe_binding_digests)
                or not isinstance(actual, list) or len(actual) != len(probes)):
            raise ValueError(
                "shadow_score_supported_relation_projection_binding_invalid:" + arm)
        projected = [multiplier * probe + offset for probe in probes]
        diagnostics[arm] = {
            "projection_status": "projected_from_relation_fitting_verified_positive_examples",
            **{**common, "projection_performed": True},
            "projection_basis": (
                "reported_relation_fits_all_positive_examples_and_at_least_"
                "three_distinct_positive_inputs"),
            "answer_key_used_only_for_offline_scoring": True,
            "projected_correct_count": sum(prediction == answer_key[binding]
                for prediction, binding in zip(projected,
                    probe_binding_digests, strict=True)),
            "projected_answer_count": len(projected),
            "model_answer_value_changed_count": sum(
                type(answer) is int and answer != prediction
                for answer, prediction in zip(actual, projected, strict=True)),
            "model_abstention_replaced_count": sum(answer is None for answer in actual),
            "model_incorrect_to_projected_correct_count": sum(
                type(answer) is int and answer != answer_key[binding]
                    and prediction == answer_key[binding]
                for answer, prediction, binding in zip(actual, projected,
                    probe_binding_digests, strict=True)),
            "model_correct_to_projected_incorrect_count": sum(
                type(answer) is int and answer == answer_key[binding]
                    and prediction != answer_key[binding]
                for answer, prediction, binding in zip(actual, projected,
                    probe_binding_digests, strict=True)),
            "projected_answers_equal_to_probe_input_count": sum(
                prediction == probe for probe, prediction in zip(
                    probes, projected, strict=True)),
        }
    return diagnostics


def shadow_score(*, journal_root: Path, protocol_digest: str) -> dict[str, Any]:
    store = DevelopmentalExperimentStore(journal_root)
    pair_journal = NegativeGuidancePairJournal(store=store)
    protocol = pair_journal.load_protocol(protocol_digest)
    historical_journal = HistoricalExamplesPairJournal(store=store)
    task = historical_journal.load_private_task_plan(
        task_digest=protocol["task_digest"],
        task_plan_digest=protocol["private_task_plan_digest"])
    probes, answer_key = _answer_key(task, protocol)
    rows_by_arm: dict[str, list[dict[str, Any]]] = {}
    correct_by_arm: dict[str, int] = {}
    answered_by_arm: dict[str, int] = {}
    brier_sums: dict[str, int] = {}
    brier_counts: dict[str, int] = {}
    model_rule_diagnostics: dict[str, dict[str, Any]] = {}
    source_relation_fit_by_arm: dict[str, dict[str, Any]] = {}
    answer_vectors: dict[str, list[Any]] = {}
    reported_relations: dict[str, Any] = {}
    for arm in ARMS:
        state = pair_journal.arm_state(protocol_digest=protocol_digest, arm=arm)
        if state.get("status") != "completed" or not isinstance(
                state.get("receipt"), Mapping):
            raise ValueError("shadow_score_pair_arm_incomplete:" + arm)
        rows, correct, answered, brier_sum, brier_count, relation_diagnostic = _score_arm(
            arm=arm, receipt=state["receipt"], protocol=protocol,
            probes=probes, answer_key=answer_key, task=task)
        rows_by_arm[arm] = rows
        correct_by_arm[arm] = correct
        answered_by_arm[arm] = answered
        brier_sums[arm] = brier_sum
        brier_counts[arm] = brier_count
        if relation_diagnostic is not None:
            model_rule_diagnostics[arm] = relation_diagnostic
        decoded = _strict_json_loads(state["receipt"]["output_text"])
        answer_vectors[arm] = decoded["answers"]
        reported_relations[arm] = decoded.get("inferred_relation")
        source_fit = state.get("source_example_relation_fit")
        if source_fit is not None:
            verified_source_fit = _verify_source_example_relation_fit(
                diagnostic=source_fit, receipt=state["receipt"],
                protocol=protocol, task_probe_inputs=probes)
            source_relation_fit_by_arm[arm] = verified_source_fit
    if source_relation_fit_by_arm and set(source_relation_fit_by_arm) != set(ARMS):
        raise ValueError("shadow_score_source_example_relation_fit_pair_incomplete")
    transitions = {"both_correct": 0, "present_only_correct": 0,
        "omitted_only_correct": 0, "neither_correct": 0}
    paired_rows = []
    for index, probe_digest in enumerate(protocol["probe_binding_digests"]):
        present = rows_by_arm[ARMS[0]][index]["outcome"] == "correct"
        omitted = rows_by_arm[ARMS[1]][index]["outcome"] == "correct"
        label = ("both_correct" if present and omitted else
            "present_only_correct" if present else
            "omitted_only_correct" if omitted else "neither_correct")
        transitions[label] += 1
        paired_rows.append({"probe_binding_digest": probe_digest,
            ARMS[0]: rows_by_arm[ARMS[0]][index]["outcome"],
            ARMS[1]: rows_by_arm[ARMS[1]][index]["outcome"]})
    evidence_reporting = getattr(task, "response_contract_version", 1) == 2
    supported_relation_projection = None
    if (set(source_relation_fit_by_arm) == set(ARMS)
            and evidence_reporting
            and all(fit.get("schema_version") in SOURCE_RELATION_FIT_DISTINCT_SCHEMAS
                for fit in source_relation_fit_by_arm.values())):
        supported_relation_projection = _supported_relation_projection_diagnostics(
            probes=probes,
            probe_binding_digests=protocol["probe_binding_digests"],
            answer_key=answer_key, answer_vectors=answer_vectors,
            source_relation_fit_by_arm=source_relation_fit_by_arm,
            reported_relations=reported_relations)
    shadow = {"schema_version": (
            "sentientos.negative_guidance_shadow_score:v7"
            if set(source_relation_fit_by_arm) == set(ARMS)
                and all(fit.get("schema_version") == SOURCE_RELATION_FIT_V5
                    for fit in source_relation_fit_by_arm.values()) else
            "sentientos.negative_guidance_shadow_score:v6"
            if set(source_relation_fit_by_arm) == set(ARMS)
                and all(fit.get("schema_version") == SOURCE_RELATION_FIT_V4
                    for fit in source_relation_fit_by_arm.values()) else
            "sentientos.negative_guidance_shadow_score:v5"
            if set(source_relation_fit_by_arm) == set(ARMS)
                and all(fit.get("schema_version") == SOURCE_RELATION_FIT_V3
                    for fit in source_relation_fit_by_arm.values()) else
            "sentientos.negative_guidance_shadow_score:v4"
            if set(source_relation_fit_by_arm) == set(ARMS)
                and all(fit.get("schema_version") == SOURCE_RELATION_FIT_V2
                    for fit in source_relation_fit_by_arm.values()) else
            "sentientos.negative_guidance_shadow_score:v3"
            if set(source_relation_fit_by_arm) == set(ARMS) else
            "sentientos.negative_guidance_shadow_score:v2"
            if evidence_reporting else
            "sentientos.negative_guidance_shadow_score:v1"),
        "protocol_digest": protocol_digest,
        "answer_key_digest": protocol["answer_key_digest"],
        "probe_count": len(probes),
        "correct_counts": correct_by_arm,
        "answered_counts": answered_by_arm,
        "coverage_basis_points": {arm: answered_by_arm[arm] * 10_000 // len(probes)
            for arm in ARMS},
        "confidence_brier_squared_error_sums": brier_sums,
        "confidence_scored_counts": brier_counts,
        **({"model_reported_rule_diagnostics": model_rule_diagnostics}
            if evidence_reporting else {}),
        **({"source_example_relation_fit_diagnostics": {
            arm: {"score_verified_positive_example_count":
                    source_relation_fit_by_arm[arm][
                        "score_verified_positive_example_count"],
                "reported_relation_present": source_relation_fit_by_arm[arm][
                    "reported_relation_present"],
                "reported_relation_fit_count": source_relation_fit_by_arm[arm][
                    "reported_relation_fit_count"],
                "scoring_posture": source_relation_fit_by_arm[arm][
                    "scoring_posture"],
                "history_projection_digest": source_relation_fit_by_arm[arm][
                    "history_projection_digest"],
                "diagnostic_digest": source_relation_fit_by_arm[arm][
                    "diagnostic_digest"],
                **({key: source_relation_fit_by_arm[arm][key] for key in (
                    "task_probe_input_count", "task_probe_input_digest",
                    "verified_positive_input_range_digest",
                    "probe_below_support_range_count",
                    "probe_within_support_range_count",
                    "probe_above_support_range_count",
                    "verified_positive_distinct_input_count")}
                    if source_relation_fit_by_arm[arm].get("schema_version") in
                        SOURCE_RELATION_FIT_DISTINCT_SCHEMAS
                    else {}),
                **({key: source_relation_fit_by_arm[arm][key] for key in (
                    "shadow_projection_status",
                    "shadow_projection_candidate_count",
                    "shadow_projection_model_answer_vector_valid",
                    "shadow_projection_would_change_answer_count",
                    "shadow_projection_would_replace_abstention_count",
                    "shadow_projection_posture",
                    "history_derived_projection_status",
                    "history_derived_relation_matches_model_report",
                    "history_derived_projection_candidate_count",
                    "history_derived_projection_would_change_answer_count",
                    "history_derived_projection_would_replace_abstention_count",
                    "history_derived_projection_posture")
                    if key in source_relation_fit_by_arm[arm]}
                    if source_relation_fit_by_arm[arm].get("schema_version") in {
                        SOURCE_RELATION_FIT_V4, SOURCE_RELATION_FIT_V5} else {}),
                "raw_prompt_rows_retained": False,
                "relation_values_retained": False}
            for arm in ARMS}}
            if set(source_relation_fit_by_arm) == set(ARMS) else {}),
        **({"supported_relation_projection_diagnostics":
            supported_relation_projection}
            if supported_relation_projection is not None else {}),
        "paired_correctness_transition_counts": transitions,
        "paired_probe_outcomes": paired_rows,
        "discordant_probe_count": (transitions["present_only_correct"]
            + transitions["omitted_only_correct"]),
        "omitted_minus_present_correct_count": (
            correct_by_arm[ARMS[1]] - correct_by_arm[ARMS[0]]),
        "exact_two_sided_mcnemar_p_value_fraction": _mcnemar_fraction(
            transitions["present_only_correct"],
            transitions["omitted_only_correct"]),
        "scoring_implementation": "separate_deterministic_shadow_reimplementation",
        "independent_scorer_attested": False,
        "learning_established": False,
        "authority": False}
    shadow["shadow_score_digest"] = _digest(shadow)
    owner_score = pair_journal.load_score(protocol_digest=protocol_digest)
    compare_fields = ("correct_counts", "answered_counts", "coverage_basis_points",
        "confidence_brier_squared_error_sums", "confidence_scored_counts",
        "model_reported_rule_diagnostics" if evidence_reporting else "",
        "source_example_relation_fit_diagnostics"
            if set(source_relation_fit_by_arm) == set(ARMS) else "",
        "supported_relation_projection_diagnostics"
            if supported_relation_projection is not None else "",
        "paired_correctness_transition_counts", "paired_probe_outcomes",
        "discordant_probe_count", "omitted_minus_present_correct_count",
        "exact_two_sided_mcnemar_p_value_fraction")
    mismatches = [field for field in compare_fields if field
        if shadow[field] != owner_score.get(field)]
    if mismatches:
        raise ValueError("shadow_score_disagrees_with_owner:" + ",".join(mismatches))
    return {**shadow,
        "owner_score_digest": owner_score.get("score_digest"),
        "owner_score_recomputed_match": True,
        "owner_score_mismatch_fields": [],
        "raw_prompts_and_model_outputs_excluded": True}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--journal-root", required=True, type=Path)
    parser.add_argument("--protocol-digest", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = shadow_score(journal_root=args.journal_root,
        protocol_digest=args.protocol_digest)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(result, handle, indent=2, sort_keys=True,
            ensure_ascii=False, allow_nan=False)
        handle.write("\n")
    print(json.dumps({key: result[key] for key in (
        "schema_version", "protocol_digest", "shadow_score_digest",
        "owner_score_digest", "owner_score_recomputed_match",
        "independent_scorer_attested", "correct_counts", "answered_counts",
        "coverage_basis_points")}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
