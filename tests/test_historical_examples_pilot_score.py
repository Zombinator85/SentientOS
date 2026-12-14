from __future__ import annotations

from pathlib import Path

import pytest

pytestmark = pytest.mark.no_legacy_skip

import scripts.score_historical_examples_pair_cohort as scorer

from sentientos.developmental_history_intervention_experiment import (
    DevelopmentalExperimentStore,
)
from sentientos.historical_examples_analysis_plan import freeze_analysis_plan
from scripts.score_historical_examples_pair_cohort import score_cohort
from work.historical_examples_intervention import (
    HistoricalExamplesPairJournal,
    _digest,
)


def pilot_cohort() -> dict[str, object]:
    trial = {
        "protocol_digest": "sha256:" + "1" * 64,
        "task_digest": "sha256:" + "2" * 64,
        "task_generation_seed": 42,
        "probe_count": 1,
        "probe_binding_set_digest": _digest(["sha256:" + "3" * 64]),
        "arm_order": ["examples_included", "examples_omitted"],
    }
    semantic: dict[str, object] = {
        "schema_version": "sentientos.historical_examples_preflight_cohort_audit:v2",
        "cohort_posture": "single_pair_exploratory_pilot",
        "trial_count": 1,
        "unique_probe_input_count": 1,
        "trials": [trial],
        "model_loaded": False,
        "model_invoked": False,
        "learning_established": False,
        "authority": False,
    }
    return {**semantic, "cohort_digest": _digest(semantic)}


def test_single_pair_pilot_requires_independent_raw_receipt_rescore(
        tmp_path: Path) -> None:
    cohort = pilot_cohort()
    plan = freeze_analysis_plan(cohort)
    journal = HistoricalExamplesPairJournal(
        store=DevelopmentalExperimentStore(tmp_path))

    with pytest.raises(ValueError,
            match="historical_examples_cohort_independent_verification_required"):
        score_cohort(cohort=cohort, plan=plan, journal=journal)


def test_single_pair_pilot_reports_one_difference_without_cohort_mean(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cohort = pilot_cohort()
    plan = freeze_analysis_plan(cohort)
    journal = HistoricalExamplesPairJournal(
        store=DevelopmentalExperimentStore(tmp_path))
    protocol_digest = cohort["trials"][0]["protocol_digest"]  # type: ignore[index]
    probe_digest = "sha256:" + "3" * 64
    receipt_digests = {
        "examples_included": "a" * 64,
        "examples_omitted": "b" * 64,
    }
    counts = {"examples_included": 1, "examples_omitted": 0}
    score = {
        "score_digest": "sha256:" + "4" * 64,
        "correct_counts": counts,
        "invocation_receipt_bindings": {
            arm: {"receipt_digest": digest}
            for arm, digest in receipt_digests.items()
        },
    }
    inventory = {
        "schema_version": "sentientos.historical_examples_runtime_history_inventory:v2",
        "stable_within_arm": True,
        "selected_records_verified": True,
        "receipt_record_links_verified": True,
        "selected_record_receipts_verified": True,
        "authority": False,
        "runtime_record_count": 1,
        "pair_baseline_record_set_digest": "sha256:" + "5" * 64,
        "runtime_receipt_count": 1,
        "pair_baseline_receipt_set_digest": "sha256:" + "6" * 64,
    }

    class Task:
        @staticmethod
        def public_descriptor() -> dict[str, object]:
            return {"task_digest": "sha256:" + "2" * 64,
                "probe_inputs": [17]}

    protocol = {
        "protocol_digest": protocol_digest,
        "task_digest": "sha256:" + "2" * 64,
        "conditions": ["examples_included", "examples_omitted"],
        "probe_binding_digests": [probe_digest],
    }
    monkeypatch.setattr(journal, "load_protocol", lambda **_: protocol)
    monkeypatch.setattr(journal, "load_task_for_protocol", lambda **_: Task())
    monkeypatch.setattr(journal, "load_score", lambda **_: score)
    monkeypatch.setattr(journal, "arm_state", lambda **_: {
        "runtime_history_inventory": inventory})
    monkeypatch.setattr(scorer, "_verify_score", lambda *_, **__: {
        "protocol_digest": protocol_digest,
        "score_digest": score["score_digest"],
        "task_generation_seed": 42,
        "probe_count": 1,
        "runtime_history_record_count": 1,
        "runtime_history_record_set_digest": inventory[
            "pair_baseline_record_set_digest"],
        "runtime_history_receipt_count": 1,
        "runtime_history_receipt_set_digest": inventory[
            "pair_baseline_receipt_set_digest"],
        "runtime_history_receipt_record_links_verified": True,
        "selected_history_record_receipts_verified": True,
        "arm_order": protocol["conditions"],
        "paired_probe_outcomes": [{
            "probe_binding_digest": probe_digest,
            "examples_included": "correct",
            "examples_omitted": "incorrect",
        }],
        "correct_counts": counts,
        "per_task_accuracy_difference": {"numerator": 1, "denominator": 1},
    })
    scorer_digest = plan["independent_scorer_implementation_digest"]
    verification_semantic = {
        "schema_version": "sentientos.historical_examples_pair_score_verification:v2",
        "protocol_digest": protocol_digest,
        "score_digest": score["score_digest"],
        "correct_counts": counts,
        "independent_recomputed_correct_counts": counts,
        "independent_scorer_attested": True,
        "independent_scorer_implementation_digest": scorer_digest,
        "independent_receipt_digests": receipt_digests,
        "independent_recomputed_outcomes_digest": "sha256:" + "7" * 64,
    }
    verification = {**verification_semantic,
        "verification_digest": _digest(verification_semantic)}
    monkeypatch.setattr(scorer, "verify_pair_score",
        lambda **_: verification)

    result = score_cohort(cohort=cohort, plan=plan, journal=journal,
        independent_verifications=[verification])

    assert result["schema_version"] == "sentientos.historical_examples_pair_cohort_score:v5"
    assert result["single_pair_accuracy_difference"] == {
        "numerator": 1, "denominator": 1, "decimal_rounded_6": 1.0}
    assert "cohort_mean_accuracy_difference" not in result
    assert result["exploratory_pilot_only"] is True
    assert result["independent_source_run_replication_established"] is False
    assert result["learning_established"] is False
    assert result["cohort_score_digest"] == _digest({
        key: value for key, value in result.items()
        if key != "cohort_score_digest"})

