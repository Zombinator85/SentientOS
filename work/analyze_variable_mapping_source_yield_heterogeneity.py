#!/usr/bin/env python3
"""Describe mapping-level yield dispersion and IID sensitivity from an audit."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work.negative_guidance_intervention import digest
from work.rootless_history_boundary_campaign import (
    _persist_or_verify,
    _require_output_outside,
)


PAIR_COUNT = 18
MINIMUM_POSITIVES = 3
SENSITIVITY_INTRACLASS_CORRELATIONS = (0.0, 0.1, 0.2, 0.3, 0.5)


def _read(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file():
        raise ValueError("variable_mapping_heterogeneity_input_invalid")
    raw = path.read_bytes()
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError("variable_mapping_heterogeneity_input_too_large")

    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("variable_mapping_heterogeneity_duplicate_key")
            result[key] = value
        return result

    value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
        parse_constant=lambda item: (_ for _ in ()).throw(
            ValueError("variable_mapping_heterogeneity_json_constant:" + item)))
    if not isinstance(value, dict):
        raise ValueError("variable_mapping_heterogeneity_object_required")
    return value


def _binomial_tail(n: int, p: float, minimum: int) -> float:
    return sum(math.comb(n, k) * p**k * (1 - p)**(n - k)
        for k in range(minimum, n + 1))


def _beta_binomial_tail(n: int, p: float, rho: float,
        minimum: int) -> float:
    if rho == 0:
        return _binomial_tail(n, p, minimum)
    concentration = 1 / rho - 1
    alpha = p * concentration
    beta = (1 - p) * concentration
    log_beta_ab = math.lgamma(alpha) + math.lgamma(beta) \
        - math.lgamma(alpha + beta)
    probabilities = []
    for k in range(minimum, n + 1):
        log_probability = (math.lgamma(n + 1) - math.lgamma(k + 1)
            - math.lgamma(n - k + 1)
            + math.lgamma(k + alpha) + math.lgamma(n - k + beta)
            - math.lgamma(n + alpha + beta) - log_beta_ab)
        probabilities.append(math.exp(log_probability))
    return sum(probabilities)


def _verified_histogram(value: dict[str, Any]) -> tuple[dict[int, int], int, int]:
    body = {key: item for key, item in value.items() if key != "report_digest"}
    if (value.get("report_digest") != digest(body)
            or value.get("schema_version") not in {
                "sentientos.variable_mapping_source_outcome_diagnostic:v1",
                "sentientos.variable_mapping_source_outcome_diagnostic:v2",
                "sentientos.variable_mapping_source_outcome_diagnostic:v5"}
            or value.get("pair_count") != PAIR_COUNT
            or value.get("authority") is not False
            or value.get("learning_established") is not False
            or value.get("held_out_application_inference_performed") is not False
            or value.get("mapping_values_answers_and_private_paths_retained")
                is not False):
        raise ValueError("variable_mapping_heterogeneity_diagnostic_invalid")
    maximum_opportunities = value.get("candidate_support_max_opportunities_per_pair")
    unscorable_pairs = value.get("candidate_unscorable_pair_count")
    raw_histogram = value.get("positive_distinct_input_count_histogram_scored_pairs")
    if (type(maximum_opportunities) is not int or maximum_opportunities < 1
            or type(unscorable_pairs) is not int or not 0 <= unscorable_pairs < PAIR_COUNT
            or not isinstance(raw_histogram, dict)):
        raise ValueError("variable_mapping_heterogeneity_diagnostic_shape_invalid")
    histogram: dict[int, int] = {}
    for raw_count, raw_pairs in raw_histogram.items():
        try:
            count = int(raw_count)
        except (TypeError, ValueError) as exc:
            raise ValueError("variable_mapping_heterogeneity_histogram_invalid") from exc
        if (str(count) != raw_count or type(raw_pairs) is not int
                or not 0 <= count <= maximum_opportunities or raw_pairs < 0):
            raise ValueError("variable_mapping_heterogeneity_histogram_invalid")
        histogram[count] = raw_pairs
    if (sum(histogram.values()) + unscorable_pairs != PAIR_COUNT
            or sum(count * pairs for count, pairs in histogram.items())
                != value.get("condition_outcome_counts", {}).get(
                    "history_present", {}).get("correct")):
        raise ValueError("variable_mapping_heterogeneity_histogram_totals_invalid")
    return histogram, maximum_opportunities, unscorable_pairs


def analyze(value: dict[str, Any]) -> dict[str, Any]:
    histogram, observed_opportunities, unscorable_pairs = _verified_histogram(value)
    counts = [count for count, pairs in histogram.items()
        for _ in range(pairs)] + [0] * unscorable_pairs
    mean_correct = sum(counts) / PAIR_COUNT
    p = mean_correct / observed_opportunities
    population_variance = sum((count - mean_correct) ** 2 for count in counts) \
        / PAIR_COUNT
    binomial_variance = observed_opportunities * p * (1 - p)
    if observed_opportunities <= 1 or binomial_variance == 0:
        estimated_rho = 0.0
    else:
        estimated_rho = max(0.0, min(0.99,
            (population_variance / binomial_variance - 1)
                / (observed_opportunities - 1)))

    sensitivity = []
    for rho in SENSITIVITY_INTRACLASS_CORRELATIONS:
        per_pair = _beta_binomial_tail(42, p, rho, MINIMUM_POSITIVES)
        sensitivity.append({
            "assumed_intraclass_correlation": rho,
            "per_mapping_probability_at_least_three_of_42": per_pair,
            "all_18_probability_if_mapping_draws_independent": per_pair**PAIR_COUNT,
        })
    estimated_per_pair = _beta_binomial_tail(42, p, estimated_rho,
        MINIMUM_POSITIVES)
    body = {
        "schema_version": "sentientos.variable_mapping_source_yield_heterogeneity_analysis:v1",
        "source_outcome_diagnostic_digest": value["report_digest"],
        "pair_count": PAIR_COUNT,
        "observed_probe_opportunities_per_mapping": observed_opportunities,
        "correct_distinct_input_count_histogram_with_unscorable_as_zero": {
            str(count): counts.count(count) for count in sorted(set(counts))},
        "mean_correct_rate_all_mapping_slots": p,
        "mapping_count_variance": population_variance,
        "binomial_mapping_count_variance_at_observed_rate": binomial_variance,
        "method_of_moments_intraclass_correlation": estimated_rho,
        "iid_42_opportunity_probability_per_mapping":
            _binomial_tail(42, p, MINIMUM_POSITIVES),
        "iid_all_18_probability":
            _binomial_tail(42, p, MINIMUM_POSITIVES) ** PAIR_COUNT,
        "beta_binomial_42_opportunity_probability_per_mapping_at_estimated_rho":
            estimated_per_pair,
        "beta_binomial_all_18_probability_at_estimated_rho":
            estimated_per_pair ** PAIR_COUNT,
        "intraclass_correlation_sensitivity": sensitivity,
        "interpretation_limit": (
            "Small historical cohort and four opportunities per mapping; "
            "the method-of-moments dispersion estimate is unstable. "
            "Beta-binomial extrapolation is a sensitivity analysis, not a forecast."),
        "inference_performed": False,
        "learning_established": False,
        "authority": False,
    }
    return {**body, "analysis_digest": digest(body)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-outcome-diagnostic", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify-existing", action="store_true")
    args = parser.parse_args()
    diagnostic = _read(args.source_outcome_diagnostic)
    _require_output_outside(args.output,
        [args.source_outcome_diagnostic.resolve(strict=True).parent])
    report = analyze(diagnostic)
    print(_persist_or_verify(report, args.output,
        verify_existing=args.verify_existing))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
