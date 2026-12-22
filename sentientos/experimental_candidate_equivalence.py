"""Conservative exact rewrites for typed experimental procedure candidates."""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Any


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _non_whitespace_affix(operation: Mapping[str, Any]) -> bool:
    return (operation.get("op") in {"text_prefix", "text_suffix"}
        and set(operation) == {"op", "value"}
        and isinstance(operation.get("value"), str)
        and not any(character.isspace() for character in operation["value"]))


def _procedure_leaves(program: Sequence[Mapping[str, Any]]):
    leaves = []
    for operation in program:
        if operation.get("op") == "procedure_call":
            skill = operation.get("skill")
            if not isinstance(skill, Mapping) or not isinstance(
                    skill.get("program"), list):
                return None
            nested = _procedure_leaves(skill["program"])
            if nested is None:
                return None
            leaves.extend(nested)
        else:
            leaves.append(dict(operation))
    return leaves


def normalize_candidate_program(program: Sequence[Mapping[str, Any]], *,
        normalization_version: int = 1) -> dict[str, Any]:
    """Apply conservative exact rewrites used only for computation reuse.

    `text_split_whitespace` followed by `sequence_join_whitespace` is an
    identity after a prior sequence join if only whitespace-free text affixes
    intervene. The prior join is accepted only when its input tokens came from
    whitespace splitting and underwent token-preserving reverse/rotate ops.
    Normalization version 1 preserves the original split/join rewrite only.
    Version 2 additionally uses the fact that independent text rewrites
    commute and repeating an identical rewrite is idempotent. Procedure-call
    programs containing only pairwise-disjoint `text_replace_after_token`
    leaves can then be represented as a sorted set of those leaves. Both
    versions leave all other programs unchanged.
    """
    if (not isinstance(program, Sequence) or isinstance(program, (str, bytes))
            or any(not isinstance(operation, Mapping) for operation in program)):
        raise ValueError("candidate_equivalence_program_invalid")
    if type(normalization_version) is not int or normalization_version not in {1, 2}:
        raise ValueError("candidate_equivalence_version_invalid")
    normalized = [dict(operation) for operation in program]
    applied = False
    normalization_rule = "none"
    if (len(normalized) >= 4
            and normalized[-2] == {"op": "text_split_whitespace"}
            and normalized[-1] == {"op": "sequence_join_whitespace"}):
        prior_join = next((index for index in range(len(normalized) - 3, -1, -1)
            if normalized[index] == {"op": "sequence_join_whitespace"}), None)
        if prior_join is not None and all(_non_whitespace_affix(operation)
                for operation in normalized[prior_join + 1:-2]):
            prior_split = next((index for index in range(prior_join - 1, -1, -1)
                if normalized[index] == {"op": "text_split_whitespace"}), None)
            if (prior_split is not None and all(operation.get("op") in {
                    "sequence_reverse", "sequence_rotate_left"}
                    for operation in normalized[prior_split + 1:prior_join])):
                normalized = normalized[:-2]
                applied = True
                normalization_rule = "split_join_identity_after_canonical_join"
    if normalization_version == 2 and not applied:
        leaves = _procedure_leaves(normalized) or []
        if (leaves and all(operation.get("op") == "text_replace_after_token"
                and set(operation) == {"op", "preceding_token",
                    "target_token", "replacement"}
                for operation in leaves)):
            unique = {_canonical(operation): operation for operation in leaves}
            unique_leaves = list(unique.values())
            pairwise_disjoint = all(
                {left["preceding_token"], left["target_token"],
                    left["replacement"]}.isdisjoint({right["preceding_token"],
                    right["target_token"], right["replacement"]})
                for index, left in enumerate(unique_leaves)
                for right in unique_leaves[index + 1:])
            if pairwise_disjoint:
                canonical_leaves = sorted(unique_leaves, key=_canonical)
                if len(unique_leaves) < len(leaves) or normalized != canonical_leaves:
                    normalized = canonical_leaves
                    applied = True
                    normalization_rule = (
                        "idempotent_commuting_text_rewrite_leaf_set")
    semantic = {"schema_version": (
            "sentientos.experimental_candidate_equivalence:v2"
            if normalization_version == 2 else
            "sentientos.experimental_candidate_equivalence:v1"),
        "normalized_program": normalized,
        "normalization_rule": normalization_rule,
        "program_digest": _digest(program),
        "normalized_program_digest": _digest(normalized),
        "rewrite_applied": applied,
        "authority": False}
    return {**semantic, "normalization_digest": _digest(semantic)}


def group_candidate_programs(candidates: Sequence[Mapping[str, Any]], *,
        normalization_version: int = 1) -> dict[str, Any]:
    if (not isinstance(candidates, Sequence)
            or isinstance(candidates, (str, bytes))
            or any(not isinstance(candidate, Mapping)
                or not isinstance(candidate.get("program"), list)
                for candidate in candidates)):
        raise ValueError("candidate_equivalence_candidates_invalid")
    if type(normalization_version) is not int or normalization_version not in {1, 2}:
        raise ValueError("candidate_equivalence_version_invalid")
    groups: dict[str, list[str]] = {}
    receipts = []
    for candidate in candidates:
        normalized = normalize_candidate_program(candidate["program"],
            normalization_version=normalization_version)
        groups.setdefault(normalized["normalized_program_digest"], []).append(
            candidate["candidate_digest"])
        receipts.append({"candidate_id": candidate["candidate_id"],
            "candidate_digest": candidate["candidate_digest"],
            "program_digest": normalized["program_digest"],
            "normalized_program_digest": normalized[
                "normalized_program_digest"],
            "rewrite_applied": normalized["rewrite_applied"],
            "normalization_digest": normalized["normalization_digest"]})
    semantic = {"schema_version": (
            "sentientos.experimental_candidate_equivalence_groups:v2"
            if normalization_version == 2 else
            "sentientos.experimental_candidate_equivalence_groups:v1"),
        "candidate_count": len(candidates),
        "equivalence_class_count": len(groups),
        "classes": [{"normalized_program_digest": key,
            "candidate_digests": sorted(values)}
            for key, values in sorted(groups.items())],
        "candidate_receipts": receipts,
        "empirical_outputs_used": False, "authority": False}
    return {**semantic, "grouping_digest": _digest(semantic)}
