#!/usr/bin/env python3
"""Audit exact source-anchor coverage in a frozen federated retrieval comparison.

This is a provenance-coverage diagnostic, not a relevance judgment or gate
qualification. It emits aggregate counts only and does not expose queries or
record identifiers.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any, Mapping

from sentientos.federated_history_source_manifest import (
    digest_payload,
    validate_federated_history_source_manifest,
    validate_federated_retrieval_query_set,
    validate_federated_retrieval_comparison,
)


def _read_json(path: Path, *, label: str) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"{label}_read_failed") from exc
    if not isinstance(value, dict):
        raise ValueError(f"{label}_not_object")
    return value


def _ref_key(value: object, *, label: str) -> tuple[str, str, str]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{label}_not_object")
    source_id = value.get("source_id")
    record_id = value.get("record_id")
    record_digest = value.get("record_digest")
    if any(not isinstance(item, str) or not item
            for item in (source_id, record_id, record_digest)):
        raise ValueError(f"{label}_invalid")
    return source_id, record_id, record_digest


def analyze(*, manifest: Mapping[str, Any], query_set: Mapping[str, Any],
        comparison: Mapping[str, Any]) -> dict[str, Any]:
    manifest_value = manifest
    sources = validate_federated_history_source_manifest(manifest_value)
    query_set = validate_federated_retrieval_query_set(
        manifest=manifest_value, value=query_set)
    comparison = validate_federated_retrieval_comparison(
        manifest=manifest_value, query_set=query_set, value=comparison)
    record_keys = {
        (source_id, record_id, record_digest)
        for source_id, records in sources.items()
        for record_id, record_digest in records.items()
    }
    questions = query_set.get("questions")
    question_digests = query_set.get("question_digests")
    anchors = query_set.get("source_experience_refs")
    strata = query_set.get("strata")
    results = comparison.get("query_results")
    if (not isinstance(questions, list) or not questions
            or not isinstance(question_digests, list)
            or not isinstance(anchors, list) or not isinstance(strata, list)
            or not isinstance(results, list)
            or not (len(questions) == len(question_digests) == len(anchors)
                == len(strata) == len(results))):
        raise ValueError("comparison_query_partition_invalid")
    if (comparison.get("query_set_digest") != query_set.get("query_set_digest")
            or comparison.get("federated_manifest_digest")
                != query_set.get("federated_manifest_digest")):
        raise ValueError("comparison_source_binding_mismatch")

    aggregates: dict[str, dict[str, Any]] = defaultdict(lambda: {
        "query_count": 0,
        "source_anchor_count": 0,
        "lexical_anchor_hits_at_common_k": 0,
        "semantic_anchor_hits_at_common_k": 0,
        "candidate_union_count": 0,
        "common_k_sum": 0,
        "common_k_min": None,
        "common_k_max": 0,
    })
    selected_record_count = 0
    fallback_count = 0
    for question_digest, anchor, stratum, result in zip(
            question_digests, anchors, strata, results, strict=True):
        if (not isinstance(result, Mapping)
                or result.get("question_digest") != question_digest
                or not isinstance(stratum, str) or not stratum):
            raise ValueError("comparison_query_binding_invalid")
        if isinstance(anchor, Mapping):
            anchor_values = (anchor,)
        elif isinstance(anchor, list):
            anchor_values = tuple(anchor)
        else:
            raise ValueError("source_anchor_shape_invalid")
        anchor_keys = {_ref_key(value, label="source_anchor")
            for value in anchor_values}
        if not anchor_keys or not anchor_keys <= record_keys:
            raise ValueError("source_anchor_manifest_mismatch")
        lexical = result.get("lexical_selected_refs")
        semantic = result.get("semantic_selected_refs")
        if not isinstance(lexical, list) or not isinstance(semantic, list):
            raise ValueError("selected_ref_lists_invalid")
        lexical_keys = tuple(_ref_key(value, label="lexical_selected_ref")
            for value in lexical)
        semantic_keys = tuple(_ref_key(value, label="semantic_selected_ref")
            for value in semantic)
        if (len(set(lexical_keys)) != len(lexical_keys)
                or len(set(semantic_keys)) != len(semantic_keys)
                or not set(lexical_keys) <= record_keys
                or not set(semantic_keys) <= record_keys):
            raise ValueError("selected_ref_manifest_mismatch")
        common_k = min(len(lexical_keys), len(semantic_keys))
        row = aggregates[stratum]
        row["query_count"] += 1
        row["source_anchor_count"] += len(anchor_keys)
        row["lexical_anchor_hits_at_common_k"] += bool(
            anchor_keys & set(lexical_keys[:common_k]))
        row["semantic_anchor_hits_at_common_k"] += bool(
            anchor_keys & set(semantic_keys[:common_k]))
        row["candidate_union_count"] += len(
            set(lexical_keys) | set(semantic_keys))
        row["common_k_sum"] += common_k
        row["common_k_min"] = (common_k if row["common_k_min"] is None
            else min(row["common_k_min"], common_k))
        row["common_k_max"] = max(row["common_k_max"], common_k)
        selected_record_count += len(lexical_keys) + len(semantic_keys)
        fallback_count += result.get("semantic_fallback_to_lexical") is True

    strata_summary = {}
    for stratum, row in sorted(aggregates.items()):
        count = row["query_count"]
        strata_summary[stratum] = {
            **row,
            "mean_common_k": (row["common_k_sum"] / count if count else 0),
        }
        del strata_summary[stratum]["common_k_sum"]

    query_count = len(questions)
    full_review_pair_count = query_count * len(record_keys)
    candidate_union_count = sum(row["candidate_union_count"]
        for row in aggregates.values())
    semantic_identity = comparison.get("semantic_embedder_identity_digest")
    semantic_policy = comparison.get("semantic_policy_id")
    lexical_policy = comparison.get("lexical_policy_id")
    semantic_retrieval_source_digest = comparison.get(
        "retrieval_implementation_digest")
    if not all(isinstance(value, str) and value for value in (
            semantic_identity, semantic_policy, lexical_policy,
            semantic_retrieval_source_digest)):
        raise ValueError("comparison_policy_binding_missing")

    semantic = {
        "schema_version": "sentientos.federated_semantic_anchor_recall_audit:v1",
        "federated_manifest_digest": query_set["federated_manifest_digest"],
        "query_set_digest": query_set["query_set_digest"],
        "comparison_digest": comparison.get("comparison_digest"),
        "retrieval_implementation_digest": semantic_retrieval_source_digest,
        "lexical_policy_id": lexical_policy,
        "semantic_policy_id": semantic_policy,
        "semantic_embedder_identity_digest": semantic_identity,
        "query_count": query_count,
        "source_record_count": len(record_keys),
        "exhaustive_query_record_pair_count": full_review_pair_count,
        "candidate_union_count_across_selected_lists": candidate_union_count,
        "candidate_union_reduction_basis_points": (
            round((1 - candidate_union_count / full_review_pair_count) * 10_000)
            if full_review_pair_count else 0),
        "selected_list_reference_count": selected_record_count,
        "semantic_fallback_query_count": fallback_count,
        "strata": strata_summary,
        "interpretation": {
            "metric": "exact provenance-anchor coverage at per-query common k",
            "is_relevance_judgment": False,
            "source_experience_independence_verified": False,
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
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = analyze(
            manifest=_read_json(args.manifest, label="manifest"),
            query_set=_read_json(args.query_set, label="query_set"),
            comparison=_read_json(args.comparison, label="comparison"),
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False,
            indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps({
        "analysis_digest": report["analysis_digest"],
        "query_count": report["query_count"],
        "source_record_count": report["source_record_count"],
        "candidate_union_count_across_selected_lists":
            report["candidate_union_count_across_selected_lists"],
        "gate_qualification": report["interpretation"]["gate_qualification"],
        "output": str(args.output),
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
