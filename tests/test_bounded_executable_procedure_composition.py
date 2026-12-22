from __future__ import annotations

import hashlib

import pytest

from work.bounded_executable_procedure_composition import (
    _semantic_program,
    evaluate_program,
    qualify_composition_search_result,
    search_compositions,
    verify_composition_search_result,
    verify_qualified_executable_procedure,
)
from work.executable_developmental_candidate import AFFINE_FAMILY, induce

pytestmark = pytest.mark.no_legacy_skip


def _candidate(multiplier: int, offset: int, index: int) -> dict:
    support = [
        {"probe_input": value,
            "observed_answer": multiplier * value + offset,
            "evaluator_correct": True}
        for value in (0, 2)]
    task_digest = "sha256:" + hashlib.sha256(
        f"task-{index}".encode()).hexdigest()
    return induce({
        "schema_version": "sentientos.executable_candidate_induction_request:v1",
        "answer_keys_included": False,
        "candidate_authority": False,
        "model_inference_performed": False,
        "resident_integration": False,
        "target_probes_included": True,
        "task_descriptor": {
            "task_family_id": AFFINE_FAMILY,
            "task_digest": task_digest,
            "probe_inputs": [100, 101],
        },
        "target_support_examples": support,
    })["candidate"]


def _unique_composition_search() -> dict:
    return search_compositions(
        source_candidates=[_candidate(3, 4, 201), _candidate(2, 1, 202)],
        support_examples=[
            {"probe_input": 1, "observed_answer": 15},
            {"probe_input": 2, "observed_answer": 21},
        ],
    )


def test_search_finds_unique_ordered_composition_from_support_only() -> None:
    inner = _candidate(3, 4, 1)
    outer = _candidate(2, 1, 2)
    result = search_compositions(
        source_candidates=[inner, outer],
        support_examples=[
            {"probe_input": 1, "observed_answer": 15},
            {"probe_input": 2, "observed_answer": 21},
        ],
    )

    assert result["status"] == "unique_support_fit"
    program = result["support_fit_programs"][0]["program"]
    assert program["node"] == "compose"
    assert program["inner"]["source_candidate_digest"] == inner["candidate_digest"]
    assert program["outer"]["source_candidate_digest"] == outer["candidate_digest"]
    assert evaluate_program(program, 3) == 27
    assert result["candidate_example_executions"] == 12
    assert result["primitive_rule_executions"] == 20
    assert result["qualification_required"] is True
    assert result["qualification_performed"] is False
    assert result["target_probes_executed"] is False
    assert result["answer_keys_accessed"] is False
    assert result["resident_writeback_performed"] is False
    assert result["source_qualification_reverified"] is False
    assert result["cross_context_transfer_reverified"] is False
    assert result["candidate_authority"] is False
    assert result["execution_authority"] is False
    assert result["authority"] is False


def test_affine_composition_order_preserves_actual_semantics() -> None:
    def leaf(multiplier: int, offset: int, marker: str) -> dict:
        return {"node": "primitive", "source_candidate_digest":
            "sha256:" + marker * 64, "rule": {
                "dsl": "sentientos.integer_rule_dsl:v1",
                "operator": "integer_affine", "multiplier": multiplier,
                "offset": offset}}

    f = leaf(2, 1, "a")
    g = leaf(3, 2, "b")
    h = leaf(4, 1, "c")
    f_after_g = {"node": "compose", "inner": g, "outer": f}
    g_after_f = {"node": "compose", "inner": f, "outer": g}
    f_after_h = {"node": "compose", "inner": h, "outer": f}
    h_after_f = {"node": "compose", "inner": f, "outer": h}

    assert evaluate_program(f_after_g, 0) == 5
    assert evaluate_program(f_after_g, 1) == 11
    assert evaluate_program(g_after_f, 0) == 5
    assert evaluate_program(g_after_f, 1) == 11
    assert evaluate_program(f_after_h, 0) == 3
    assert evaluate_program(f_after_h, 1) == 11
    assert evaluate_program(h_after_f, 0) == 5
    assert evaluate_program(h_after_f, 1) == 13


def test_noncommuting_affine_pair_has_order_specific_result() -> None:
    first = _candidate(2, 1, 31)  # 2x + 1
    second = _candidate(3, 1, 32)  # 3x + 1
    first_after_second = {"node": "compose",
        "inner": {"node": "primitive",
            "source_candidate_digest": second["candidate_digest"],
            "rule": second["mechanism"]},
        "outer": {"node": "primitive",
            "source_candidate_digest": first["candidate_digest"],
            "rule": first["mechanism"]}}
    second_after_first = {"node": "compose",
        "inner": {"node": "primitive",
            "source_candidate_digest": first["candidate_digest"],
            "rule": first["mechanism"]},
        "outer": {"node": "primitive",
            "source_candidate_digest": second["candidate_digest"],
            "rule": second["mechanism"]}}

    assert evaluate_program(first_after_second, 0) == 3  # 6x + 3
    assert evaluate_program(first_after_second, 1) == 9
    assert evaluate_program(second_after_first, 0) == 4  # 6x + 4
    assert evaluate_program(second_after_first, 1) == 10


def test_distinct_programs_that_fit_support_remain_ambiguous() -> None:
    result = search_compositions(
        source_candidates=[_candidate(2, 3, 3), _candidate(3, 2, 4)],
        support_examples=[{"probe_input": 1, "observed_answer": 5}],
    )

    assert result["status"] == "ambiguous_support_fit"
    assert result["support_fit_count"] >= 2


def test_equivalent_sources_share_execution_but_keep_fit_lineages() -> None:
    first = _candidate(2, 1, 5)
    second = _candidate(2, 1, 6)
    result = search_compositions(
        source_candidates=[second, first],
        support_examples=[{"probe_input": 1, "observed_answer": 3}],
    )

    assert result["source_candidate_count"] == 2
    assert result["unique_primitive_count"] == 1
    assert result["source_candidate_inventory_digests"] == sorted([
        first["candidate_digest"], second["candidate_digest"]])
    assert len(result["unique_primitive_source_digests"]) == 1
    assert result["unique_primitive_source_digests"][0] in {
        first["candidate_digest"], second["candidate_digest"]}
    assert result["full_search_program_count"] == 2
    assert result["lineage_program_count"] == 6
    assert result["evaluated_program_count"] == 2
    assert result["support_fit_count"] == 1
    assert len(result["support_fit_programs"]) == 1
    assert len(result["support_fit_lineage_programs"]) == 2
    assert {row["program"]["source_candidate_digest"]
        for row in result["support_fit_lineage_programs"]} == {
            first["candidate_digest"], second["candidate_digest"]}
    assert result["candidate_example_executions"] == 2


def test_commuting_affine_compositions_share_execution_not_lineage() -> None:
    first = _candidate(2, 1, 15)
    second = _candidate(3, 2, 16)
    result = search_compositions(
        source_candidates=[first, second],
        support_examples=[
            {"probe_input": 1, "observed_answer": 11},
            {"probe_input": 2, "observed_answer": 17},
        ],
    )

    assert result["status"] == "unique_support_fit"
    assert result["full_search_program_count"] == 5
    assert result["lineage_program_count"] == 6
    assert result["evaluated_program_count"] == 5
    assert result["candidate_example_executions"] == 10
    assert result["support_fit_count"] == 1
    fit_lineages = result["support_fit_lineage_programs"]
    assert len(fit_lineages) == 2
    assert {row["program"]["inner"]["source_candidate_digest"]
        for row in fit_lineages} == {
            first["candidate_digest"], second["candidate_digest"]}


def test_affine_pair_order_is_computed_without_merging_lineage() -> None:
    first = _candidate(2, 1, 21)
    second = _candidate(3, 2, 22)
    forward = {"node": "compose",
        "inner": {"node": "primitive", "source_candidate_digest":
            first["candidate_digest"], "rule": first["mechanism"]},
        "outer": {"node": "primitive", "source_candidate_digest":
            second["candidate_digest"], "rule": second["mechanism"]}}
    reverse = {"node": "compose",
        "inner": {"node": "primitive", "source_candidate_digest":
            second["candidate_digest"], "rule": second["mechanism"]},
        "outer": {"node": "primitive", "source_candidate_digest":
            first["candidate_digest"], "rule": first["mechanism"]}}

    assert _semantic_program(forward) == {
        "node": "integer_affine_semantics", "multiplier": 6, "offset": 5}
    assert _semantic_program(reverse) == {
        "node": "integer_affine_semantics", "multiplier": 6, "offset": 5}
    assert _semantic_program(forward) == _semantic_program(reverse)


def test_affine_canonicalization_matches_composition_for_small_signed_rules() -> None:
    values = (-2, -1, 0, 1, 2)
    for inner_multiplier in values:
        for inner_offset in values:
            for outer_multiplier in values:
                for outer_offset in values:
                    inner = {"node": "primitive",
                        "source_candidate_digest": "sha256:" + "a" * 64,
                        "rule": {"dsl": "sentientos.integer_rule_dsl:v1",
                            "operator": "integer_affine",
                            "multiplier": inner_multiplier,
                            "offset": inner_offset}}
                    outer = {"node": "primitive",
                        "source_candidate_digest": "sha256:" + "b" * 64,
                        "rule": {"dsl": "sentientos.integer_rule_dsl:v1",
                            "operator": "integer_affine",
                            "multiplier": outer_multiplier,
                            "offset": outer_offset}}
                    program = {"node": "compose", "inner": inner,
                        "outer": outer}
                    expected_multiplier = (
                        outer_multiplier * inner_multiplier)
                    expected_offset = (
                        outer_multiplier * inner_offset + outer_offset)

                    assert _semantic_program(program) == {
                        "node": "integer_affine_semantics",
                        "multiplier": expected_multiplier,
                        "offset": expected_offset}
                    for value in (-3, 0, 4):
                        assert evaluate_program(program, value) == (
                            expected_multiplier * value + expected_offset)


def test_search_cap_fails_closed_without_partial_candidate_selection() -> None:
    candidates = [_candidate(multiplier, 0, 100 + multiplier)
        for multiplier in range(1, 11)]
    result = search_compositions(source_candidates=candidates,
        support_examples=[{"probe_input": 1, "observed_answer": 1}],
        maximum_programs=5)

    assert result["status"] == "search_budget_exceeded"
    assert result["full_search_program_count"] == 42
    assert result["lineage_program_count"] == 110
    assert result["evaluated_program_count"] == 0
    assert result["candidate_example_executions"] == 0
    assert result["primitive_rule_executions"] == 0
    assert result["support_fit_count"] is None


def test_nested_composition_evaluates_up_to_the_fixed_depth_limit() -> None:
    leaf = {"node": "primitive", "source_candidate_digest": "sha256:" + "a" * 64,
        "rule": {"dsl": "sentientos.integer_rule_dsl:v1",
            "operator": "integer_affine", "multiplier": 2, "offset": 1}}
    nested = {"node": "compose", "inner": {"node": "compose",
        "inner": leaf, "outer": leaf}, "outer": leaf}

    assert evaluate_program(nested, 1) == 15

    too_deep = leaf
    for _ in range(41):
        too_deep = {"node": "compose", "inner": too_deep, "outer": leaf}
    with pytest.raises(ValueError, match="procedure_composition_depth_exceeded"):
        evaluate_program(too_deep, 1)


def test_cyclic_program_is_rejected_at_the_composition_bound() -> None:
    cyclic = {"node": "compose"}
    cyclic["inner"] = cyclic
    cyclic["outer"] = cyclic

    with pytest.raises(ValueError, match="procedure_composition_depth_exceeded"):
        evaluate_program(cyclic, 1)


def test_program_node_budget_rejects_wide_nested_compositions() -> None:
    leaf = {"node": "primitive", "source_candidate_digest": "sha256:" + "a" * 64,
        "rule": {"dsl": "sentientos.integer_rule_dsl:v1",
            "operator": "integer_affine", "multiplier": 1, "offset": 0}}
    wide = leaf
    for _ in range(8):
        wide = {"node": "compose", "inner": wide, "outer": wide}

    with pytest.raises(ValueError,
            match="procedure_composition_node_budget_exceeded"):
        evaluate_program(wide, 1)


def test_independent_disjoint_exact_score_qualifies_exact_context_only() -> None:
    search = _unique_composition_search()
    evidence_ref = {"evidence_id": "qual-score-v1",
        "evidence_digest": "sha256:" + "d" * 64,
        "evidence_type": "independent_procedure_qualification"}

    def verify(*, evidence_ref, expected_bindings):
        return {"evidence_id": evidence_ref["evidence_id"],
            "evidence_digest": evidence_ref["evidence_digest"],
            "verified": True,
            "bindings": expected_bindings}

    qualified = qualify_composition_search_result(
        search_result=search,
        target_task_digest="sha256:" + "a" * 64,
        target_task_family_id=AFFINE_FAMILY,
        target_recurrence_context_id="ctx_" + "b" * 64,
        target_recurrence_context_status="stable",
        active_model_identity_digest="sha256:" + "c" * 64,
        qualification_probe_inputs=list(range(200, 212)),
        prior_exposed_probe_input_digests=search["support_input_digests"],
        correct_count=12, wrong_count=0, abstained_count=0,
        qualification_evidence_ref=evidence_ref,
        evidence_verifier=verify,
    )

    assert qualified["status"] == (
        "independently_qualified_for_exact_task_context")
    assert qualified["qualification_probe_count"] == 12
    assert qualified["correct_count"] == 12
    assert qualified["wrong_count"] == 0
    assert qualified["abstained_count"] == 0
    assert qualified["cross_context_transfer_qualified"] is False
    assert qualified["source_qualification_reverified"] is False
    assert qualified["resident_integration"] is False
    assert qualified["authority"] is False
    verification = verify_qualified_executable_procedure(
        qualified, evidence_verifier=verify)
    assert verification["record_integrity_verified"] is True
    assert verification["independent_qualification_evidence_reverified"] is True
    assert verification["cross_context_transfer_qualified"] is False

    tampered = dict(qualified)
    tampered["prior_probe_exposure_count"] += 1
    with pytest.raises(ValueError,
            match="qualified_procedure_record_digest_mismatch"):
        verify_qualified_executable_procedure(tampered,
            evidence_verifier=verify)

    malformed_program = dict(qualified)
    malformed_program["program"] = None
    with pytest.raises(ValueError,
            match="qualified_procedure_record_invalid"):
        verify_qualified_executable_procedure(malformed_program,
            evidence_verifier=verify)


def test_qualification_binds_only_sources_used_by_selected_program() -> None:
    first = _candidate(3, 4, 301)
    second = _candidate(2, 1, 302)
    distractor = _candidate(7, 9, 303)
    search = search_compositions(
        source_candidates=[first, second, distractor],
        support_examples=[
            {"probe_input": 1, "observed_answer": 15},
            {"probe_input": 2, "observed_answer": 21},
        ],
    )
    assert search["status"] == "unique_support_fit"
    evidence_ref = {"evidence_id": "lineage-score-v1",
        "evidence_digest": "sha256:" + "d" * 64,
        "evidence_type": "independent_procedure_qualification"}

    def verify(*, evidence_ref, expected_bindings):
        return {"evidence_id": evidence_ref["evidence_id"],
            "evidence_digest": evidence_ref["evidence_digest"],
            "verified": True, "bindings": expected_bindings}

    qualified = qualify_composition_search_result(
        search_result=search,
        target_task_digest="sha256:" + "a" * 64,
        target_task_family_id=AFFINE_FAMILY,
        target_recurrence_context_id="ctx_" + "b" * 64,
        target_recurrence_context_status="stable",
        active_model_identity_digest="sha256:" + "c" * 64,
        qualification_probe_inputs=list(range(200, 212)),
        prior_exposed_probe_input_digests=search["support_input_digests"],
        correct_count=12, wrong_count=0, abstained_count=0,
        qualification_evidence_ref=evidence_ref,
        evidence_verifier=verify,
    )

    assert qualified["source_candidate_digests"] == sorted([
        first["candidate_digest"], second["candidate_digest"]])
    assert distractor["candidate_digest"] not in qualified[
        "source_candidate_digests"]


def test_qualified_record_requires_reverified_independent_receipt_bindings() -> None:
    search = _unique_composition_search()
    evidence_ref = {"evidence_id": "qual-score-v1",
        "evidence_digest": "sha256:" + "d" * 64,
        "evidence_type": "independent_procedure_qualification"}

    def verify(*, evidence_ref, expected_bindings):
        return {"evidence_id": evidence_ref["evidence_id"],
            "evidence_digest": evidence_ref["evidence_digest"],
            "verified": True,
            "bindings": {**expected_bindings, "wrong_count": 1}}

    qualified = qualify_composition_search_result(
        search_result=search,
        target_task_digest="sha256:" + "a" * 64,
        target_task_family_id=AFFINE_FAMILY,
        target_recurrence_context_id="ctx_" + "b" * 64,
        target_recurrence_context_status="stable",
        active_model_identity_digest="sha256:" + "c" * 64,
        qualification_probe_inputs=list(range(200, 212)),
        prior_exposed_probe_input_digests=search["support_input_digests"],
        correct_count=12, wrong_count=0, abstained_count=0,
        qualification_evidence_ref=evidence_ref,
        evidence_verifier=lambda *, evidence_ref, expected_bindings: {
            "evidence_id": evidence_ref["evidence_id"],
            "evidence_digest": evidence_ref["evidence_digest"],
            "verified": True,
            "bindings": expected_bindings},
    )
    with pytest.raises(ValueError,
            match="qualified_procedure_evidence_unverified"):
        verify_qualified_executable_procedure(qualified,
            evidence_verifier=verify)


def test_qualification_requires_disjoint_probes_and_perfect_counts() -> None:
    search = _unique_composition_search()
    evidence_ref = {"evidence_id": "qual-score-v1",
        "evidence_digest": "sha256:" + "d" * 64,
        "evidence_type": "independent_procedure_qualification"}
    common = {
        "search_result": search,
        "target_task_digest": "sha256:" + "a" * 64,
        "target_task_family_id": AFFINE_FAMILY,
        "target_recurrence_context_id": "ctx_" + "b" * 64,
        "target_recurrence_context_status": "stable",
        "active_model_identity_digest": "sha256:" + "c" * 64,
        "prior_exposed_probe_input_digests": search["support_input_digests"],
        "qualification_evidence_ref": evidence_ref,
        "evidence_verifier": lambda **_: None,
    }
    with pytest.raises(ValueError,
            match="procedure_composition_qualification_probe_overlap"):
        qualify_composition_search_result(**common,
            qualification_probe_inputs=[1, *range(201, 212)],
            correct_count=12, wrong_count=0, abstained_count=0)
    with pytest.raises(ValueError,
            match="procedure_composition_qualification_input_invalid"):
        qualify_composition_search_result(**common,
            qualification_probe_inputs=list(range(200, 212)),
            correct_count=11, wrong_count=1, abstained_count=0)


def test_search_record_digest_detects_tampering() -> None:
    result = _unique_composition_search()
    assert verify_composition_search_result(result)[
        "search_record_integrity_verified"] is True
    tampered = dict(result)
    tampered["support_fit_count"] = 2
    with pytest.raises(ValueError,
            match="procedure_composition_search_digest_mismatch"):
        verify_composition_search_result(tampered)
