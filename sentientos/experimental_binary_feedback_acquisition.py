"""Bounded candidate acquisition using binary output-match feedback.

The selector chooses a candidate-output predicate that most evenly splits a
finite procedure pool. The evaluator answers only whether the target output
matches that candidate's prediction; target output values are never accepted
by the learner-facing update function. This is an experimental CPU-only
workbench surface and does not qualify or persist procedures.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections.abc import Mapping, Sequence
from typing import Any

from .experimental_procedural_skill import execute_experimental_candidate

QUERY_SCHEMA = "sentientos.binary_feedback_candidate_query:v1"
UPDATE_SCHEMA = "sentientos.binary_feedback_candidate_update:v1"
QUERY_POLICY_MAX_ENTROPY = "maximum_entropy:v1"
QUERY_POLICY_FIRST_SPLIT = "first_discriminating_split:v1"
_QUERY_RANKING_MAX_ENTROPY = (
    "maximum_binary_entropy_then_largest_minimum_partition_then_probe_id_then_output_digest_then_candidate_digest")
_QUERY_RANKING_FIRST_SPLIT = (
    "probe_id_then_output_digest_then_candidate_digest")
_MAX_CANDIDATES = 4_096
_MAX_PROBES = 256
_MAX_PROGRAM_EVALUATIONS = 65_536
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,255}\Z")


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _validated_candidates(candidates: Sequence[Mapping[str, Any]]) -> tuple[
        dict[str, Mapping[str, Any]], dict[str, str], list[str]]:
    if (not isinstance(candidates, Sequence)
            or isinstance(candidates, (str, bytes))
            or not 1 <= len(candidates) <= _MAX_CANDIDATES
            or any(not isinstance(candidate, Mapping)
                for candidate in candidates)):
        raise ValueError("binary_feedback_candidates_invalid")
    by_program: dict[str, Mapping[str, Any]] = {}
    program_by_candidate: dict[str, str] = {}
    candidate_ids: set[str] = set()
    for candidate in candidates:
        candidate_id = candidate.get("candidate_id")
        candidate_digest = candidate.get("candidate_digest")
        program = candidate.get("program")
        if (not isinstance(candidate_id, str)
                or _IDENTIFIER.fullmatch(candidate_id) is None
                or candidate_id in candidate_ids
                or not isinstance(program, list)):
            raise ValueError("binary_feedback_candidate_identity_invalid")
        candidate_ids.add(candidate_id)
        semantic = {key: value for key, value in candidate.items()
            if key != "candidate_digest"}
        if not isinstance(candidate_digest, str) or candidate_digest != _digest(
                semantic):
            raise ValueError("binary_feedback_candidate_digest_invalid")
        program_digest = _digest(program)
        program_by_candidate[candidate_digest] = program_digest
        current = by_program.get(program_digest)
        if (current is None or candidate_digest
                < current["candidate_digest"]):
            by_program[program_digest] = candidate
    return by_program, program_by_candidate, sorted(program_by_candidate)


def _validated_probe_pool(probe_pool: Sequence[Mapping[str, Any]]) -> list[
        Mapping[str, Any]]:
    if (not isinstance(probe_pool, Sequence)
            or isinstance(probe_pool, (str, bytes))
            or not 1 <= len(probe_pool) <= _MAX_PROBES
            or any(not isinstance(row, Mapping)
                or set(row) != {"probe_id", "input"} for row in probe_pool)):
        raise ValueError("binary_feedback_probe_pool_invalid")
    ids = [row["probe_id"] for row in probe_pool]
    if (any(not isinstance(value, str) or _IDENTIFIER.fullmatch(value) is None
            for value in ids) or len(ids) != len(set(ids))):
        raise ValueError("binary_feedback_probe_id_invalid")
    inputs = [_canonical(row["input"]) for row in probe_pool]
    if len(inputs) != len(set(inputs)):
        raise ValueError("binary_feedback_probe_input_repeated")
    return list(probe_pool)


def _prediction_index(*, candidates: Sequence[Mapping[str, Any]],
        probes: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Compute output digests once for a complete query pool."""
    by_program, _, _ = _validated_candidates(candidates)
    if len(by_program) * len(probes) > _MAX_PROGRAM_EVALUATIONS:
        raise ValueError("binary_feedback_evaluation_bound_invalid")
    outputs = {probe["probe_id"]: {
        program_digest: _digest(execute_experimental_candidate(candidate,
            probe["input"]))
        for program_digest, candidate in by_program.items()}
        for probe in probes}
    pool_digest = _digest([{"probe_id": row["probe_id"],
        "input_digest": _digest(row["input"])} for row in probes])
    return {"probe_pool_digest": pool_digest, "outputs": outputs}


def _select_binary_output_match_query(*,
        candidates: Sequence[Mapping[str, Any]],
        probe_pool: Sequence[Mapping[str, Any]],
        max_program_evaluations: int = _MAX_PROGRAM_EVALUATIONS,
        query_policy_id: str = QUERY_POLICY_MAX_ENTROPY,
        _cached_prediction_digests: Mapping[str, Any] | None = None
        ) -> dict[str, Any]:
    """Choose one bounded binary query using a fixed, named query policy.

    The receipt names a representative candidate and probe by digest and
    exposes the output digest, never its value or a target answer. Duplicate
    executable programs count as one hypothesis for partition ranking. The
    first-split policy chooses the lexicographically first discriminating
    probe/output pair; the maximum-entropy policy remains the default.
    """
    if (not isinstance(query_policy_id, str)
            or query_policy_id not in {QUERY_POLICY_MAX_ENTROPY,
            QUERY_POLICY_FIRST_SPLIT}):
        raise ValueError("binary_feedback_query_policy_invalid")
    by_program, _, candidate_digests = _validated_candidates(candidates)
    probes = _validated_probe_pool(probe_pool)
    if (type(max_program_evaluations) is not int
            or not 1 <= max_program_evaluations <= _MAX_PROGRAM_EVALUATIONS
            or len(by_program) * len(probes) > max_program_evaluations):
        raise ValueError("binary_feedback_evaluation_bound_invalid")

    pool_digest = _digest([{"probe_id": row["probe_id"],
        "input_digest": _digest(row["input"])} for row in probes])
    cached_outputs = None
    if _cached_prediction_digests is not None:
        if (not isinstance(_cached_prediction_digests, Mapping)
                or set(_cached_prediction_digests) != {
                    "probe_pool_digest", "outputs"}
                or _cached_prediction_digests.get("probe_pool_digest")
                    != pool_digest
                or not isinstance(_cached_prediction_digests.get("outputs"),
                    Mapping)):
            raise ValueError("binary_feedback_prediction_cache_invalid")
        cached_outputs = _cached_prediction_digests["outputs"]

    predictions: dict[str, dict[str, list[str]]] = {}
    for probe in probes:
        by_output: dict[str, list[str]] = {}
        for program_digest, candidate in by_program.items():
            if cached_outputs is None:
                output_digest = _digest(execute_experimental_candidate(
                    candidate, probe["input"]))
            else:
                try:
                    output_digest = cached_outputs[
                        probe["probe_id"]][program_digest]
                except (KeyError, TypeError) as exc:
                    raise ValueError(
                        "binary_feedback_prediction_cache_invalid") from exc
                if (not isinstance(output_digest, str)
                        or _DIGEST.fullmatch(output_digest) is None):
                    raise ValueError(
                        "binary_feedback_prediction_cache_invalid")
            by_output.setdefault(output_digest, []).append(program_digest)
        predictions[probe["probe_id"]] = by_output

    program_count = len(by_program)
    program_set_digest = _digest(sorted(by_program))
    pool_digest = _digest([{"probe_id": row["probe_id"],
        "input_digest": _digest(row["input"])} for row in probes])
    base = {
        "schema_version": QUERY_SCHEMA,
        "candidate_count": len(candidates),
        "distinct_program_count": program_count,
        "candidate_program_set_digest": program_set_digest,
        "candidate_digest_set_digest": _digest(candidate_digests),
        "probe_pool_digest": pool_digest,
        "probe_count": len(probes),
        "program_probe_evaluations": program_count * len(probes),
        "feedback_channel": "binary_candidate_output_match",
        "maximum_feedback_information_bits": 1,
        "target_output_value_accessed": False,
        "qualification_performed": False,
        "persistent_write_performed": False,
        "authority": False,
    }
    if program_count == 1:
        semantic = {**base, "status": "candidate_unique",
            "selected_probe_id": None,
            "selected_probe_input_digest": None,
            "representative_candidate_digest": None,
            "predicted_output_digest": None,
            "match_program_count": 1,
            "nonmatch_program_count": 0,
            "binary_entropy_bits_micros": 0}
        return {**semantic, "query_digest": _digest(semantic)}

    ranked: list[tuple[float, int, str, str, str, int]] = []
    for probe in probes:
        for output_digest, program_digests in predictions[
                probe["probe_id"]].items():
            match_count = len(program_digests)
            nonmatch_count = program_count - match_count
            if match_count == 0 or nonmatch_count == 0:
                continue
            probability = match_count / program_count
            entropy = -(probability * math.log2(probability)
                + (1 - probability) * math.log2(1 - probability))
            representative = min(program_digests,
                key=lambda item: by_program[item]["candidate_digest"])
            ranked.append((round(entropy, 12), min(match_count, nonmatch_count),
                probe["probe_id"], output_digest,
                by_program[representative]["candidate_digest"], match_count))

    if not ranked:
        semantic = {**base, "status": "no_discriminating_query",
            "selected_probe_id": None,
            "selected_probe_input_digest": None,
            "representative_candidate_digest": None,
            "predicted_output_digest": None,
            "match_program_count": None,
            "nonmatch_program_count": None,
            "binary_entropy_bits_micros": 0}
        return {**semantic, "query_digest": _digest(semantic)}

    if query_policy_id == QUERY_POLICY_MAX_ENTROPY:
        chosen = min(ranked,
            key=lambda row: (-row[0], -row[1], row[2], row[3], row[4]))
        ranking = _QUERY_RANKING_MAX_ENTROPY
    else:
        chosen = min(ranked, key=lambda row: (row[2], row[3], row[4]))
        ranking = _QUERY_RANKING_FIRST_SPLIT
    entropy, _, probe_id, output_digest, representative_digest, match_count = chosen
    selected_probe = next(row for row in probes if row["probe_id"] == probe_id)
    semantic = {**base, "status": "query_selected",
        "selected_probe_id": probe_id,
        "selected_probe_input_digest": _digest(selected_probe["input"]),
        "representative_candidate_digest": representative_digest,
        "predicted_output_digest": output_digest,
        "match_program_count": match_count,
        "nonmatch_program_count": program_count - match_count,
        "binary_entropy_bits_micros": round(entropy * 1_000_000),
        "ranking": ranking}
    return {**semantic, "query_digest": _digest(semantic)}


def select_binary_output_match_query(*,
        candidates: Sequence[Mapping[str, Any]],
        probe_pool: Sequence[Mapping[str, Any]],
        max_program_evaluations: int = _MAX_PROGRAM_EVALUATIONS,
        query_policy_id: str = QUERY_POLICY_MAX_ENTROPY) -> dict[str, Any]:
    """Select a binary query without accepting externally supplied cache data."""
    return _select_binary_output_match_query(candidates=candidates,
        probe_pool=probe_pool, max_program_evaluations=max_program_evaluations,
        query_policy_id=query_policy_id)


def _verify_query_binding(*, query: Mapping[str, Any],
        candidates: Sequence[Mapping[str, Any]],
        probe_pool: Sequence[Mapping[str, Any]],
        cached_prediction_digests: Mapping[str, Any] | None = None
        ) -> tuple[
            dict[str, Mapping[str, Any]], dict[str, str], list[str],
            Mapping[str, Any], set[str]]:
    selected_fields = {
        "schema_version", "candidate_count", "distinct_program_count",
        "candidate_program_set_digest", "candidate_digest_set_digest",
        "probe_pool_digest", "probe_count", "program_probe_evaluations",
        "feedback_channel", "maximum_feedback_information_bits",
        "target_output_value_accessed", "qualification_performed",
        "persistent_write_performed", "authority", "status",
        "selected_probe_id", "selected_probe_input_digest",
        "representative_candidate_digest", "predicted_output_digest",
        "match_program_count", "nonmatch_program_count",
        "binary_entropy_bits_micros", "ranking", "query_digest",
    }
    if set(query) != selected_fields:
        raise ValueError("binary_feedback_query_invalid")
    semantic = {key: value for key, value in query.items()
        if key != "query_digest"}
    if (query.get("schema_version") != QUERY_SCHEMA
            or query.get("query_digest") != _digest(semantic)
            or query.get("status") != "query_selected"):
        raise ValueError("binary_feedback_query_invalid")
    by_program, program_by_candidate, candidate_digests = (
        _validated_candidates(candidates))
    probes = _validated_probe_pool(probe_pool)
    program_count = len(by_program)
    expected_pool_digest = _digest([{"probe_id": row["probe_id"],
        "input_digest": _digest(row["input"])} for row in probes])
    if (query.get("candidate_count") != len(candidates)
            or query.get("distinct_program_count") != program_count
            or query.get("candidate_program_set_digest")
                != _digest(sorted(by_program))
            or query.get("candidate_digest_set_digest")
                != _digest(candidate_digests)
            or query.get("probe_pool_digest") != expected_pool_digest
            or query.get("probe_count") != len(probes)
            or query.get("program_probe_evaluations")
                != program_count * len(probes)
            or query.get("feedback_channel")
                != "binary_candidate_output_match"
            or query.get("maximum_feedback_information_bits") != 1
            or query.get("target_output_value_accessed") is not False
            or query.get("qualification_performed") is not False
            or query.get("persistent_write_performed") is not False
            or query.get("authority") is not False
            or query.get("ranking") not in {
                _QUERY_RANKING_MAX_ENTROPY, _QUERY_RANKING_FIRST_SPLIT}
            or type(query.get("binary_entropy_bits_micros")) is not int
            or query["binary_entropy_bits_micros"] <= 0):
        raise ValueError("binary_feedback_query_binding_invalid")
    probe_id = query.get("selected_probe_id")
    if not isinstance(probe_id, str):
        raise ValueError("binary_feedback_query_probe_invalid")
    probe = next((row for row in probes if row["probe_id"] == probe_id), None)
    representative_digest = query.get("representative_candidate_digest")
    output_digest = query.get("predicted_output_digest")
    if (probe is None
            or query.get("selected_probe_input_digest")
                != _digest(probe["input"])
            or not isinstance(representative_digest, str)
            or _DIGEST.fullmatch(representative_digest) is None
            or representative_digest not in program_by_candidate
            or not isinstance(output_digest, str)
            or _DIGEST.fullmatch(output_digest) is None):
        raise ValueError("binary_feedback_query_probe_invalid")
    representative_program = program_by_candidate[representative_digest]
    representative = by_program[representative_program]
    cached_outputs = None
    if cached_prediction_digests is not None:
        expected_pool_digest = _digest([{"probe_id": row["probe_id"],
            "input_digest": _digest(row["input"])} for row in probes])
        if (not isinstance(cached_prediction_digests, Mapping)
                or set(cached_prediction_digests) != {
                    "probe_pool_digest", "outputs"}
                or cached_prediction_digests.get("probe_pool_digest")
                    != expected_pool_digest
                or not isinstance(cached_prediction_digests.get("outputs"),
                    Mapping)):
            raise ValueError("binary_feedback_prediction_cache_invalid")
        cached_outputs = cached_prediction_digests["outputs"]
    if cached_outputs is None:
        representative_output_digest = _digest(execute_experimental_candidate(
            representative, probe["input"]))
    else:
        try:
            representative_output_digest = cached_outputs[
                probe_id][representative_program]
        except (KeyError, TypeError) as exc:
            raise ValueError(
                "binary_feedback_prediction_cache_invalid") from exc
    if representative_output_digest != output_digest:
        raise ValueError("binary_feedback_query_prediction_invalid")
    if cached_outputs is None:
        matching_programs = {
            program_digest for program_digest, candidate in by_program.items()
            if _digest(execute_experimental_candidate(candidate,
                probe["input"])) == output_digest
        }
    else:
        try:
            probe_outputs = cached_outputs[probe_id]
            matching_programs = {program_digest
                for program_digest in by_program
                if probe_outputs[program_digest] == output_digest}
        except (KeyError, TypeError) as exc:
            raise ValueError(
                "binary_feedback_prediction_cache_invalid") from exc
    match_count = len(matching_programs)
    if (not 0 < match_count < program_count
            or query.get("match_program_count") != match_count
            or query.get("nonmatch_program_count") != program_count - match_count):
        raise ValueError("binary_feedback_query_partition_invalid")
    return (by_program, program_by_candidate, candidate_digests, probe,
        matching_programs)


def _apply_binary_output_match_feedback(*,
        query: Mapping[str, Any],
        candidates: Sequence[Mapping[str, Any]],
        probe_pool: Sequence[Mapping[str, Any]],
        target_output_matches_prediction: bool,
        _cached_prediction_digests: Mapping[str, Any] | None = None
        ) -> dict[str, Any]:
    """Narrow candidates from one boolean response without target values."""
    if type(target_output_matches_prediction) is not bool:
        raise ValueError("binary_feedback_response_must_be_boolean")
    if not isinstance(query, Mapping):
        raise ValueError("binary_feedback_query_invalid")
    (by_program, program_by_candidate, candidate_digests, _,
        matching_programs) = _verify_query_binding(query=query,
            candidates=candidates, probe_pool=probe_pool,
            cached_prediction_digests=_cached_prediction_digests)
    survivors = [candidate for candidate in candidates
        if ((program_by_candidate[candidate["candidate_digest"]]
                in matching_programs) is target_output_matches_prediction)]
    survivor_digests = [candidate["candidate_digest"] for candidate in survivors]
    semantic = {
        "schema_version": UPDATE_SCHEMA,
        "query_digest": query["query_digest"],
        "candidate_digest_set_digest": _digest(candidate_digests),
        "target_output_matches_prediction": target_output_matches_prediction,
        "candidate_count_before": len(candidates),
        "distinct_program_count_before": len(by_program),
        "candidate_count_after": len(survivors),
        "distinct_program_count_after": len({
            program_by_candidate[digest] for digest in survivor_digests}),
        "survivor_candidate_digests": survivor_digests,
        "binary_feedback_records_used": 1,
        "feedback_filter_program_evaluations": len(by_program),
        "query_selection_recomputed_by_update": False,
        "target_feedback_value_accessed": True,
        "target_output_value_accessed": False,
        "feedback_proof_verified": False,
        "qualification_performed": False,
        "persistent_write_performed": False,
        "authority": False,
    }
    return {**semantic, "update_digest": _digest(semantic)}


def apply_binary_output_match_feedback(*,
        query: Mapping[str, Any],
        candidates: Sequence[Mapping[str, Any]],
        probe_pool: Sequence[Mapping[str, Any]],
        target_output_matches_prediction: bool) -> dict[str, Any]:
    """Narrow candidates without allowing callers to supply prediction cache."""
    return _apply_binary_output_match_feedback(query=query,
        candidates=candidates, probe_pool=probe_pool,
        target_output_matches_prediction=target_output_matches_prediction)


def reverify_binary_output_match_feedback(*, update: Mapping[str, Any],
        query: Mapping[str, Any],
        candidates: Sequence[Mapping[str, Any]],
        probe_pool: Sequence[Mapping[str, Any]],
        target_output_matches_prediction: bool) -> dict[str, Any]:
    """Replay query choice and the exact candidate partition update."""
    if not isinstance(query, Mapping):
        raise ValueError("binary_feedback_query_replay_mismatch")
    policy_id = (QUERY_POLICY_MAX_ENTROPY
        if query.get("ranking") == _QUERY_RANKING_MAX_ENTROPY
        else QUERY_POLICY_FIRST_SPLIT
        if query.get("ranking") == _QUERY_RANKING_FIRST_SPLIT else None)
    if policy_id is None:
        raise ValueError("binary_feedback_query_replay_mismatch")
    expected_query = select_binary_output_match_query(
        candidates=candidates, probe_pool=probe_pool,
        query_policy_id=policy_id)
    if not isinstance(query, Mapping) or dict(query) != expected_query:
        raise ValueError("binary_feedback_query_replay_mismatch")
    expected = apply_binary_output_match_feedback(
        query=query, candidates=candidates, probe_pool=probe_pool,
        target_output_matches_prediction=target_output_matches_prediction)
    if not isinstance(update, Mapping) or dict(update) != expected:
        raise ValueError("binary_feedback_update_replay_mismatch")
    return {
        "schema_version":
            "sentientos.binary_feedback_candidate_update_verification:v1",
        "update_digest": expected["update_digest"],
        "query_selection_replayed": True,
        "binary_response_replayed": True,
        "target_output_value_accessed": False,
        "qualification_performed": False,
        "authority": False,
    }


def apply_verified_binary_feedback_sequence(*, candidates: Sequence[
        Mapping[str, Any]], probe_pool: Sequence[Mapping[str, Any]],
        feedback_records: Sequence[Mapping[str, Any]],
        feedback_evidence_verifier: Any,
        query_policy_id: str = QUERY_POLICY_MAX_ENTROPY) -> dict[str, Any]:
    """Replay a bounded binary-query ledger against verified evaluator proofs.

    Each record must bind the exact deterministic query, current candidate set,
    probe, and boolean response. The callback verifies that evidence reference
    outside this module; this function never receives a target output value.
    """
    if (not isinstance(query_policy_id, str)
            or query_policy_id not in {QUERY_POLICY_MAX_ENTROPY,
            QUERY_POLICY_FIRST_SPLIT}
            or not isinstance(feedback_records, Sequence)
            or isinstance(feedback_records, (str, bytes))
            or not 1 <= len(feedback_records) <= _MAX_CANDIDATES
            or not callable(feedback_evidence_verifier)):
        raise ValueError("binary_feedback_sequence_input_invalid")
    current = list(candidates)
    if not current:
        raise ValueError("binary_feedback_sequence_candidates_invalid")
    by_program, _, _ = _validated_candidates(current)
    if len(by_program) < 2:
        raise ValueError("binary_feedback_sequence_needs_multiple_programs")
    probes = _validated_probe_pool(probe_pool)
    cached_prediction_digests: dict[str, Any] | None = None
    updates: list[dict[str, Any]] = []
    evidence_refs: list[dict[str, Any]] = []
    seen_evidence_ids: set[str] = set()
    for index, record in enumerate(feedback_records):
        if (not isinstance(record, Mapping)
                or set(record) != {"query", "response", "evidence_ref"}
                or not isinstance(record.get("query"), Mapping)
                or type(record.get("response")) is not bool
                or not isinstance(record.get("evidence_ref"), Mapping)):
            raise ValueError("binary_feedback_sequence_record_invalid")
        if cached_prediction_digests is None:
            cached_prediction_digests = _prediction_index(candidates=current,
                probes=probes)
        query = dict(record["query"])
        expected_query = _select_binary_output_match_query(
            candidates=current, probe_pool=probes,
            query_policy_id=query_policy_id,
            _cached_prediction_digests=cached_prediction_digests)
        if expected_query.get("status") != "query_selected" or query != (
                expected_query):
            raise ValueError("binary_feedback_sequence_query_mismatch")
        evidence_ref = dict(record["evidence_ref"])
        if (set(evidence_ref) != {"evidence_id", "evidence_digest",
                "evidence_type"}
                or evidence_ref.get("evidence_type")
                    != "binary_output_match_feedback_ledger"
                or not isinstance(evidence_ref.get("evidence_id"), str)
                or _IDENTIFIER.fullmatch(evidence_ref["evidence_id"]) is None
                or not isinstance(evidence_ref.get("evidence_digest"), str)
                or _DIGEST.fullmatch(evidence_ref["evidence_digest"]) is None):
            raise ValueError("binary_feedback_sequence_evidence_ref_invalid")
        if evidence_ref["evidence_id"] in seen_evidence_ids:
            raise ValueError("binary_feedback_sequence_evidence_reused")
        bindings = {
            "sequence_index": index,
            "query_digest": query["query_digest"],
            "candidate_digest_set_digest": query[
                "candidate_digest_set_digest"],
            "probe_pool_digest": query["probe_pool_digest"],
            "selected_probe_id": query["selected_probe_id"],
            "selected_probe_input_digest": query[
                "selected_probe_input_digest"],
            "target_output_matches_prediction": record["response"],
            "binary_feedback_label_count": 1,
            "target_output_value_accessed": False,
            "authority": False,
        }
        proof = feedback_evidence_verifier(evidence_ref=evidence_ref,
            expected_bindings=bindings)
        if (not isinstance(proof, Mapping)
                or set(proof) != {"evidence_id", "evidence_digest",
                    "verified", "bindings"}
                or proof.get("evidence_id") != evidence_ref["evidence_id"]
                or proof.get("evidence_digest")
                    != evidence_ref["evidence_digest"]
                or proof.get("verified") is not True
                or proof.get("bindings") != bindings):
            raise ValueError("binary_feedback_sequence_evidence_unverified")
        update = _apply_binary_output_match_feedback(query=query,
            candidates=current, probe_pool=probes,
            target_output_matches_prediction=record["response"],
            _cached_prediction_digests=cached_prediction_digests)
        survivors = set(update["survivor_candidate_digests"])
        current = [candidate for candidate in current
            if candidate["candidate_digest"] in survivors]
        if not current:
            raise ValueError("binary_feedback_sequence_eliminated_candidates")
        updates.append({"query_digest": query["query_digest"],
            "update_digest": update["update_digest"],
            "response_evidence_ref": evidence_ref,
            "feedback_proof_verified": True,
            "candidate_count_after": len(current),
            "distinct_program_count_after": update[
                "distinct_program_count_after"],
            "query_selection_program_probe_evaluations": query[
                "program_probe_evaluations"],
            "feedback_filter_program_evaluations": update[
                "feedback_filter_program_evaluations"]})
        evidence_refs.append(evidence_ref)
        seen_evidence_ids.add(evidence_ref["evidence_id"])
        if update["distinct_program_count_after"] == 1:
            if index != len(feedback_records) - 1:
                raise ValueError("binary_feedback_sequence_continues_after_unique")
            break
    semantic = {
        "schema_version":
            "sentientos.verified_binary_feedback_sequence:v2",
        "query_policy_id": query_policy_id,
        "initial_candidate_count": len(candidates),
        "final_candidate_count": len(current),
        "initial_candidate_digest_set_digest": _digest(sorted(
            candidate["candidate_digest"] for candidate in candidates)),
        "final_candidate_digest_set_digest": _digest(sorted(
            candidate["candidate_digest"] for candidate in current)),
        "feedback_record_count": len(updates),
        "query_selection_program_probe_evaluations": sum(row[
            "query_selection_program_probe_evaluations"] for row in updates),
        "feedback_filter_program_evaluations": sum(row[
            "feedback_filter_program_evaluations"] for row in updates),
        "candidate_prediction_cache_program_probe_executions":
            len(by_program) * len(probes),
        "procedure_executions_avoided_by_cache": max(0, sum(
            row["query_selection_program_probe_evaluations"]
            + 2 * row["feedback_filter_program_evaluations"]
            for row in updates) - len(by_program) * len(probes)),
        "prediction_cache_ephemeral": True,
        "updates": updates,
        "feedback_evidence_refs": evidence_refs,
        "distinct_program_count_final": updates[-1][
            "distinct_program_count_after"],
        "feedback_proofs_verified": True,
        "qualification_performed": False,
        "persistent_write_performed": False,
        "authority": False,
    }
    return {"receipt": {**semantic, "sequence_digest": _digest(semantic)},
        "survivor_candidates": current}
