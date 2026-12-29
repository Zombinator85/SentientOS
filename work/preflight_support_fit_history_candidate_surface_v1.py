"""Answer-free screen for a matched support-fit history experiment.

This preflight uses fixed affine source candidates and public one-example
supports only. It reports candidate-pool ambiguity and exact lineage overlap
between same-signature profiles; it does not inspect held-out answers, create
history outcomes, qualify a candidate, or write cohort artifacts.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from work.bounded_executable_procedure_composition import (
    search_compositions,
)
from work.executable_developmental_candidate import AFFINE_FAMILY, induce


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _source_candidate(multiplier: int, offset: int, index: int) -> dict[str, Any]:
    return induce({
        "schema_version": "sentientos.executable_candidate_induction_request:v1",
        "answer_keys_included": False,
        "candidate_authority": False,
        "model_inference_performed": False,
        "resident_integration": False,
        "target_probes_included": True,
        "task_descriptor": {
            "task_family_id": AFFINE_FAMILY,
            "task_digest": _digest({"fixed_source_index": index}),
            "probe_inputs": [5000 + index * 2, 5001 + index * 2],
        },
        "target_support_examples": [
            {"probe_input": 0, "observed_answer": offset,
                "evaluator_correct": True},
            {"probe_input": 1, "observed_answer": multiplier + offset,
                "evaluator_correct": True},
        ],
    })["candidate"]


def _node_count(program: dict[str, Any]) -> int:
    if program.get("node") == "primitive":
        return 1
    if program.get("node") == "compose":
        return 1 + _node_count(program["inner"]) + _node_count(program["outer"])
    raise ValueError("candidate_surface_program_node_invalid")


def screen() -> dict[str, Any]:
    # P = (2x+1) o (3x+2) = 6x+5 is a shared two-step candidate.
    # Each support point also admits a simpler one-step competitor.
    source_rules = [(2, 1), (3, 2)]
    profiles = []
    competitors = ((1, -50), (2, -40), (3, -30), (4, -20),
        (5, -10), (7, 10), (8, 20), (9, 30))
    for competitor_slope, anchor in competitors:
        competitor_offset = 6 * anchor + 5 - competitor_slope * anchor
        source_rules.append((competitor_slope, competitor_offset))
        profiles.append({"id": f"anchor-{anchor}", "input": anchor,
            "observed": 6 * anchor + 5})
    sources = [_source_candidate(slope, offset, index)
        for index, (slope, offset) in enumerate(source_rules, start=1)]
    result_rows = []
    for profile in profiles:
        result = search_compositions(source_candidates=sources,
            support_examples=[{"probe_input": profile["input"],
                "observed_answer": profile["observed"]}])
        if result["status"] not in {"unique_support_fit",
                "ambiguous_support_fit"}:
            raise ValueError("candidate_surface_search_not_support_fitted")
        lineage_digests = sorted(row["program_digest"]
            for row in result["support_fit_lineage_programs"])
        semantic_digests = sorted(row["program_semantic_digest"]
            for row in result["support_fit_programs"])
        target_semantic_digest = _digest({"node": "integer_affine_semantics",
            "multiplier": 6, "offset": 5})
        shared_candidate_rows = [row for row
            in result["support_fit_lineage_programs"]
            if row["program_semantic_digest"] == target_semantic_digest]
        if not shared_candidate_rows:
            raise ValueError("shared_composed_candidate_missing")
        simplest = min(result["support_fit_lineage_programs"],
            key=lambda row: (_node_count(row["program"]),
                row["program_digest"]))
        result_rows.append({
            "profile_id": profile["id"],
            "input_type": "integer",
            "output_type": "integer",
            "support_count": 1,
            "support_fit_count": result["support_fit_count"],
            "support_fit_lineage_count": len(lineage_digests),
            "support_fit_inventory_digest": _digest(lineage_digests),
            "static_default_lineage_program_digest": simplest[
                "program_digest"],
            "static_default_program_node_count": _node_count(
                simplest["program"]),
            "shared_composed_candidate_lineage_digests": sorted(row[
                "program_digest"] for row in shared_candidate_rows),
            "shared_composed_candidate_semantic_digest":
                target_semantic_digest,
            "lineage_program_digests": lineage_digests,
            "semantic_program_digests": semantic_digests,
            "search_digest": result["search_digest"],
        })
    overlaps = []
    for left_index, left in enumerate(result_rows):
        for right in result_rows[left_index + 1:]:
            shared = sorted(set(left["lineage_program_digests"])
                & set(right["lineage_program_digests"]))
            overlaps.append({
                "left_profile_id": left["profile_id"],
                "right_profile_id": right["profile_id"],
                "shared_lineage_count": len(shared),
                "shared_lineage_inventory_digest": _digest(shared),
            })
    common = set(result_rows[0]["lineage_program_digests"])
    for row in result_rows[1:]:
        common.intersection_update(row["lineage_program_digests"])
    common_digests = sorted(common)
    shared_program_digests = sorted(set.intersection(*[
        set(row["shared_composed_candidate_lineage_digests"])
        for row in result_rows]))
    return {
        "schema_version": "sentientos.support_fit_history_candidate_surface:v1",
        "fixed_source_count": len(sources),
        "profiles": [{key: value for key, value in row.items()
            if key not in {"lineage_program_digests",
                "semantic_program_digests"}} for row in result_rows],
        "pairwise_overlap": overlaps,
        "all_profile_shared_lineage_count": len(common_digests),
        "all_profile_shared_lineage_inventory_digest": _digest(common_digests),
        "target_composition_shared_across_all_profiles": bool(
            shared_program_digests),
        "target_composition_shared_lineage_count": len(shared_program_digests),
        "target_composition_shared_lineage_inventory_digest": _digest(
            shared_program_digests),
        "static_default_selects_target_composition": [{
            "profile_id": row["profile_id"],
            "selected_shared_composition": row[
                "static_default_lineage_program_digest"] in row[
                    "shared_composed_candidate_lineage_digests"],
        } for row in result_rows],
        "all_profiles_same_type_signature": True,
        "heldout_answers_accessed": False,
        "history_records_created": False,
        "qualification_performed": False,
        "cohort_prepared": False,
        "cohort_run": False,
        "authority": False,
    }


if __name__ == "__main__":
    print(json.dumps(screen(), ensure_ascii=False, sort_keys=True, indent=2))
