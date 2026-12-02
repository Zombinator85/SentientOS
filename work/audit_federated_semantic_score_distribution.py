"""Summarize a source-bound CPU semantic-score audit without relevance claims."""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.federated_history_source_manifest import (
    digest_payload,
    validate_federated_history_source_manifest,
    validate_federated_retrieval_comparison,
    validate_federated_retrieval_query_set,
)
from sentientos.developmental_history_intervention_experiment import (
    MAX_EXPERIMENT_ARTIFACT_BYTES,
)
from sentientos.resident_developmental_cognition import (
    SEMANTIC_HISTORY_MIN_COSINE_SIMILARITY,
)

_CURRENT_FLOOR_MILLIONTHS = round(
    SEMANTIC_HISTORY_MIN_COSINE_SIMILARITY * 1_000_000)


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("semantic_score_audit_duplicate_json_key")
        value[key] = item
    return value


def _reject_constant(value: str) -> None:
    raise ValueError("semantic_score_audit_invalid_json_constant:" + value)


def _read(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file():
        raise ValueError("semantic_score_audit_input_not_regular")
    if path.stat().st_size > MAX_EXPERIMENT_ARTIFACT_BYTES:
        raise ValueError("semantic_score_audit_input_unbounded")
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise ValueError("semantic_score_audit_input_unreadable") from exc
    if len(raw) > MAX_EXPERIMENT_ARTIFACT_BYTES:
        raise ValueError("semantic_score_audit_input_unbounded")
    try:
        value = json.loads(raw.decode("utf-8"),
            object_pairs_hook=_unique_object, parse_constant=_reject_constant)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("semantic_score_audit_input_unreadable") from exc
    if not isinstance(value, dict):
        raise ValueError("semantic_score_audit_input_not_object")
    return value


def _percentile(values: list[int], fraction: float) -> int | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(fraction * len(ordered)) - 1)]


def build_analysis(*, manifest: dict[str, Any], query_set: dict[str, Any],
        comparison: dict[str, Any], audit: dict[str, Any]) -> dict[str, Any]:
    source_records = validate_federated_history_source_manifest(manifest)
    query_set = validate_federated_retrieval_query_set(
        manifest=manifest, value=query_set)
    comparison = validate_federated_retrieval_comparison(
        manifest=manifest, query_set=query_set, value=comparison)
    audit_semantic = {key: value for key, value in audit.items()
        if key != "audit_digest"}
    if (audit.get("schema_version") !=
            "sentientos.federated_semantic_similarity_audit:v1"
            or audit.get("audit_digest") != digest_payload(audit_semantic)
            or audit.get("federated_manifest_digest") !=
                manifest.get("federated_manifest_digest")
            or audit.get("query_set_digest") != query_set.get("query_set_digest")
            or audit.get("comparison_digest") != comparison.get("comparison_digest")
            or audit.get("semantic_embedder_identity_digest") !=
                comparison.get("semantic_embedder_identity_digest")
            or audit.get("semantic_embedder_device") != "cpu"
            or audit.get("minimum_cosine_similarity_millionths")
                != _CURRENT_FLOOR_MILLIONTHS
            or audit.get("measurement_complete") is not True
            or audit.get("query_count") != len(query_set["questions"])
            or audit.get("queries_without_scores") != []
            or audit.get("semantic_fallback_query_count") != sum(
                row["semantic_fallback_to_lexical"]
                for row in comparison["query_results"])
            or audit.get("generative_model_invoked") is not False):
        raise ValueError("semantic_score_audit_binding_invalid")

    questions = query_set["question_digests"]
    strata = query_set["strata"]
    stratum_by_query = dict(zip(questions, strata, strict=True))
    refs = {(source_id, record_id): record_digest
        for source_id, rows in source_records.items()
        for record_id, record_digest in rows.items()}
    rows_by_query: dict[str, list[dict[str, Any]]] = defaultdict(list)
    seen: set[tuple[str, str, str]] = set()
    for row in audit.get("score_rows", ()):
        if not isinstance(row, dict) or set(row) != {
                "question_digest", "query_stratum", "source_id", "record_id",
                "record_digest", "cosine_similarity_millionths",
                "above_current_floor"}:
            raise ValueError("semantic_score_audit_row_shape_invalid")
        query_digest = row["question_digest"]
        key = (row["source_id"], row["record_id"])
        score = row["cosine_similarity_millionths"]
        identity = (query_digest, *key)
        if (query_digest not in stratum_by_query
                or row["query_stratum"] != stratum_by_query[query_digest]
                or refs.get(key) != row["record_digest"]
                or type(score) is not int or not -1_000_001 <= score <= 1_000_001
                or type(row["above_current_floor"]) is not bool
                or row["above_current_floor"] is not (
                    score >= _CURRENT_FLOOR_MILLIONTHS)
                or identity in seen):
            raise ValueError("semantic_score_audit_row_binding_invalid")
        seen.add(identity)
        rows_by_query[query_digest].append(row)
    if (set(rows_by_query) != set(questions)
            or len(audit["score_rows"]) != audit.get("candidate_score_count")):
        raise ValueError("semantic_score_audit_coverage_invalid")

    threshold_millionths = (200_000, 250_000, 300_000, 350_000,
        400_000, 450_000, 500_000)
    by_stratum: dict[str, list[str]] = defaultdict(list)
    for query_digest, stratum in stratum_by_query.items():
        by_stratum[stratum].append(query_digest)
    strata_summary = []
    threshold_sweep = []
    for stratum in sorted(by_stratum):
        query_ids = by_stratum[stratum]
        stratum_rows = [row for query_id in query_ids
            for row in rows_by_query[query_id]]
        query_maxima = [max(row["cosine_similarity_millionths"]
            for row in rows_by_query[query_id]) for query_id in query_ids]
        at_floor_rows = [row for row in stratum_rows
            if row["above_current_floor"]]
        strata_summary.append({
            "stratum": stratum,
            "query_count": len(query_ids),
            "candidate_score_count": len(stratum_rows),
            "max_candidate_similarity_millionths": {
                "p10": _percentile(query_maxima, 0.10),
                "p50": _percentile(query_maxima, 0.50),
                "p90": _percentile(query_maxima, 0.90),
                "max": max(query_maxima) if query_maxima else None,
            },
            "candidate_pairs_at_current_floor": len(at_floor_rows),
            "queries_with_any_candidate_at_current_floor": sum(
                any(row["above_current_floor"]
                    for row in rows_by_query[query_id]) for query_id in query_ids),
        })
        for threshold in threshold_millionths:
            pair_count = sum(row["cosine_similarity_millionths"] >= threshold
                for row in stratum_rows)
            query_count = sum(any(
                row["cosine_similarity_millionths"] >= threshold
                for row in rows_by_query[query_id]) for query_id in query_ids)
            threshold_sweep.append({
                "stratum": stratum,
                "threshold_millionths": threshold,
                "candidate_pairs_at_or_above_threshold": pair_count,
                "queries_with_any_candidate_at_or_above_threshold": query_count,
            })

    total_candidates = sum(len(rows) for rows in source_records.values())
    complete_corpus_scored = len(seen) == len(questions) * total_candidates
    body = {
        "schema_version": "sentientos.federated_semantic_score_distribution:v1",
        "federated_manifest_digest": manifest["federated_manifest_digest"],
        "query_set_digest": query_set["query_set_digest"],
        "comparison_digest": comparison["comparison_digest"],
        "score_audit_digest": audit["audit_digest"],
        "retrieval_implementation_digest": comparison[
            "retrieval_implementation_digest"],
        "semantic_embedder_identity_digest": audit[
            "semantic_embedder_identity_digest"],
        "query_count": len(questions),
        "source_qualified_record_count": total_candidates,
        "candidate_score_count": len(seen),
        "complete_corpus_candidate_coverage": complete_corpus_scored,
        "strata": strata_summary,
        "threshold_sweep": threshold_sweep,
        "measurement_scope": (
            "CPU cosine-score distribution over the exact frozen queries and "
            "production-sampled candidates"),
        "limitations": [
            "No independent relevance labels are included.",
            "Query strata are construction labels, not blinded adjudication.",
            "Threshold sensitivity does not establish retrieval quality or model benefit.",
            "No retrieval floor or selection policy was changed.",
        ],
        "embedding_inference_performed": True,
        "generative_model_invoked": False,
        "cuda_used": False,
        "learning_established": False,
        "authority": False,
    }
    return {**body, "analysis_digest": digest_payload(body)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--query-set", required=True, type=Path)
    parser.add_argument("--comparison", required=True, type=Path)
    parser.add_argument("--score-audit", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.absolute()
    if (output.exists() or output.is_symlink()
            or not output.parent.is_dir() or output.parent.is_symlink()):
        raise ValueError("semantic_score_distribution_output_invalid")
    analysis = build_analysis(manifest=_read(args.manifest),
        query_set=_read(args.query_set), comparison=_read(args.comparison),
        audit=_read(args.score_audit))
    payload = (json.dumps(analysis, sort_keys=True, indent=2,
        allow_nan=False) + "\n").encode("utf-8")
    descriptor = os.open(str(output), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({"analysis_digest": analysis["analysis_digest"],
        "query_count": analysis["query_count"],
        "candidate_score_count": analysis["candidate_score_count"],
        "complete_corpus_candidate_coverage": analysis[
            "complete_corpus_candidate_coverage"],
        "output": str(output)}, sort_keys=True))


if __name__ == "__main__":
    main()
