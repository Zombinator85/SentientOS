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


def _canonical_digest(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def _read_score(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("shadow_score_object_required")
    if value.get("schema_version") != "sentientos.negative_guidance_shadow_score:v4":
        raise ValueError("support_range_shadow_score_v4_required")
    semantic = {key: item for key, item in value.items()
        if key not in {"shadow_score_digest", "owner_score_digest",
            "owner_score_recomputed_match", "owner_score_mismatch_fields",
            "raw_prompts_and_model_outputs_excluded"}}
    if (value.get("shadow_score_digest") != _canonical_digest(semantic)
            or value.get("owner_score_recomputed_match") is not True
            or value.get("raw_prompts_and_model_outputs_excluded") is not True
            or value.get("independent_scorer_attested") is not False
            or value.get("authority") is not False
            or value.get("learning_established") is not False):
        raise ValueError("shadow_score_digest_or_posture_invalid")
    protocol_digest = value.get("protocol_digest")
    if not isinstance(protocol_digest, str) or not protocol_digest.startswith("sha256:"):
        raise ValueError("shadow_score_protocol_digest_invalid")
    probe_count = value.get("probe_count")
    diagnostics = value.get("source_example_relation_fit_diagnostics")
    if (type(probe_count) is not int or probe_count <= 0
            or not isinstance(diagnostics, Mapping)
            or set(diagnostics) != set(ARMS)):
        raise ValueError("support_range_diagnostic_shape_invalid")
    normalized = {}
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
    semantic = {
        "schema_version": "sentientos.supported_relation_range_score_audit:v1",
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
