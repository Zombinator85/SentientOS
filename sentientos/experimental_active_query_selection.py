"""Answer-free query choice for ambiguity in typed procedure candidates.

The selector chooses an input whose predicted outputs partition the remaining
distinct programs as evenly as possible. It does not receive target labels,
qualify a candidate, or write persistent memory.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

from .experimental_procedural_skill import execute_experimental_candidate

SCHEMA_VERSION = "sentientos.experimental_active_query_selection:v1"
_MAX_CANDIDATES = 4_096
_MAX_PROBES = 256
_MAX_PROGRAM_EVALUATIONS = 65_536
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,255}\Z")


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def select_discriminating_probe(*, candidates: Sequence[Mapping[str, Any]],
        probe_pool: Sequence[Mapping[str, Any]],
        max_program_evaluations: int = _MAX_PROGRAM_EVALUATIONS
        ) -> dict[str, Any]:
    """Choose the answer-free probe with maximum output-partition entropy.

    Candidates sharing the same canonical program count as one hypothesis.
    Probe rows contain only ``probe_id`` and ``input``; expected outputs are
    rejected. Returned receipts expose partition counts and digests, not the
    candidate predictions or a target answer.
    """
    if (not isinstance(candidates, Sequence)
            or isinstance(candidates, (str, bytes))
            or not 1 <= len(candidates) <= _MAX_CANDIDATES
            or any(not isinstance(candidate, Mapping) for candidate in candidates)):
        raise ValueError("active_query_candidates_invalid")
    if (not isinstance(probe_pool, Sequence)
            or isinstance(probe_pool, (str, bytes))
            or not 1 <= len(probe_pool) <= _MAX_PROBES
            or any(not isinstance(row, Mapping)
                or set(row) != {"probe_id", "input"} for row in probe_pool)):
        raise ValueError("active_query_probe_pool_invalid")
    if (type(max_program_evaluations) is not int
            or not 1 <= max_program_evaluations <= _MAX_PROGRAM_EVALUATIONS
            or len(candidates) * len(probe_pool) > max_program_evaluations):
        raise ValueError("active_query_evaluation_bound_invalid")
    ids = [row["probe_id"] for row in probe_pool]
    if (any(not isinstance(value, str) or _IDENTIFIER.fullmatch(value) is None
            for value in ids) or len(ids) != len(set(ids))):
        raise ValueError("active_query_probe_id_invalid")
    input_keys = [_canonical(row["input"]) for row in probe_pool]
    if len(input_keys) != len(set(input_keys)):
        raise ValueError("active_query_probe_input_repeated")

    by_program: dict[str, Mapping[str, Any]] = {}
    candidate_ids: set[str] = set()
    for candidate in candidates:
        candidate_id = candidate.get("candidate_id")
        candidate_digest = candidate.get("candidate_digest")
        program = candidate.get("program")
        if (not isinstance(candidate_id, str) or not candidate_id
                or candidate_id in candidate_ids or not isinstance(program, list)):
            raise ValueError("active_query_candidate_identity_invalid")
        candidate_ids.add(candidate_id)
        semantic = {key: value for key, value in candidate.items()
            if key != "candidate_digest"}
        if candidate_digest != _digest(semantic):
            raise ValueError("active_query_candidate_digest_invalid")
        program_digest = _digest(program)
        by_program.setdefault(program_digest, candidate)
    if len(by_program) * len(probe_pool) > max_program_evaluations:
        raise ValueError("active_query_distinct_program_budget_exceeded")

    program_digests = sorted(by_program)
    program_outputs: dict[str, list[bytes]] = {probe_id: [] for probe_id in ids}
    for probe in probe_pool:
        for program_digest in program_digests:
            output = execute_experimental_candidate(
                by_program[program_digest], probe["input"])
            program_outputs[probe["probe_id"]].append(_canonical(output))

    ranked = []
    for probe in probe_pool:
        outputs = program_outputs[probe["probe_id"]]
        counts = Counter(outputs)
        partitions = sorted(counts.values(), reverse=True)
        probabilities = [count / len(program_digests) for count in partitions]
        entropy = -math.fsum(value * math.log2(value)
            for value in probabilities)
        ranked.append((round(entropy, 12), min(partitions), len(partitions),
            probe["probe_id"], probe["input"], outputs, partitions))
    best = sorted(ranked, key=lambda item: (
        -item[0], -item[1], -item[2], item[3]))[0]
    entropy, _, partition_count, probe_id, probe_input, outputs, partitions = best
    partition_digests = sorted(_digest(output.decode("utf-8"))
        for output in set(outputs))
    semantic = {
        "schema_version": SCHEMA_VERSION,
        "candidate_count": len(candidates),
        "distinct_program_count": len(program_digests),
        "candidate_program_set_digest": _digest(program_digests),
        "probe_pool_digest": _digest([{"probe_id": row["probe_id"],
            "input_digest": _digest(row["input"])} for row in probe_pool]),
        "probe_count": len(probe_pool),
        "program_probe_evaluations": len(program_digests) * len(probe_pool),
        "selected_probe_id": probe_id,
        "selected_probe_input_digest": _digest(probe_input),
        "output_partition_count": partition_count,
        "output_partition_sizes": partitions,
        "output_partition_digests": partition_digests,
        "shannon_entropy_bits_micros": round(entropy * 1_000_000),
        "ranking": "maximum_entropy_then_largest_minimum_partition_then_partition_count_then_lexical_probe_id",
        "target_label_accessed": False,
        "qualification_performed": False,
        "persistent_write_performed": False,
        "authority": False,
    }
    return {**semantic, "selection_digest": _digest(semantic)}


def reverify_discriminating_probe(*, receipt: Mapping[str, Any],
        candidates: Sequence[Mapping[str, Any]],
        probe_pool: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    if not isinstance(receipt, Mapping):
        raise ValueError("active_query_receipt_invalid")
    semantic = {key: value for key, value in receipt.items()
        if key != "selection_digest"}
    if (receipt.get("schema_version") != SCHEMA_VERSION
            or receipt.get("selection_digest") != _digest(semantic)
            or dict(receipt) != select_discriminating_probe(
                candidates=candidates, probe_pool=probe_pool)):
        raise ValueError("active_query_receipt_replay_mismatch")
    return {"schema_version": "sentientos.experimental_active_query_verification:v1",
        "selection_digest": receipt["selection_digest"],
        "selection_replayed": True, "target_label_accessed": False,
        "qualification_performed": False, "authority": False}


def select_longest_text_probe(*, probe_pool: Sequence[Mapping[str, Any]]
        ) -> dict[str, Any]:
    """Choose the public text probe with the most whitespace-separated tokens.

    This fixed heuristic is candidate-independent and performs no procedure
    executions. It is a separate policy from entropy-based active selection.
    """
    if (not isinstance(probe_pool, Sequence)
            or isinstance(probe_pool, (str, bytes))
            or not 1 <= len(probe_pool) <= _MAX_PROBES
            or any(not isinstance(row, Mapping)
                or set(row) != {"probe_id", "input"}
                or not isinstance(row.get("input"), str)
                for row in probe_pool)):
        raise ValueError("active_query_probe_pool_invalid")
    ids = [row["probe_id"] for row in probe_pool]
    if (any(not isinstance(value, str) or _IDENTIFIER.fullmatch(value) is None
            for value in ids) or len(ids) != len(set(ids))):
        raise ValueError("active_query_probe_id_invalid")
    input_keys = [_canonical(row["input"]) for row in probe_pool]
    if len(input_keys) != len(set(input_keys)):
        raise ValueError("active_query_probe_input_repeated")
    token_counts = {row["probe_id"]: len(row["input"].split())
        for row in probe_pool}
    if any(count < 1 for count in token_counts.values()):
        raise ValueError("active_query_text_probe_empty")
    selected = min(probe_pool, key=lambda row: (
        -token_counts[row["probe_id"]], row["probe_id"]))
    semantic = {"schema_version": SCHEMA_VERSION,
        "selection_policy": "maximum_whitespace_token_count_then_lexical_probe_id",
        "candidate_independent": True,
        "candidate_count": None, "distinct_program_count": None,
        "candidate_program_set_digest": None,
        "probe_pool_digest": _digest([{"probe_id": row["probe_id"],
            "input_digest": _digest(row["input"])} for row in probe_pool]),
        "probe_count": len(probe_pool), "program_probe_evaluations": 0,
        "selected_probe_id": selected["probe_id"],
        "selected_probe_input_digest": _digest(selected["input"]),
        "selected_probe_token_count": token_counts[selected["probe_id"]],
        "target_label_accessed": False,
        "qualification_performed": False,
        "persistent_write_performed": False, "authority": False}
    return {**semantic, "selection_digest": _digest(semantic)}
