from __future__ import annotations

import pytest

from work.preflight_support_fit_history_candidate_surface_v1 import screen

pytestmark = pytest.mark.no_legacy_skip


def test_support_fit_candidate_surface_is_shared_but_static_tie_break_misses_it() -> None:
    result = screen()

    assert result["schema_version"] == (
        "sentientos.support_fit_history_candidate_surface:v1")
    assert result["fixed_source_count"] == 10
    assert len(result["profiles"]) == 8
    assert result["all_profiles_same_type_signature"] is True
    assert result["target_composition_shared_across_all_profiles"] is True
    assert result["target_composition_shared_lineage_count"] == 2
    assert result["all_profile_shared_lineage_count"] == 2
    assert all(row["support_count"] == 1 for row in result["profiles"])
    assert all(row["support_fit_count"] == 2 for row in result["profiles"])
    assert all(row["support_fit_lineage_count"] == 3
        for row in result["profiles"])
    assert all(not row["selected_shared_composition"]
        for row in result["static_default_selects_target_composition"])
    assert result["heldout_answers_accessed"] is False
    assert result["history_records_created"] is False
    assert result["qualification_performed"] is False
    assert result["cohort_prepared"] is False
    assert result["cohort_run"] is False
    assert result["authority"] is False
