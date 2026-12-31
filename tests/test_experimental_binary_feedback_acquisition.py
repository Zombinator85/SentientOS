from __future__ import annotations

import hashlib
import json
import math

import pytest

pytestmark = pytest.mark.no_legacy_skip

import sentientos.experimental_binary_feedback_acquisition as binary_feedback

from sentientos.experimental_binary_feedback_acquisition import (
    QUERY_POLICY_FIRST_SPLIT,
    QUERY_POLICY_MAX_ENTROPY,
    apply_binary_output_match_feedback,
    apply_verified_binary_feedback_sequence,
    reverify_binary_output_match_feedback,
    select_binary_output_match_query,
)
from sentientos.experimental_procedural_skill import (
    build_experimental_program_candidate,
    build_experimental_procedure,
    compose_experimental_procedures,
    execute_experimental_candidate,
)


def _digest(value) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def _skill(skill_id: str, program: list[dict]) -> dict:
    return build_experimental_procedure(
        skill_id=skill_id,
        task_family_id="binary_feedback_fixture",
        input_type="text",
        output_type="text",
        program=program,
        source_bindings=[{"source_id": skill_id,
            "source_digest": "sha256:" + "1" * 64}],
        recurrence_context_id="ctx_" + "a" * 64,
    )


def _candidates() -> tuple[list[dict], dict]:
    suffix = _skill("suffix", [{"op": "text_suffix", "value": "!"}])
    prefixes = [
        _skill("prefix-a", [{"op": "text_prefix", "value": "A:"}]),
        _skill("prefix-b", [{"op": "text_prefix", "value": "B:"}]),
        _skill("prefix-c", [{"op": "text_prefix", "value": "C:"}]),
    ]
    candidates = [compose_experimental_procedures(first=prefix,
        second=suffix, candidate_id=f"candidate-{index}")
        for index, prefix in enumerate(prefixes)]
    duplicate = compose_experimental_procedures(first=prefixes[0],
        second=suffix, candidate_id="candidate-a-alias")
    candidates.append(duplicate)
    target = candidates[1]
    return candidates, target


def test_binary_queries_narrow_candidates_without_exposing_target_output() -> None:
    candidates, target = _candidates()
    probes = [
        {"probe_id": "probe-short", "input": "x"},
        {"probe_id": "probe-long", "input": "x y z"},
    ]

    query = select_binary_output_match_query(
        candidates=candidates, probe_pool=probes)

    assert query["status"] == "query_selected"
    assert query["candidate_count"] == 4
    assert query["distinct_program_count"] == 3
    assert query["program_probe_evaluations"] == 6
    assert query["maximum_feedback_information_bits"] == 1
    assert (query["match_program_count"], query["nonmatch_program_count"]) == (
        1, 2)
    assert query["target_output_value_accessed"] is False
    serialized = json.dumps(query, sort_keys=True)
    for output in ("A:x!", "B:x!", "C:x!", "A:x y z!", "B:x y z!",
            "C:x y z!"):
        assert output not in serialized

    current = candidates
    feedback_count = 0
    while True:
        query = select_binary_output_match_query(
            candidates=current, probe_pool=probes)
        if query["status"] != "query_selected":
            break
        selected_probe = next(row for row in probes
            if row["probe_id"] == query["selected_probe_id"])
        target_output_digest = _digest(execute_experimental_candidate(
            target, selected_probe["input"]))
        response = target_output_digest == query["predicted_output_digest"]
        update = apply_binary_output_match_feedback(
            query=query, candidates=current, probe_pool=probes,
            target_output_matches_prediction=response)
        replay = reverify_binary_output_match_feedback(
            update=update, query=query, candidates=current, probe_pool=probes,
            target_output_matches_prediction=response)
        assert replay["binary_response_replayed"] is True
        assert update["feedback_filter_program_evaluations"] == (
            len({_digest(candidate["program"]) for candidate in current}))
        assert update["query_selection_recomputed_by_update"] is False
        assert update["feedback_proof_verified"] is False
        survivor_digests = update["survivor_candidate_digests"]
        assert target["candidate_digest"] in survivor_digests
        current = [candidate for candidate in current
            if candidate["candidate_digest"] in survivor_digests]
        feedback_count += 1

    final_query = select_binary_output_match_query(
        candidates=current, probe_pool=probes)
    assert final_query["status"] == "candidate_unique"
    assert final_query["distinct_program_count"] == 1
    assert feedback_count <= 2


def test_binary_query_accepts_direct_bounded_program_candidates() -> None:
    context = "ctx_" + "a" * 64
    candidates = [
        build_experimental_program_candidate(
            candidate_id="contains-x",
            task_family_id="direct-program-fixture",
            input_type="text",
            output_type="boolean",
            program=[{"op": "text_contains_literal", "value": "x"}],
            recurrence_context_id=context,
        ),
        build_experimental_program_candidate(
            candidate_id="contains-y",
            task_family_id="direct-program-fixture",
            input_type="text",
            output_type="boolean",
            program=[{"op": "text_contains_literal", "value": "y"}],
            recurrence_context_id=context,
        ),
    ]
    query = select_binary_output_match_query(
        candidates=candidates,
        probe_pool=[
            {"probe_id": "probe-x", "input": "x"},
            {"probe_id": "probe-y", "input": "y"},
        ],
    )

    assert query["distinct_program_count"] == 2
    assert query["program_probe_evaluations"] == 4
    assert query["target_output_value_accessed"] is False


def test_binary_query_reports_no_split_for_probe_pool_equivalence() -> None:
    identity = _skill("identity", [{"op": "text_suffix", "value": ""}])
    prefix = _skill("prefix", [{"op": "text_prefix", "value": "same"}])
    suffix = _skill("suffix", [{"op": "text_suffix", "value": "same"}])
    candidates = [
        compose_experimental_procedures(first=prefix, second=identity,
            candidate_id="prefix-candidate"),
        compose_experimental_procedures(first=identity, second=suffix,
            candidate_id="suffix-candidate"),
    ]

    query = select_binary_output_match_query(candidates=candidates,
        probe_pool=[{"probe_id": "empty", "input": ""}])

    assert query["status"] == "no_discriminating_query"
    assert query["distinct_program_count"] == 2
    assert query["program_probe_evaluations"] == 2
    assert query["selected_probe_id"] is None
    assert query["target_output_value_accessed"] is False


def test_exact_output_feedback_refines_each_binary_match_partition() -> None:
    candidates, _ = _candidates()
    probes = ["x", "x y z"]
    distinct = {}
    for candidate in candidates:
        distinct.setdefault(_digest(candidate["program"]), candidate)

    def entropy(counts: list[int], total: int) -> float:
        probabilities = [count / total for count in counts]
        return -math.fsum(p * math.log2(p) for p in probabilities if p)

    for probe in probes:
        output_groups: dict[str, int] = {}
        for candidate in distinct.values():
            output = execute_experimental_candidate(candidate, probe)
            key = _digest(output)
            output_groups[key] = output_groups.get(key, 0) + 1
        total = len(distinct)
        exact_entropy = entropy(list(output_groups.values()), total)
        best_binary_entropy = max(entropy([count, total - count], total)
            for count in output_groups.values() if 0 < count < total)
        assert exact_entropy >= best_binary_entropy
        assert len(output_groups) >= 2


def test_binary_feedback_rejects_non_boolean_and_tampered_query() -> None:
    candidates, _ = _candidates()
    probes = [{"probe_id": "probe", "input": "x"}]
    query = select_binary_output_match_query(
        candidates=candidates, probe_pool=probes)
    with pytest.raises(ValueError, match="binary_feedback_response_must_be_boolean"):
        apply_binary_output_match_feedback(query=query, candidates=candidates,
            probe_pool=probes, target_output_matches_prediction=1)
    tampered = {**query, "predicted_output_digest": "sha256:" + "f" * 64}
    with pytest.raises(ValueError, match="binary_feedback_query_invalid"):
        apply_binary_output_match_feedback(query=tampered,
            candidates=candidates, probe_pool=probes,
            target_output_matches_prediction=True)


def test_binary_feedback_replay_rejects_redigested_suboptimal_query() -> None:
    specifications = [(1, 9), (2, 8), (3, 17), (4, 16)]

    def integer_skill(skill_id: str, multiplier: int,
            offset: int) -> dict:
        return build_experimental_procedure(
            skill_id=skill_id,
            task_family_id="binary_feedback_replay_fixture",
            input_type="integer", output_type="integer",
            program=[{"op": "integer_affine", "multiplier": multiplier,
                "offset": offset}],
            source_bindings=[{"source_id": skill_id,
                "source_digest": "sha256:" + "2" * 64}],
            recurrence_context_id="ctx_" + "b" * 64)

    identity = integer_skill("identity", 1, 0)
    candidates = [compose_experimental_procedures(
        first=integer_skill(f"line-{index}", multiplier, offset),
        second=identity, candidate_id=f"line-candidate-{index}")
        for index, (multiplier, offset) in enumerate(specifications)]
    probes = [{"probe_id": "zero", "input": 0},
        {"probe_id": "one", "input": 1}]

    optimal = select_binary_output_match_query(candidates=candidates,
        probe_pool=probes)
    assert (optimal["selected_probe_id"], optimal["match_program_count"],
        optimal["nonmatch_program_count"]) == ("one", 2, 2)

    semantic = {key: value for key, value in optimal.items()
        if key != "query_digest"}
    semantic.update({"selected_probe_id": "zero",
        "selected_probe_input_digest": _digest(0),
        "representative_candidate_digest": candidates[0]["candidate_digest"],
        "predicted_output_digest": _digest(9),
        "match_program_count": 1, "nonmatch_program_count": 3,
        "binary_entropy_bits_micros": 811_278})
    suboptimal = {**semantic, "query_digest": _digest(semantic)}

    with pytest.raises(ValueError,
            match="binary_feedback_query_replay_mismatch"):
        reverify_binary_output_match_feedback(update={}, query=suboptimal,
            candidates=candidates, probe_pool=probes,
            target_output_matches_prediction=True)


def test_binary_query_policies_share_contract_and_replay_independently() -> None:
    specifications = [(1, 9), (2, 8), (3, 17), (4, 16)]

    def integer_skill(skill_id: str, multiplier: int,
            offset: int) -> dict:
        return build_experimental_procedure(
            skill_id=skill_id,
            task_family_id="binary_feedback_policy_fixture",
            input_type="integer", output_type="integer",
            program=[{"op": "integer_affine", "multiplier": multiplier,
                "offset": offset}],
            source_bindings=[{"source_id": skill_id,
                "source_digest": "sha256:" + "3" * 64}],
            recurrence_context_id="ctx_" + "c" * 64)

    identity = integer_skill("identity", 1, 0)
    candidates = [compose_experimental_procedures(
        first=integer_skill(f"policy-line-{index}", multiplier, offset),
        second=identity, candidate_id=f"policy-candidate-{index}")
        for index, (multiplier, offset) in enumerate(specifications)]
    probes = [{"probe_id": "a-zero", "input": 0},
        {"probe_id": "b-one", "input": 1}]

    entropy_query = select_binary_output_match_query(candidates=candidates,
        probe_pool=probes, query_policy_id=QUERY_POLICY_MAX_ENTROPY)
    first_query = select_binary_output_match_query(candidates=candidates,
        probe_pool=probes, query_policy_id=QUERY_POLICY_FIRST_SPLIT)

    assert entropy_query["selected_probe_id"] == "b-one"
    assert first_query["selected_probe_id"] == "a-zero"
    assert entropy_query["feedback_channel"] == first_query["feedback_channel"]
    assert entropy_query["candidate_program_set_digest"] == first_query[
        "candidate_program_set_digest"]
    assert entropy_query["probe_pool_digest"] == first_query["probe_pool_digest"]
    assert entropy_query["program_probe_evaluations"] == first_query[
        "program_probe_evaluations"]

    target = candidates[0]
    for query, policy_id in ((entropy_query, QUERY_POLICY_MAX_ENTROPY),
            (first_query, QUERY_POLICY_FIRST_SPLIT)):
        probe = next(row for row in probes
            if row["probe_id"] == query["selected_probe_id"])
        response = (_digest(execute_experimental_candidate(target,
            probe["input"])) == query["predicted_output_digest"])
        update = apply_binary_output_match_feedback(query=query,
            candidates=candidates, probe_pool=probes,
            target_output_matches_prediction=response)
        replay = reverify_binary_output_match_feedback(update=update,
            query=query, candidates=candidates, probe_pool=probes,
            target_output_matches_prediction=response)
        assert replay["query_selection_replayed"] is True
        assert query["ranking"] == (binary_feedback._QUERY_RANKING_MAX_ENTROPY
            if policy_id == QUERY_POLICY_MAX_ENTROPY
            else binary_feedback._QUERY_RANKING_FIRST_SPLIT)


@pytest.mark.parametrize("query_policy_id", [QUERY_POLICY_MAX_ENTROPY,
    QUERY_POLICY_FIRST_SPLIT])
def test_verified_binary_sequence_binds_each_response_and_stops_at_unique(
        monkeypatch, query_policy_id: str) -> None:
    candidates, target = _candidates()
    probes = [{"probe_id": "probe-short", "input": "x"},
        {"probe_id": "probe-long", "input": "x y z"}]
    records = []
    current = list(candidates)
    index = 0
    while True:
        query = select_binary_output_match_query(candidates=current,
            probe_pool=probes, query_policy_id=query_policy_id)
        if query["status"] != "query_selected":
            break
        selected_probe = next(row for row in probes
            if row["probe_id"] == query["selected_probe_id"])
        response = (_digest(execute_experimental_candidate(
            target, selected_probe["input"]))
            == query["predicted_output_digest"])
        records.append({"query": query, "response": response,
            "evidence_ref": {"evidence_id": f"feedback-{index}",
                "evidence_digest": "sha256:" + str(index + 1) * 64,
                "evidence_type": "binary_output_match_feedback_ledger"}})
        index += 1
        update = apply_binary_output_match_feedback(query=query,
            candidates=current, probe_pool=probes,
            target_output_matches_prediction=response)
        survivor_digests = set(update["survivor_candidate_digests"])
        current = [candidate for candidate in current
            if candidate["candidate_digest"] in survivor_digests]
        if update["distinct_program_count_after"] == 1:
            break

    def verify(*, evidence_ref, expected_bindings):
        return {"evidence_id": evidence_ref["evidence_id"],
            "evidence_digest": evidence_ref["evidence_digest"],
            "verified": True, "bindings": dict(expected_bindings)}

    procedure_executions = 0
    original_execute = binary_feedback.execute_experimental_candidate

    def count_execution(candidate, input_value):
        nonlocal procedure_executions
        procedure_executions += 1
        return original_execute(candidate, input_value)

    monkeypatch.setattr(binary_feedback, "execute_experimental_candidate",
        count_execution)

    uncached_current = list(candidates)
    for record in records:
        recomputed_query = select_binary_output_match_query(
            candidates=uncached_current, probe_pool=probes,
            query_policy_id=query_policy_id)
        assert recomputed_query == record["query"]
        uncached_update = apply_binary_output_match_feedback(
            query=recomputed_query, candidates=uncached_current,
            probe_pool=probes,
            target_output_matches_prediction=record["response"])
        uncached_survivors = set(uncached_update[
            "survivor_candidate_digests"])
        uncached_current = [candidate for candidate in uncached_current
            if candidate["candidate_digest"] in uncached_survivors]
    uncached_procedure_executions = procedure_executions
    procedure_executions = 0

    result = apply_verified_binary_feedback_sequence(candidates=candidates,
        probe_pool=probes, feedback_records=records,
        feedback_evidence_verifier=verify,
        query_policy_id=query_policy_id)

    assert result["receipt"]["query_policy_id"] == query_policy_id
    assert result["receipt"]["feedback_proofs_verified"] is True
    assert result["receipt"]["feedback_record_count"] <= 2
    assert result["receipt"]["distinct_program_count_final"] == 1
    assert result["receipt"]["query_selection_program_probe_evaluations"] > 0
    assert result["receipt"]["feedback_filter_program_evaluations"] > 0
    assert procedure_executions == (result["receipt"][
        "candidate_prediction_cache_program_probe_executions"])
    cached_procedure_executions = procedure_executions
    assert cached_procedure_executions == result["receipt"][
        "candidate_prediction_cache_program_probe_executions"]
    assert result["receipt"]["procedure_executions_avoided_by_cache"] == (
        uncached_procedure_executions - cached_procedure_executions)
    assert target["candidate_digest"] in {
        row["candidate_digest"] for row in result["survivor_candidates"]}
    assert result["receipt"]["qualification_performed"] is False
    assert result["receipt"]["persistent_write_performed"] is False


def test_verified_binary_sequence_rejects_unbound_evidence() -> None:
    candidates, _ = _candidates()
    probes = [{"probe_id": "probe", "input": "x"}]
    query = select_binary_output_match_query(candidates=candidates,
        probe_pool=probes)
    record = {"query": query, "response": True, "evidence_ref": {
        "evidence_id": "feedback-1",
        "evidence_digest": "sha256:" + "1" * 64,
        "evidence_type": "binary_output_match_feedback_ledger"}}

    with pytest.raises(ValueError,
            match="binary_feedback_sequence_evidence_unverified"):
        apply_verified_binary_feedback_sequence(candidates=candidates,
            probe_pool=probes, feedback_records=[record],
            feedback_evidence_verifier=lambda **_: {
                "evidence_id": "wrong", "evidence_digest": "sha256:" + "1" * 64,
                "verified": True, "bindings": {}})
