#!/usr/bin/env python3
"""Summarize frozen cosine ranks for query source anchors without text output."""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any, Mapping

from sentientos.federated_history_source_manifest import (
    digest_payload,
    validate_federated_history_source_manifest,
    validate_federated_retrieval_comparison,
    validate_federated_retrieval_query_set,
)


def _read_json(path: Path, *, label: str) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"{label}_read_failed") from exc
    if not isinstance(value, dict):
        raise ValueError(f"{label}_not_object")
    return value


def _key(value: object, *, label: str) -> tuple[str, str, str]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{label}_not_object")
    parts = (value.get("source_id"), value.get("record_id"),
        value.get("record_digest"))
    if any(not isinstance(part, str) or not part for part in parts):
        raise ValueError(f"{label}_invalid")
    return parts  # type: ignore[return-value]


def analyze(*, manifest: Mapping[str, Any], query_set: Mapping[str, Any],
        comparison: Mapping[str, Any], score_audit: Mapping[str, Any]
        ) -> dict[str, Any]:
    sources = validate_federated_history_source_manifest(manifest)
    query_set = validate_federated_retrieval_query_set(
        manifest=manifest, value=query_set)
    comparison = validate_federated_retrieval_comparison(
        manifest=manifest, query_set=query_set, value=comparison)
    audit_body = {key: value for key, value in score_audit.items()
        if key != "audit_digest"}
    if (score_audit.get("audit_digest") != digest_payload(audit_body)
            or score_audit.get("schema_version")
                != "sentientos.federated_semantic_similarity_audit:v1"
            or score_audit.get("authority") is not False
            or score_audit.get("generative_model_invoked") is not False
            or score_audit.get("learning_established") is not False
            or score_audit.get("query_set_digest")
                != query_set.get("query_set_digest")
            or score_audit.get("federated_manifest_digest")
                != query_set.get("federated_manifest_digest")
            or score_audit.get("comparison_digest")
                != comparison.get("comparison_digest")
            or score_audit.get("retrieval_implementation_digest")
                != comparison.get("retrieval_implementation_digest")
            or score_audit.get("semantic_embedder_identity_digest")
                != comparison.get("semantic_embedder_identity_digest")
            or score_audit.get("semantic_fallback_query_count") != 0
            or score_audit.get("measurement_complete") is not True):
        raise ValueError("semantic_score_audit_binding_mismatch")

    question_digests = query_set["question_digests"]
    anchors = query_set["source_experience_refs"]
    strata = query_set["strata"]
    results = comparison["query_results"]
    score_rows = score_audit.get("score_rows")
    if (not isinstance(score_rows, list)
            or score_audit.get("candidate_score_count") != len(score_rows)
            or score_audit.get("query_count") != len(question_digests)
            or len(results) != len(question_digests)):
        raise ValueError("semantic_score_roster_invalid")
    record_keys = {(source_id, record_id, record_digest)
        for source_id, records in sources.items()
        for record_id, record_digest in records.items()}
    rows_by_question: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for row in score_rows:
        if not isinstance(row, Mapping):
            raise ValueError("semantic_score_row_invalid")
        key = _key(row, label="semantic_score_row")
        score = row.get("cosine_similarity_millionths")
        if (key not in record_keys or type(score) is not int  # invariant-allow: evaluation
                or type(row.get("above_current_floor")) is not bool
                or not isinstance(row.get("question_digest"), str)):
            raise ValueError("semantic_score_row_invalid")
        rows_by_question[row["question_digest"]].append(row)
    expected_pairs = len(question_digests) * len(record_keys)
    if len(score_rows) != expected_pairs:
        raise ValueError("semantic_score_pair_partition_invalid")

    metrics: dict[str, dict[str, Any]] = defaultdict(lambda: {
        "query_count": 0,
        "anchor_above_floor_count": 0,
        "anchor_selected_by_lexical_count": 0,
        "anchor_selected_by_semantic_count": 0,
        "anchor_within_common_k_by_cosine_count": 0,
        "anchor_within_top8_by_cosine_count": 0,
        "cosine_rank_min": None,
        "cosine_rank_max": 0,
        "cosine_rank_sum": 0,
        "cosine_tie_query_count": 0,
        "common_k_sum": 0,
    })
    for question_digest, anchor, stratum, result in zip(
            question_digests, anchors, strata, results, strict=True):
        if not isinstance(result, Mapping) or result.get(
                "question_digest") != question_digest:
            raise ValueError("semantic_score_query_binding_mismatch")
        anchor_values = (anchor,) if isinstance(anchor, Mapping) else anchor
        if not isinstance(anchor_values, (tuple, list)) or not anchor_values:
            raise ValueError("source_anchor_shape_invalid")
        anchor_keys = {_key(value, label="source_anchor")
            for value in anchor_values}
        rows = rows_by_question.get(question_digest, [])
        if len(rows) != len(record_keys):
            raise ValueError("semantic_score_query_coverage_invalid")
        row_map = {_key(row, label="semantic_score_row"): row for row in rows}
        if len(row_map) != len(rows) or set(row_map) != record_keys:
            raise ValueError("semantic_score_query_partition_invalid")
        if not anchor_keys <= set(row_map):
            raise ValueError("source_anchor_score_missing")
        lexical_refs = result["lexical_selected_refs"]
        semantic_refs = result["semantic_selected_refs"]
        lexical_keys = {_key(value, label="lexical_selected_ref")
            for value in lexical_refs}
        semantic_keys = {_key(value, label="semantic_selected_ref")
            for value in semantic_refs}
        common_k = min(len(lexical_refs), len(semantic_refs))
        for anchor_key in anchor_keys:
            anchor_row = row_map[anchor_key]
            value = anchor_row["cosine_similarity_millionths"]
            greater = sum(row["cosine_similarity_millionths"] > value
                for row in rows)
            tied = sum(row["cosine_similarity_millionths"] == value
                for row in rows)
            rank_min, rank_max = greater + 1, greater + tied
            row_metric = metrics[stratum]
            row_metric["query_count"] += 1
            row_metric["anchor_above_floor_count"] += bool(
                anchor_row["above_current_floor"])
            row_metric["anchor_selected_by_lexical_count"] += (
                anchor_key in lexical_keys)
            row_metric["anchor_selected_by_semantic_count"] += (
                anchor_key in semantic_keys)
            row_metric["anchor_within_common_k_by_cosine_count"] += (
                rank_min <= common_k)
            row_metric["anchor_within_top8_by_cosine_count"] += rank_min <= 8
            row_metric["cosine_rank_min"] = (rank_min if
                row_metric["cosine_rank_min"] is None else min(
                    row_metric["cosine_rank_min"], rank_min))
            row_metric["cosine_rank_max"] = max(
                row_metric["cosine_rank_max"], rank_max)
            row_metric["cosine_rank_sum"] += rank_min
            row_metric["cosine_tie_query_count"] += tied > 1
            row_metric["common_k_sum"] += common_k

    summaries = {}
    for stratum, row in sorted(metrics.items()):
        count = row["query_count"]
        summaries[stratum] = {
            **row,
            "mean_common_k": row["common_k_sum"] / count if count else 0,
            "mean_best_competition_rank": (
                row["cosine_rank_sum"] / count if count else 0),
        }
        del summaries[stratum]["common_k_sum"]
        del summaries[stratum]["cosine_rank_sum"]
    semantic = {
        "schema_version": "sentientos.federated_semantic_anchor_rank_audit:v1",
        "federated_manifest_digest": query_set["federated_manifest_digest"],
        "query_set_digest": query_set["query_set_digest"],
        "comparison_digest": comparison["comparison_digest"],
        "score_audit_digest": score_audit["audit_digest"],
        "retrieval_implementation_digest": comparison[
            "retrieval_implementation_digest"],
        "semantic_embedder_identity_digest": comparison[
            "semantic_embedder_identity_digest"],
        "cosine_floor_millionths": score_audit[
            "minimum_cosine_similarity_millionths"],
        "source_record_count": len(record_keys),
        "strata": summaries,
        "interpretation": {
            "rank_basis": "cosine_similarity_only;ties_reported_as_best_competition_rank",
            "selection_policy_also_uses_lexical_polarity_and_prompt_budget": True,
            "anchor_coverage_is_independent_relevance_truth": False,
            "reviewer_independence_established": False,
            "gate_qualification": "not_evaluated",
            "cuda_used_by_this_analysis": False,
            "generative_model_invoked": False,
            "learning_established": False,
            "authority": False,
        },
    }
    return {**semantic, "analysis_digest": digest_payload(semantic)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--query-set", type=Path, required=True)
    parser.add_argument("--comparison", type=Path, required=True)
    parser.add_argument("--score-audit", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = analyze(
            manifest=_read_json(args.manifest, label="manifest"),
            query_set=_read_json(args.query_set, label="query_set"),
            comparison=_read_json(args.comparison, label="comparison"),
            score_audit=_read_json(args.score_audit, label="score_audit"),
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False,
            indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps({
        "analysis_digest": report["analysis_digest"],
        "paraphrased_experience": report["strata"].get(
            "paraphrased_experience"),
        "gate_qualification": report["interpretation"]["gate_qualification"],
        "output": str(args.output),
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
