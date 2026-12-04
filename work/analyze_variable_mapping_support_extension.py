"""Bound a CPU-only support-yield sensitivity for a future source extension.

No cohort is frozen and no model is invoked. The beta-binomial values are
descriptive sensitivity scenarios derived from a small historical sample.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from work.analyze_variable_mapping_source_yield_heterogeneity import (
    _beta_binomial_tail,
    _read,
    analyze,
)
from work.negative_guidance_intervention import digest
from work.rootless_history_boundary_campaign import _persist_or_verify


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / (
    "artifacts/experiments/rootless-history-campaign-v19-independent-"
    "replication-retry-20261129/variable_mapping_source_outcome_diagnostic_20261204.json")
OUTPUT = ROOT / (
    "artifacts/experiments/variable-mapping-support-extension-"
    "sensitivity-20261204.json")
OPPORTUNITY_COUNTS = (14, 28, 42)
ICC_SENSITIVITY = (0.0, 0.1, 0.2, 0.3, 0.5)
MAPPING_COUNT = 18
MINIMUM_POSITIVES = 3
PROBES_PER_TASK = 14
TASKS_PER_MAPPING = 3
CALL_TIMEOUT_SECONDS = 180


def build_report(source_value: dict[str, Any]) -> dict[str, Any]:
    base = analyze(source_value)
    p = base["mean_correct_rate_all_mapping_slots"]
    estimated_rho = base["method_of_moments_intraclass_correlation"]
    scenarios = []
    for opportunities in OPPORTUNITY_COUNTS:
        rho_rows = []
        for rho in (*ICC_SENSITIVITY, estimated_rho):
            per_mapping = _beta_binomial_tail(
                opportunities, p, rho, MINIMUM_POSITIVES)
            rho_rows.append({
                "assumed_intraclass_correlation": rho,
                "per_mapping_probability_at_least_three_positive": per_mapping,
                "expected_supported_mapping_count_of_18": (
                    MAPPING_COUNT * per_mapping),
                "all_18_probability_if_mapping_draws_independent": (
                    per_mapping ** MAPPING_COUNT),
            })
        scenarios.append({
            "positive_probe_opportunities_per_mapping": opportunities,
            "beta_binomial_sensitivity": rho_rows,
            "iid_per_mapping_probability": _beta_binomial_tail(
                opportunities, p, 0.0, MINIMUM_POSITIVES),
        })

    planned_calls = MAPPING_COUNT * TASKS_PER_MAPPING
    body = {
        "schema_version": (
            "sentientos.variable_mapping_support_extension_sensitivity:v1"),
        "source_outcome_diagnostic_digest": source_value["report_digest"],
        "source_analysis_digest": base["analysis_digest"],
        "observed_mapping_count": MAPPING_COUNT,
        "observed_positive_rate_including_unscorable_as_zero": p,
        "observed_opportunities_per_mapping": base[
            "observed_probe_opportunities_per_mapping"],
        "estimated_intraclass_correlation": estimated_rho,
        "minimum_distinct_positive_inputs_for_candidate": MINIMUM_POSITIVES,
        "scenarios": scenarios,
        "proposed_cost_scenario": {
            "status": "planning_sensitivity_only_not_frozen_or_authorized",
            "fresh_task_instances_per_mapping": TASKS_PER_MAPPING,
            "probe_inputs_per_task": PROBES_PER_TASK,
            "conditions_per_task": ["history_present"],
            "planned_model_invocations": planned_calls,
            "timeout_only_upper_bound_seconds": (
                planned_calls * CALL_TIMEOUT_SECONDS),
            "timeout_only_upper_bound_minutes": (
                planned_calls * CALL_TIMEOUT_SECONDS / 60),
            "fresh_inputs_required": True,
            "all_slots_frozen_before_inference": True,
            "no_adaptive_stopping": True,
            "authority": False,
        },
        "interpretation_limits": [
            "The source has only four probe opportunities per mapping across two prompts.",
            "The method-of-moments correlation confounds mapping and prompt clustering.",
            "Beta-binomial values are sensitivity calculations, not forecasts or power claims.",
            "The probability threshold counts positive opportunities only; it does not model candidate fit, mapping match, or unscorable slots.",
            "All-18 probabilities assume independent mapping draws and do not prove coverage for this fixed roster.",
            "A follow-up must use a new source-bound cohort and genuinely new task inputs; it must not reuse the old v3 pilot plans or completed source runs.",
        ],
        "model_inference": False,
        "learning_established": False,
        "authority": False,
    }
    return {**body, "report_digest": digest(body)}


def main() -> int:
    source_value = _read(SOURCE)
    report = build_report(source_value)
    print(_persist_or_verify(report, OUTPUT, verify_existing=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
