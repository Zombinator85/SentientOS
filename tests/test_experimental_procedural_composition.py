import json

import pytest

pytestmark = pytest.mark.no_legacy_skip

from sentientos.experimental_procedural_skill import (
    ExperimentalProcedureError,
    build_context_transfer_protocol,
    build_experimental_procedure,
    build_experimental_program_candidate,
    build_sequence_map_text_operation,
    build_learner_procedure_projection,
    build_private_learner_projection_binding,
    verify_private_learner_projection_binding,
    build_target_validated_procedure,
    build_target_validated_procedure_from_skill,
    compose_experimental_procedures,
    execute_experimental_candidate,
    execute_experimental_procedure,
    predict_experimental_candidate_with_conditions,
    validate_experimental_candidate,
    validate_experimental_candidate,
    validate_experimental_procedure,
)
from sentientos.experimental_procedural_skill_archive import (
    ExperimentalProcedureArchiveError,
    build_experimental_procedure_archive,
    persist_experimental_procedure_archive,
    load_experimental_procedure_archive,
    filter_experimental_procedure_composition_candidates,
    search_experimental_procedure_compositions,
    build_learner_procedure_archive,
    persist_learner_procedure_archive,
    load_learner_procedure_archive,
    extend_learner_procedure_archive,
    verify_learner_procedure_archive_extension,
    correct_learner_procedure_archive_projection,
    verify_learner_procedure_archive_correction,
    predict_learner_procedure_skills,
    verify_learner_procedure_predictions,
    select_learner_procedure_skills,
    verify_learner_procedure_archive,
    select_experimental_procedure_skills,
    verify_experimental_procedure_archive,
    verify_procedure_archive_selection,
    verify_experimental_procedure_composition_filter,
    verify_experimental_procedure_composition_search,
)


def test_direct_program_candidate_is_digest_bound_and_executable() -> None:
    context = "ctx_" + "a" * 64
    candidate = build_experimental_program_candidate(
        candidate_id="direct-contains-x",
        task_family_id="direct-program-fixture",
        input_type="text",
        output_type="boolean",
        program=[{"op": "text_contains_literal", "value": "x"}],
        recurrence_context_id=context,
    )

    assert candidate["source_skill_ids"] == []
    assert candidate["source_skill_digests"] == []
    assert candidate["source_context_ids"] == []
    assert candidate["target_recurrence_context_id"] == context
    assert execute_experimental_candidate(candidate, "ax") is True
    assert execute_experimental_candidate(candidate, "ab") is False

    tampered = {**candidate, "program": [{"op": "text_contains_literal", "value": "z"}]}
    with pytest.raises(ExperimentalProcedureError,
            match="procedure_candidate_digest_or_posture_invalid"):
        execute_experimental_candidate(tampered, "az")


def test_text_length_modulo_candidate_is_typed_and_executable() -> None:
    candidate = build_experimental_program_candidate(
        candidate_id="length-modulo-three-residue-one",
        task_family_id="length-modulo-fixture",
        input_type="text", output_type="boolean",
        program=[{"op": "text_length_modulo", "modulus": 3,
            "residue": 1}],
        recurrence_context_id="ctx_" + "b" * 64)

    assert execute_experimental_candidate(candidate, "four") is True
    assert execute_experimental_candidate(candidate, "abc") is False


def test_direct_program_candidate_rejects_untyped_or_unbounded_program() -> None:
    with pytest.raises(ExperimentalProcedureError):
        build_experimental_program_candidate(
            candidate_id="bad-program",
            task_family_id="direct-program-fixture",
            input_type="text",
            output_type="boolean",
            program=[{"op": "arbitrary_python", "source": "pass"}],
            recurrence_context_id="ctx_" + "a" * 64,
        )


def test_experiment_archives_persist_immutably_and_reload(tmp_path):
    qualified = _validated_skill(skill_id="persist", context=_context("a"),
        program=[{"op": "text_prefix", "value": "p:"}],
        examples=[("x", "p:x"), ("y", "p:y"), ("z", "p:z")])
    qualified_archive = build_experimental_procedure_archive(
        archive_id="persist-qualified", procedures=[qualified],
        source_protocol_digest="sha256:" + "1" * 64)
    qualified_path = tmp_path / "qualified.json"
    created = persist_experimental_procedure_archive(qualified_path,
        qualified_archive)
    loaded, receipt = load_experimental_procedure_archive(qualified_path)
    assert created["file_created"] is True
    assert created["resident_writeback_performed"] is False
    assert loaded == qualified_archive
    assert receipt["resident_writeback_performed"] is False
    assert persist_experimental_procedure_archive(qualified_path,
        qualified_archive)["already_present"] is True

    candidate = build_learner_procedure_projection(
        qualified_skill=qualified, learner_skill_id="persist-candidate")
    learner_archive = build_learner_procedure_archive(
        archive_id="persist-learner", projections=[candidate],
        source_protocol_digest="sha256:" + "2" * 64)
    learner_path = tmp_path / "learner.json"
    persist_learner_procedure_archive(learner_path, learner_archive)
    learner_loaded, learner_receipt = load_learner_procedure_archive(learner_path)
    assert learner_loaded == learner_archive
    assert learner_receipt["authority"] is False
    conflicting_archive = build_learner_procedure_archive(
        archive_id="persist-learner", projections=[candidate],
        source_protocol_digest="sha256:" + "2" * 64, version=2)
    with pytest.raises(ExperimentalProcedureArchiveError,
            match="archive_immutable_path_conflict"):
        persist_learner_procedure_archive(learner_path, conflicting_archive)


def _context(char):
    return "ctx_" + char * 64


def _validated_skill(*, skill_id, context, program, examples):
    skill = build_experimental_procedure(
        skill_id=skill_id,
        task_family_id=skill_id,
        input_type="text",
        output_type="text",
        program=program,
        source_bindings=[{
            "source_id": f"source-{skill_id}",
            "source_digest": "sha256:" + "1" * 64,
        }],
        recurrence_context_id=context,
    )
    acquisition = [
        {"input": value, "expected_output": result,
            "recurrence_context_id": context}
        for value, result in examples[:1]
    ]
    validation = [
        {"input": value, "expected_output": result,
            "recurrence_context_id": context}
        for value, result in examples[1:]
    ]
    receipt = validate_experimental_procedure(
        skill=skill,
        acquisition_examples=acquisition,
        validation_examples=validation,
    )
    return build_target_validated_procedure_from_skill(
        skill=skill,
        validation_receipt=receipt,
        skill_id=skill_id + "-qualified",
    )


def test_text_replace_after_token_preserves_unmatched_text_and_whitespace():
    skill = build_experimental_procedure(
        skill_id="replace-after-token",
        task_family_id="conditional-text",
        input_type="text",
        output_type="text",
        program=[{
            "op": "text_replace_after_token",
            "preceding_token": "before",
            "target_token": "old",
            "replacement": "new",
        }],
        source_bindings=[{
            "source_id": "feedback-1",
            "source_digest": "sha256:" + "2" * 64,
        }],
        recurrence_context_id=_context("a"),
    )

    assert execute_experimental_procedure(
        skill, "before  old\tkeep before other"
    ) == "before  new\tkeep before other"


def test_text_replace_after_token_rejects_non_token_match_keys():
    with pytest.raises(ExperimentalProcedureError,
            match="procedure_conditional_text_operation_invalid"):
        build_experimental_procedure(
            skill_id="bad-replace",
            task_family_id="conditional-text",
            input_type="text",
            output_type="text",
            program=[{
                "op": "text_replace_after_token",
                "preceding_token": "before token",
                "target_token": "old",
                "replacement": "new",
            }],
            source_bindings=[{
                "source_id": "feedback-2",
                "source_digest": "sha256:" + "3" * 64,
            }],
            recurrence_context_id=_context("a"),
        )


def test_composition_search_and_filter_bind_context_transfer_and_feedback():
    context_a, context_b, target_context = (
        _context("a"), _context("b"), _context("c")
    )
    prefix = _validated_skill(
        skill_id="prefix",
        context=context_a,
        program=[{"op": "text_prefix", "value": "p:"}],
        examples=[("x", "p:x"), ("y", "p:y"), ("z", "p:z")],
    )
    reverse = _validated_skill(
        skill_id="reverse",
        context=context_b,
        program=[{"op": "text_reverse"}],
        examples=[("abc", "cba"), ("xy", "yx"), ("123", "321")],
    )
    archive = build_experimental_procedure_archive(
        archive_id="composition-test",
        procedures=[prefix, reverse],
        source_protocol_digest="sha256:" + "4" * 64,
    )

    without_transfer, blocked_receipt = search_experimental_procedure_compositions(
        archive=archive, input_type="text", output_type="text"
    )
    assert len(without_transfer) == 2
    assert blocked_receipt["context_protocol_skipped_pair_count"] == 2

    protocol = build_context_transfer_protocol(
        experiment_id="composition-test",
        target_recurrence_context_id=target_context,
        allowed_source_context_pair=[context_a, context_b],
    )
    search_events = []
    candidates, search_receipt = search_experimental_procedure_compositions(
        archive=archive,
        input_type="text",
        output_type="text",
        context_transfer_protocols=[protocol],
        event_observer=lambda kind, detail: search_events.append(
            (kind, dict(detail))),
    )
    assert len(candidates) == 4
    assert len(search_events) == search_receipt["ordered_pair_evaluations"]
    assert all(kind == "pair_evaluation" for kind, _ in search_events)
    assert [detail["pair_index"] for _, detail in search_events] == list(range(4))
    verify_experimental_procedure_composition_search(
        search_receipt,
        archive=archive,
        candidates=candidates,
        input_type="text",
        output_type="text",
        context_transfer_protocols=[protocol],
    )

    expected_output = "p:ba"  # reverse first, then prefix
    feedback = [{
        "input": "ab",
        "expected_output": expected_output,
        "recurrence_context_id": target_context,
    }]
    filter_events = []
    survivors, filter_receipt = filter_experimental_procedure_composition_candidates(
        search_receipt=search_receipt,
        candidates=candidates,
        target_recurrence_context_id=target_context,
        labeled_examples=feedback,
        event_observer=lambda kind, detail: filter_events.append(
            (kind, dict(detail))),
    )
    assert len(survivors) == 1
    assert survivors[0]["source_skill_ids"] == [
        "reverse-qualified", "prefix-qualified"
    ]
    assert filter_receipt["context_excluded_candidate_count"] == 2
    assert filter_receipt["candidate_count_evaluated"] == 2
    assert sum(kind == "source_feedback_label" for kind, _ in filter_events) == 1
    assert sum(kind == "candidate_example_evaluation"
        for kind, _ in filter_events) == filter_receipt[
            "candidate_example_evaluations"]
    verify_experimental_procedure_composition_filter(
        filter_receipt,
        search_receipt=search_receipt,
        candidates=candidates,
        survivors=survivors,
        target_recurrence_context_id=target_context,
        labeled_examples=feedback,
    )


def test_composed_skill_can_be_qualified_and_archived_with_lineage():
    context_a, context_b, target_context = (
        _context("d"), _context("e"), _context("f")
    )
    prefix = _validated_skill(
        skill_id="cumulative-prefix",
        context=context_a,
        program=[{"op": "text_prefix", "value": "p:"}],
        examples=[("x", "p:x"), ("y", "p:y"), ("z", "p:z")],
    )
    reverse = _validated_skill(
        skill_id="cumulative-reverse",
        context=context_b,
        program=[{"op": "text_reverse"}],
        examples=[("abc", "cba"), ("xy", "yx"), ("123", "321")],
    )
    source_archive = build_experimental_procedure_archive(
        archive_id="cumulative-source",
        procedures=[prefix, reverse],
        source_protocol_digest="sha256:" + "5" * 64,
    )
    transfer = build_context_transfer_protocol(
        experiment_id="cumulative-qualification",
        target_recurrence_context_id=target_context,
        allowed_source_context_pair=[context_a, context_b],
    )
    candidates, search_receipt = search_experimental_procedure_compositions(
        archive=source_archive,
        input_type="text",
        output_type="text",
        context_transfer_protocols=[transfer],
    )
    acquisition = [{
        "input": "ab",
        "expected_output": "p:ba",
        "recurrence_context_id": target_context,
    }]
    survivors, _ = filter_experimental_procedure_composition_candidates(
        search_receipt=search_receipt,
        candidates=candidates,
        target_recurrence_context_id=target_context,
        labeled_examples=acquisition,
    )
    assert len(survivors) == 1
    candidate = survivors[0]
    validation = validate_experimental_candidate(
        candidate=candidate,
        acquisition_examples=acquisition,
        validation_examples=[
            {"input": "xy", "expected_output": "p:yx",
                "recurrence_context_id": target_context},
            {"input": "12", "expected_output": "p:21",
                "recurrence_context_id": target_context},
        ],
    )
    qualified = build_target_validated_procedure(
        candidate=candidate,
        validation_receipt=validation,
        skill_id="qualified-cumulative-skill",
    )
    assert qualified["qualification_status"] == "target_validated"
    assert qualified["dependency_skill_digests"] == sorted(candidate["source_skill_digests"])

    next_archive = build_experimental_procedure_archive(
        archive_id="cumulative-next-generation",
        procedures=[qualified],
        source_protocol_digest=transfer["protocol_digest"],
        source_artifact_digests=[source_archive["archive_digest"]],
    )
    verified = verify_experimental_procedure_archive(next_archive)
    selected, selection = select_experimental_procedure_skills(
        archive=verified,
        task_family_id="typed_cross_family_composition",
        input_type="text",
        output_type="text",
        allowed_source_context_ids=[target_context],
    )
    assert len(selected) == 1
    assert selection["applicability_established"] is False
    verify_procedure_archive_selection(
        selection, archive=verified, selected=selected
    )


    # Reuse the newly qualified procedure with another retained skill. This
    # checks recursive composition after a prior acquire/validate/archive step.
    suffix = _validated_skill(
        skill_id="cumulative-suffix",
        context=context_a,
        program=[{"op": "text_suffix", "value": ":s"}],
        examples=[("x", "x:s"), ("y", "y:s"), ("z", "z:s")],
    )
    generation_two_source = build_experimental_procedure_archive(
        archive_id="cumulative-generation-two-source",
        procedures=[qualified, suffix],
        source_protocol_digest=transfer["protocol_digest"],
        source_artifact_digests=[next_archive["archive_digest"]],
    )
    next_target_context = _context("9")
    next_transfer = build_context_transfer_protocol(
        experiment_id="cumulative-qualification-next",
        target_recurrence_context_id=next_target_context,
        allowed_source_context_pair=[target_context, context_a],
    )
    next_candidates, next_search = search_experimental_procedure_compositions(
        archive=generation_two_source,
        input_type="text",
        output_type="text",
        context_transfer_protocols=[next_transfer],
    )
    next_acquisition = [{
        "input": "ab",
        "expected_output": "p:ba:s",
        "recurrence_context_id": next_target_context,
    }]
    next_survivors, _ = filter_experimental_procedure_composition_candidates(
        search_receipt=next_search,
        candidates=next_candidates,
        target_recurrence_context_id=next_target_context,
        labeled_examples=next_acquisition,
    )
    assert len(next_survivors) == 1
    next_candidate = next_survivors[0]
    next_validation = validate_experimental_candidate(
        candidate=next_candidate,
        acquisition_examples=next_acquisition,
        validation_examples=[
            {"input": "xy", "expected_output": "p:yx:s",
                "recurrence_context_id": next_target_context},
            {"input": "12", "expected_output": "p:21:s",
                "recurrence_context_id": next_target_context},
        ],
    )
    qualified_next = build_target_validated_procedure(
        candidate=next_candidate,
        validation_receipt=next_validation,
        skill_id="qualified-cumulative-skill-next",
    )
    assert qualified_next["qualification_status"] == "target_validated"
    assert qualified_next["dependency_skill_digests"] == sorted(
        next_candidate["source_skill_digests"]
    )
    assert qualified["skill_digest"] in qualified_next["dependency_skill_digests"]
    generation_three = build_experimental_procedure_archive(
        archive_id="cumulative-generation-three",
        procedures=[qualified_next],
        source_protocol_digest=next_transfer["protocol_digest"],
        source_artifact_digests=[generation_two_source["archive_digest"]],
    )
    assert verify_experimental_procedure_archive(generation_three)[
        "procedures"
    ][0]["qualification_status"] == "target_validated"


def test_equivalent_composition_programs_reuse_feedback_execution():
    context = _context("d")
    prefix_one = _validated_skill(
        skill_id="equivalence-prefix-one", context=context,
        program=[{"op": "text_prefix", "value": "p:"}],
        examples=[("a", "p:a"), ("b", "p:b"), ("c", "p:c")])
    prefix_two = _validated_skill(
        skill_id="equivalence-prefix-two", context=context,
        program=[{"op": "text_prefix", "value": "p:"}],
        examples=[("d", "p:d"), ("e", "p:e"), ("f", "p:f")])
    reverse = _validated_skill(
        skill_id="equivalence-reverse", context=context,
        program=[{"op": "text_reverse"}],
        examples=[("abc", "cba"), ("xy", "yx"), ("123", "321")])
    archive = build_experimental_procedure_archive(
        archive_id="equivalence-reuse-filter",
        procedures=[prefix_one, prefix_two, reverse],
        source_protocol_digest="sha256:" + "8" * 64)
    candidates, search_receipt = search_experimental_procedure_compositions(
        archive=archive, input_type="text", output_type="text")
    feedback = [{"input": "ab", "expected_output": "p:ba",
        "recurrence_context_id": context}]

    legacy_survivors, legacy_receipt = (
        filter_experimental_procedure_composition_candidates(
            search_receipt=search_receipt, candidates=candidates,
            target_recurrence_context_id=context, labeled_examples=feedback))
    reused_survivors, reused_receipt = (
        filter_experimental_procedure_composition_candidates(
            search_receipt=search_receipt, candidates=candidates,
            target_recurrence_context_id=context, labeled_examples=feedback,
            reuse_proven_equivalent_programs=True))

    assert [item["candidate_digest"] for item in reused_survivors] == [
        item["candidate_digest"] for item in legacy_survivors]
    assert reused_receipt["candidate_outcomes"] == legacy_receipt[
        "candidate_outcomes"]
    assert reused_receipt["output_mismatch_count"] == legacy_receipt[
        "output_mismatch_count"]
    assert reused_receipt["candidate_example_evaluations"] == 4
    assert legacy_receipt["candidate_example_evaluations"] == 9
    assert reused_receipt["candidate_execution_reuse_count"] == 5
    assert reused_receipt["equivalence_classes_executed"] == 4
    verify_experimental_procedure_composition_filter(
        reused_receipt, search_receipt=search_receipt, candidates=candidates,
        survivors=reused_survivors, target_recurrence_context_id=context,
        labeled_examples=feedback)


def test_equivalence_reuse_applies_proven_redundant_tail_rewrite():
    context = _context("e")
    full_program = [
        {"op": "text_split_whitespace"},
        {"op": "sequence_reverse"},
        {"op": "sequence_join_whitespace"},
        {"op": "text_prefix", "value": "x"},
        {"op": "text_split_whitespace"},
        {"op": "sequence_join_whitespace"},
    ]
    reduced_program = full_program[:-2]
    empty_suffix = _validated_skill(
        skill_id="equivalence-empty-suffix", context=context,
        program=[{"op": "text_suffix", "value": ""}],
        examples=[("a", "a"), ("b c", "b c"), ("d e", "d e")])
    full = _validated_skill(
        skill_id="equivalence-full-normalization", context=context,
        program=full_program,
        examples=[("a b", "xb a"), ("c d e", "xe d c"),
            ("f g", "xg f")])
    reduced = _validated_skill(
        skill_id="equivalence-reduced-normalization", context=context,
        program=reduced_program,
        examples=[("a b", "xb a"), ("c d e", "xe d c"),
            ("f g", "xg f")])
    archive = build_experimental_procedure_archive(
        archive_id="equivalence-rewrite-filter",
        procedures=[empty_suffix, full, reduced],
        source_protocol_digest="sha256:" + "9" * 64)
    candidates, search_receipt = search_experimental_procedure_compositions(
        archive=archive, input_type="text", output_type="text")
    feedback = [{"input": "a b", "expected_output": "xb a",
        "recurrence_context_id": context}]

    legacy_survivors, legacy_receipt = (
        filter_experimental_procedure_composition_candidates(
            search_receipt=search_receipt, candidates=candidates,
            target_recurrence_context_id=context, labeled_examples=feedback))
    reused_survivors, reused_receipt = (
        filter_experimental_procedure_composition_candidates(
            search_receipt=search_receipt, candidates=candidates,
            target_recurrence_context_id=context, labeled_examples=feedback,
            reuse_proven_equivalent_programs=True))

    assert [item["candidate_digest"] for item in reused_survivors] == [
        item["candidate_digest"] for item in legacy_survivors]
    assert reused_receipt["candidate_outcomes"] == legacy_receipt[
        "candidate_outcomes"]
    assert 0 < reused_receipt["candidate_execution_reuse_count"]
    assert reused_receipt["candidate_example_evaluations"] < legacy_receipt[
        "candidate_example_evaluations"]
    verify_experimental_procedure_composition_filter(
        reused_receipt, search_receipt=search_receipt, candidates=candidates,
        survivors=reused_survivors, target_recurrence_context_id=context,
        labeled_examples=feedback)


def test_v3_equivalence_reuse_collapses_independent_idempotent_rewrites():
    target_context = _context("8")
    first_operation = {"op": "text_replace_after_token",
        "preceding_token": "p1", "target_token": "t1",
        "replacement": "r1"}
    second_operation = {"op": "text_replace_after_token",
        "preceding_token": "p2", "target_token": "t2",
        "replacement": "r2"}
    first = _validated_skill(skill_id="idempotent-first-a",
        context=_context("a"), program=[first_operation],
        examples=[("p1 t1", "p1 r1"), ("x", "x"), ("p1 t1 y", "p1 r1 y")])
    duplicate = _validated_skill(skill_id="idempotent-first-b",
        context=_context("b"), program=[first_operation],
        examples=[("p1 t1", "p1 r1"), ("x", "x"), ("p1 t1 y", "p1 r1 y")])
    second = _validated_skill(skill_id="idempotent-second",
        context=_context("c"), program=[second_operation],
        examples=[("p2 t2", "p2 r2"), ("x", "x"), ("p2 t2 y", "p2 r2 y")])
    archive = build_experimental_procedure_archive(
        archive_id="idempotent-rewrite-reuse",
        procedures=[first, duplicate, second],
        source_protocol_digest="sha256:" + "a" * 64)
    protocols = [build_context_transfer_protocol(
        experiment_id="idempotent-rewrite-reuse",
        target_recurrence_context_id=target_context,
        allowed_source_context_pair=[left, right])
        for index, left in enumerate(sorted({first["recurrence_context_id"],
            duplicate["recurrence_context_id"], second["recurrence_context_id"]}))
        for right in sorted({first["recurrence_context_id"],
            duplicate["recurrence_context_id"], second["recurrence_context_id"]})[
                index + 1:]]
    candidates, search_receipt = search_experimental_procedure_compositions(
        archive=archive, input_type="text", output_type="text",
        context_transfer_protocols=protocols, allow_same_context_pairs=False)
    feedback = [{"input": "p1 t1 p2 t2",
        "expected_output": "p1 r1 p2 r2",
        "recurrence_context_id": target_context}]

    legacy_survivors, legacy_receipt = (
        filter_experimental_procedure_composition_candidates(
            search_receipt=search_receipt, candidates=candidates,
            target_recurrence_context_id=target_context,
            labeled_examples=feedback, reuse_proven_equivalent_programs=True))
    current_survivors, current_receipt = (
        filter_experimental_procedure_composition_candidates(
            search_receipt=search_receipt, candidates=candidates,
            target_recurrence_context_id=target_context,
            labeled_examples=feedback, reuse_proven_equivalent_programs=True,
            equivalence_normalization_version=2))

    assert [row["candidate_digest"] for row in current_survivors] == [
        row["candidate_digest"] for row in legacy_survivors]
    assert current_receipt["candidate_outcomes"] == legacy_receipt[
        "candidate_outcomes"]
    assert current_receipt["schema_version"].endswith(":v3_equivalence_reuse")
    assert current_receipt["equivalence_normalization_version"] == 2
    assert current_receipt["candidate_example_evaluations"] < legacy_receipt[
        "candidate_example_evaluations"]
    assert current_receipt["candidate_execution_reuse_count"] > legacy_receipt[
        "candidate_execution_reuse_count"]
    verify_experimental_procedure_composition_filter(
        current_receipt, search_receipt=search_receipt, candidates=candidates,
        survivors=current_survivors,
        target_recurrence_context_id=target_context,
        labeled_examples=feedback)


def test_composed_skill_validation_rejects_acquisition_overlap():
    context = _context("7")
    skill = _validated_skill(
        skill_id="overlap-prefix",
        context=context,
        program=[{"op": "text_prefix", "value": "p:"}],
        examples=[("x", "p:x"), ("y", "p:y"), ("z", "p:z")],
    )
    archive = build_experimental_procedure_archive(
        archive_id="overlap-source",
        procedures=[skill],
        source_protocol_digest="sha256:" + "6" * 64,
    )
    candidates, _ = search_experimental_procedure_compositions(
        archive=archive, input_type="text", output_type="text"
    )
    # Prefix composed with itself remains deterministic and text-typed.
    candidate = candidates[0]
    acquisition = [{"input": "ab", "expected_output": "p:p:ab",
        "recurrence_context_id": context}]
    with pytest.raises(ExperimentalProcedureError,
            match="procedure_validation_input_overlaps_acquisition"):
        validate_experimental_candidate(
            candidate=candidate,
            acquisition_examples=acquisition,
            validation_examples=[
                {"input": "ab", "expected_output": "p:p:ab",
                    "recurrence_context_id": context},
                {"input": "cd", "expected_output": "p:p:cd",
                    "recurrence_context_id": context},
            ],
        )


def test_composition_search_enforces_pair_evaluation_bound():
    context = _context("8")
    skill = _validated_skill(
        skill_id="bounded-prefix",
        context=context,
        program=[{"op": "text_prefix", "value": "p:"}],
        examples=[("x", "p:x"), ("y", "p:y"), ("z", "p:z")],
    )
    reverse = _validated_skill(
        skill_id="bounded-reverse",
        context=context,
        program=[{"op": "text_reverse"}],
        examples=[("abc", "cba"), ("xy", "yx"), ("123", "321")],
    )
    archive = build_experimental_procedure_archive(
        archive_id="bounded-source",
        procedures=[skill, reverse],
        source_protocol_digest="sha256:" + "7" * 64,
    )
    with pytest.raises(ExperimentalProcedureArchiveError,
            match="composition_search_pair_limit_exceeded"):
        search_experimental_procedure_compositions(
            archive=archive,
            input_type="text",
            output_type="text",
            max_pair_evaluations=1,
        )


def test_composition_search_keeps_default_bound_and_allows_explicit_bounded_expansion():
    context = _context("a")
    skills = [
        _validated_skill(
            skill_id=f"expanded-bound-{index:02d}",
            context=context,
            program=[{"op": "text_prefix", "value": f"p{index:02d}:"}],
            examples=[("x", f"p{index:02d}:x"),
                ("y", f"p{index:02d}:y"), ("z", f"p{index:02d}:z")],
        )
        for index in range(65)
    ]
    archive = build_experimental_procedure_archive(
        archive_id="expanded-bound-source",
        procedures=skills,
        source_protocol_digest="sha256:" + "9" * 64,
    )
    with pytest.raises(ExperimentalProcedureArchiveError,
            match="composition_search_pair_limit_exceeded"):
        search_experimental_procedure_compositions(
            archive=archive, input_type="text", output_type="text"
        )

    candidates, receipt = search_experimental_procedure_compositions(
        archive=archive,
        input_type="text",
        output_type="text",
        max_pair_evaluations=4225,
    )
    assert receipt["ordered_pair_evaluations"] == 4225
    assert receipt["candidate_count"] == 4225
    assert len(candidates) == 4225
    verify_experimental_procedure_composition_search(
        receipt,
        archive=archive,
        candidates=candidates,
        input_type="text",
        output_type="text",
        max_pair_evaluations=4225,
    )

    with pytest.raises(ExperimentalProcedureArchiveError,
            match="composition_search_bound_invalid"):
        search_experimental_procedure_compositions(
            archive=archive,
            input_type="text",
            output_type="text",
            max_pair_evaluations=16385,
        )



def test_composition_search_can_exclude_same_context_pairs_explicitly():
    context = _context("a")
    first = _validated_skill(
        skill_id="same-context-first",
        context=context,
        program=[{"op": "text_prefix", "value": "p:"}],
        examples=[("x", "p:x"), ("y", "p:y"), ("z", "p:z")],
    )
    second = _validated_skill(
        skill_id="same-context-second",
        context=context,
        program=[{"op": "text_reverse"}],
        examples=[("abc", "cba"), ("xy", "yx"), ("123", "321")],
    )
    archive = build_experimental_procedure_archive(
        archive_id="same-context-source",
        procedures=[first, second],
        source_protocol_digest="sha256:" + "a" * 64,
    )
    candidates, receipt = search_experimental_procedure_compositions(
        archive=archive,
        input_type="text",
        output_type="text",
        allow_same_context_pairs=False,
    )
    assert candidates == []
    assert receipt["type_compatible_pair_count"] == 4
    assert receipt["context_protocol_skipped_pair_count"] == 0
    assert receipt["same_context_pair_skipped_count"] == 4
    verify_experimental_procedure_composition_search(
        receipt,
        archive=archive,
        candidates=candidates,
        input_type="text",
        output_type="text",
        allow_same_context_pairs=False,
    )


def test_nested_qualified_components_survive_target_validation_and_archive_restore():
    context_a, context_b, target_context = (
        _context("a"), _context("b"), _context("c")
    )
    prefix = _validated_skill(
        skill_id="nested-prefix",
        context=context_a,
        program=[{"op": "text_prefix", "value": "p:"}],
        examples=[("x", "p:x"), ("y", "p:y"), ("z", "p:z")],
    )
    reverse = _validated_skill(
        skill_id="nested-reverse",
        context=context_b,
        program=[{"op": "text_reverse"}],
        examples=[("abc", "cba"), ("xy", "yx"), ("123", "321")],
    )
    archive = build_experimental_procedure_archive(
        archive_id="nested-component-restore",
        procedures=[prefix, reverse],
        source_protocol_digest="sha256:" + "5" * 64,
    )
    protocol = build_context_transfer_protocol(
        experiment_id="nested-component-restore",
        target_recurrence_context_id=target_context,
        allowed_source_context_pair=[context_a, context_b],
    )
    candidates, search_receipt = search_experimental_procedure_compositions(
        archive=archive,
        input_type="text",
        output_type="text",
        context_transfer_protocols=[protocol],
        preserve_components=True,
    )
    verify_experimental_procedure_composition_search(
        search_receipt,
        archive=archive,
        candidates=candidates,
        input_type="text",
        output_type="text",
        context_transfer_protocols=[protocol],
        preserve_components=True,
    )
    candidate = next(item for item in candidates
        if item["source_skill_ids"] == [
            reverse["skill_id"], prefix["skill_id"]
        ])
    from sentientos.experimental_procedural_skill_archive import _digest
    candidate_semantic = {key: value for key, value in candidate.items()
        if key != "candidate_digest"}
    assert candidate["candidate_digest"] == _digest(candidate_semantic)
    assert [op["op"] for op in candidate["program"]] == [
        "procedure_call", "procedure_call"
    ]
    assert execute_experimental_candidate(candidate, "ghij") == "p:jihg"

    acquisition = [{
        "input": "ghij",
        "expected_output": "p:jihg",
        "recurrence_context_id": target_context,
    }]
    validation = [
        {"input": "plum", "expected_output": "p:mulp",
            "recurrence_context_id": target_context},
        {"input": "waltz", "expected_output": "p:ztlaw",
            "recurrence_context_id": target_context},
    ]
    validation_receipt = validate_experimental_candidate(
        candidate=candidate,
        acquisition_examples=acquisition,
        validation_examples=validation,
    )
    qualified = build_target_validated_procedure(
        candidate=candidate,
        validation_receipt=validation_receipt,
        skill_id="nested-reverse-then-prefix",
    )
    restored_archive = verify_experimental_procedure_archive(
        json.loads(json.dumps(build_experimental_procedure_archive(
            archive_id="nested-qualified-restore",
            procedures=[qualified],
            source_protocol_digest="sha256:" + "6" * 64,
        )))
    )
    restored = restored_archive["procedures"][0]
    assert restored["dependency_skill_digests"] == sorted([
        prefix["skill_digest"], reverse["skill_digest"]
    ])
    assert execute_experimental_procedure(restored, "straw") == "p:warts"

    suffix = _validated_skill(
        skill_id="nested-followup-suffix",
        context=target_context,
        program=[{"op": "text_suffix", "value": "!"}],
        examples=[("one", "one!"), ("two", "two!"),
            ("three", "three!")],
    )
    flattened = compose_experimental_procedures(
        first=restored,
        second=suffix,
        candidate_id="flattened-nested-followup",
        preserve_components=False,
    )
    assert all(operation["op"] != "procedure_call"
        for operation in flattened["program"])
    assert execute_experimental_candidate(flattened, "straw") == "p:warts!"

    nested_archive = build_experimental_procedure_archive(
        archive_id="nested-followup-search",
        procedures=[restored, suffix],
        source_protocol_digest="sha256:" + "7" * 64,
    )
    flattened_candidates, flattened_search = (
        search_experimental_procedure_compositions(
            archive=nested_archive,
            input_type="text",
            output_type="text",
            preserve_components=False,
        ))
    verify_experimental_procedure_composition_search(
        flattened_search,
        archive=nested_archive,
        candidates=flattened_candidates,
        input_type="text",
        output_type="text",
        preserve_components=False,
    )
    archived_flattened = next(candidate for candidate in flattened_candidates
        if candidate["source_skill_ids"] == [restored["skill_id"], suffix["skill_id"]])
    assert all(operation["op"] != "procedure_call"
        for operation in archived_flattened["program"])
    assert execute_experimental_candidate(archived_flattened, "straw") == "p:warts!"


def test_learner_projection_omits_qualification_rows_and_binds_private_evidence():
    examples = [
        ("private-acquisition-alpha", "ahpla-noitisiuqca-etavirp"),
        ("private-heldout-beta", "ateb-tuodleh-etavirp"),
        ("private-heldout-gamma", "ammag-tuodleh-etavirp"),
    ]
    qualified = _validated_skill(
        skill_id="private-projection",
        context=_context("e"),
        program=[{"op": "text_reverse"}],
        examples=examples,
    )
    projection = build_learner_procedure_projection(
        qualified_skill=qualified,
        learner_skill_id="learner-projection",
    )

    assert projection["qualification_status"] == "candidate"
    assert projection["qualification_receipts"] == []
    assert projection["validation_receipt_digests"] == []
    assert projection["source_candidate_digest"] is None
    serialized_projection = json.dumps(projection, sort_keys=True)
    for value in (examples[0][0], examples[0][1],
            examples[1][0], examples[1][1], examples[2][0], examples[2][1]):
        assert value not in serialized_projection
    for value, expected in examples:
        assert execute_experimental_procedure(projection, value) == expected

    binding = build_private_learner_projection_binding(
        qualified_skill=qualified, learner_projection=projection)
    assert binding["learner_visible"] is False
    assert binding["qualified_skill_digest"] == qualified["skill_digest"]
    assert binding["learner_projection_digest"] == projection["skill_digest"]
    assert verify_private_learner_projection_binding(
        binding=binding, qualified_skill=qualified,
        learner_projection=projection) == binding
    learner_archive = build_learner_procedure_archive(
        archive_id="learner-safe-procedures",
        projections=[projection],
        source_protocol_digest=binding["program_digest"],
        source_artifact_digests=[binding["qualified_skill_digest"]],
    )
    checked_archive = verify_learner_procedure_archive(learner_archive)
    selected, selection = select_learner_procedure_skills(
        archive=checked_archive,
        task_family_id=projection["task_family_id"],
        input_type=projection["input_type"],
        output_type=projection["output_type"],
        allowed_source_context_ids=[projection["recurrence_context_id"]],
    )
    assert selection["qualification_claim"] is False
    assert [item["skill_digest"] for item in selected] == [
        projection["skill_digest"]]
    serialized_archive = json.dumps(learner_archive, sort_keys=True)
    for value in (examples[0][0], examples[0][1],
            examples[1][0], examples[1][1], examples[2][0], examples[2][1]):
        assert value not in serialized_archive


def test_private_projection_binding_rejects_changed_projection():
    qualified = _validated_skill(
        skill_id="projection-binding",
        context=_context("f"),
        program=[{"op": "text_reverse"}],
        examples=[
            ("source-one-private", "etavirp-eno-ecruos"),
            ("heldout-two-private", "etavirp-owt-tuodleh"),
            ("heldout-three-private", "etavirp-eerht-tuodleh"),
        ],
    )
    projection = build_learner_procedure_projection(
        qualified_skill=qualified,
        learner_skill_id="bound-projection",
    )
    binding = build_private_learner_projection_binding(
        qualified_skill=qualified, learner_projection=projection)
    altered = build_learner_procedure_projection(
        qualified_skill=qualified,
        learner_skill_id="different-projection",
    )
    with pytest.raises(ExperimentalProcedureError,
            match="procedure_projection_binding_invalid"):
        verify_private_learner_projection_binding(
            binding=binding, qualified_skill=qualified,
            learner_projection=altered)


def test_learner_archive_rejects_candidate_with_nested_qualified_receipt():
    qualified = _validated_skill(
        skill_id="nested-private-source",
        context=_context("a"),
        program=[{"op": "text_reverse"}],
        examples=[
            ("source-private-one", "eno-etavirp-ecruos"),
            ("heldout-private-two", "owt-etavirp-tuodleh"),
            ("heldout-private-three", "eerht-etavirp-tuodleh"),
        ],
    )
    nested_candidate = build_experimental_procedure(
        skill_id="nested-candidate",
        task_family_id=qualified["task_family_id"],
        input_type="text",
        output_type="text",
        program=[{"op": "procedure_call", "skill": qualified}],
        source_bindings=[{
            "source_id": qualified["skill_id"],
            "source_digest": qualified["skill_digest"],
        }],
        dependency_skill_digests=[qualified["skill_digest"]],
        recurrence_context_id=qualified["recurrence_context_id"],
    )
    with pytest.raises(ExperimentalProcedureArchiveError,
            match="learner_archive_nested_qualified_procedure"):
        build_learner_procedure_archive(
            archive_id="reject-nested-receipt",
            projections=[nested_candidate],
            source_protocol_digest=qualified["validation_receipt_digests"][0],
        )


def test_learner_projection_flattens_nested_qualified_components():
    context = _context("b")
    first = _validated_skill(
        skill_id="projection-component-first",
        context=context,
        program=[{"op": "text_suffix", "value": ":first"}],
        examples=[("one", "one:first"), ("two", "two:first"),
            ("three", "three:first")],
    )
    second = _validated_skill(
        skill_id="projection-component-second",
        context=context,
        program=[{"op": "text_suffix", "value": ":second"}],
        examples=[("one:first", "one:first:second"),
            ("two:first", "two:first:second"),
            ("three:first", "three:first:second")],
    )
    candidate = compose_experimental_procedures(
        first=first,
        second=second,
        candidate_id="nested-qualified-candidate",
        preserve_components=True,
    )
    receipt = validate_experimental_candidate(
        candidate=candidate,
        acquisition_examples=[{
            "input": "four", "expected_output": "four:first:second",
            "recurrence_context_id": context,
        }],
        validation_examples=[
            {"input": "five", "expected_output": "five:first:second",
                "recurrence_context_id": context},
            {"input": "six", "expected_output": "six:first:second",
                "recurrence_context_id": context},
        ],
    )
    qualified = build_target_validated_procedure(
        candidate=candidate,
        validation_receipt=receipt,
        skill_id="nested-qualified-procedure",
    )
    projection = build_learner_procedure_projection(
        qualified_skill=qualified,
        learner_skill_id="flattened-learner-projection",
    )

    assert all(op["op"] != "procedure_call" for op in projection["program"])
    assert execute_experimental_procedure(
        projection, "future-input") == "future-input:first:second"
    assert projection["qualification_receipts"] == []


def test_learner_projections_compose_into_a_new_context_qualified_skill():
    source_context_a = _context("c")
    source_context_b = _context("d")
    target_context = _context("e")
    prefix = _validated_skill(
        skill_id="learner-composition-prefix",
        context=source_context_a,
        program=[{"op": "text_prefix", "value": "p:"}],
        examples=[("x", "p:x"), ("y", "p:y"), ("z", "p:z")],
    )
    reverse = _validated_skill(
        skill_id="learner-composition-reverse",
        context=source_context_b,
        program=[{"op": "text_reverse"}],
        examples=[("abc", "cba"), ("xy", "yx"), ("123", "321")],
    )
    prefix_projection = build_learner_procedure_projection(
        qualified_skill=prefix, learner_skill_id="learner-prefix-projection")
    reverse_projection = build_learner_procedure_projection(
        qualified_skill=reverse, learner_skill_id="learner-reverse-projection")
    learner_archive = build_learner_procedure_archive(
        archive_id="learner-composition-sources",
        projections=[prefix_projection, reverse_projection],
        source_protocol_digest="sha256:" + "6" * 64,
        source_artifact_digests=[prefix["skill_digest"], reverse["skill_digest"]],
    )
    transfer = build_context_transfer_protocol(
        experiment_id="learner-projection-composition",
        target_recurrence_context_id=target_context,
        allowed_source_context_pair=[source_context_a, source_context_b],
    )

    candidate = compose_experimental_procedures(
        first=reverse_projection,
        second=prefix_projection,
        candidate_id="learner-composed-target-candidate",
        context_transfer_protocol=transfer,
        preserve_components=False,
    )
    assert candidate["qualification_status"] == "candidate"
    assert candidate["target_recurrence_context_id"] == target_context
    assert all(op["op"] != "procedure_call" for op in candidate["program"])
    assert execute_experimental_candidate(candidate, "ab") == "p:ba"

    acquisition = [{
        "input": "cd", "expected_output": "p:dc",
        "recurrence_context_id": target_context,
    }]
    validation = [
        {"input": "ef", "expected_output": "p:fe",
            "recurrence_context_id": target_context},
        {"input": "gh", "expected_output": "p:hg",
            "recurrence_context_id": target_context},
    ]
    receipt = validate_experimental_candidate(
        candidate=candidate, acquisition_examples=acquisition,
        validation_examples=validation)
    qualified_target = build_target_validated_procedure(
        candidate=candidate, validation_receipt=receipt,
        skill_id="learner-composed-target")
    target_projection = build_learner_procedure_projection(
        qualified_skill=qualified_target,
        learner_skill_id="learner-composed-target-projection")
    target_binding = build_private_learner_projection_binding(
        qualified_skill=qualified_target,
        learner_projection=target_projection)
    prior_archive = learner_archive
    learner_archive, extension = extend_learner_procedure_archive(
        archive=prior_archive,
        projections=[target_projection],
        source_protocol_digest=transfer["protocol_digest"],
        source_artifact_digests=[qualified_target["skill_digest"]],
    )
    assert learner_archive["version"] == prior_archive["version"] + 1
    assert extension["previous_archive_digest"] == prior_archive["archive_digest"]
    assert extension["added_projection_digests"] == [
        target_projection["skill_digest"]]
    assert set(extension["retained_projection_digests"]) == {
        prefix_projection["skill_digest"], reverse_projection["skill_digest"]}
    assert prior_archive["archive_digest"] in learner_archive[
        "source_artifact_digests"]
    assert verify_learner_procedure_archive_extension(
        receipt=extension, prior_archive=prior_archive,
        updated_archive=learner_archive,
        added_projections=[target_projection],
        source_protocol_digest=transfer["protocol_digest"],
        source_artifact_digests=[qualified_target["skill_digest"]],
    ) == extension
    tampered_archive = dict(learner_archive)
    tampered_archive["version"] += 1
    with pytest.raises(ExperimentalProcedureArchiveError,
            match="learner_archive_extension_binding_invalid"):
        verify_learner_procedure_archive_extension(
            receipt=extension, prior_archive=prior_archive,
            updated_archive=tampered_archive,
            added_projections=[target_projection],
            source_protocol_digest=transfer["protocol_digest"],
            source_artifact_digests=[qualified_target["skill_digest"]])
    with pytest.raises(ExperimentalProcedureArchiveError,
            match="learner_archive_extension_projection_repeated"):
        extend_learner_procedure_archive(
            archive=learner_archive, projections=[target_projection],
            source_protocol_digest=transfer["protocol_digest"])

    selected, selection = select_learner_procedure_skills(
        archive=learner_archive,
        task_family_id=target_projection["task_family_id"],
        input_type="text", output_type="text",
        allowed_source_context_ids=[target_context])
    assert selection["qualification_claim"] is False
    assert [item["skill_digest"] for item in selected] == [
        target_projection["skill_digest"]]
    assert execute_experimental_procedure(selected[0], "ij") == "p:ji"
    learner_json = json.dumps(learner_archive, sort_keys=True)
    private_values = [
        value for rows in (
            [("x", "p:x"), ("y", "p:y"), ("z", "p:z")],
            [("abc", "cba"), ("xy", "yx"), ("123", "321")],
            [("cd", "p:dc"), ("ef", "p:fe"), ("gh", "p:hg")],
        ) for row in rows for value in row
    ]
    assert all(json.dumps(value) not in learner_json for value in private_values)
    assert "expected_output" not in learner_json
    assert json.dumps(target_binding, sort_keys=True) not in learner_json
    assert [item["qualification_receipts"] for item in selected] == [[]]


def test_learner_archive_correction_replaces_one_candidate_and_preserves_others():
    context, other_context = _context("b"), _context("c")
    old_qualified = _validated_skill(
        skill_id="correction-target", context=context,
        program=[{"op": "text_suffix", "value": ":old"}],
        examples=[("x", "x:old"), ("y", "y:old"), ("z", "z:old")],
    )
    old_projection = build_learner_procedure_projection(
        qualified_skill=old_qualified, learner_skill_id="correction-target-projection")
    dependent_component = _validated_skill(
        skill_id="correction-dependent-prefix", context=context,
        program=[{"op": "text_prefix", "value": "new:"}],
        examples=[("x", "new:x"), ("y", "new:y"), ("z", "new:z")],
    )
    dependent_candidate = compose_experimental_procedures(
        first=old_projection, second=dependent_component,
        candidate_id="correction-dependent-composition")
    dependent_validation = validate_experimental_candidate(
        candidate=dependent_candidate,
        acquisition_examples=[{"input": "a", "expected_output": "new:a:old",
            "recurrence_context_id": context}],
        validation_examples=[
            {"input": "b", "expected_output": "new:b:old",
                "recurrence_context_id": context},
            {"input": "c", "expected_output": "new:c:old",
                "recurrence_context_id": context},
        ])
    dependent_qualified = build_target_validated_procedure(
        candidate=dependent_candidate, validation_receipt=dependent_validation,
        skill_id="correction-dependent-qualified")
    dependent_projection = build_learner_procedure_projection(
        qualified_skill=dependent_qualified,
        learner_skill_id="correction-dependent-projection")
    next_component = _validated_skill(
        skill_id="correction-next-suffix", context=context,
        program=[{"op": "text_suffix", "value": "!"}],
        examples=[("x", "x!"), ("y", "y!"), ("z", "z!")],
    )
    next_candidate = compose_experimental_procedures(
        first=dependent_projection, second=next_component,
        candidate_id="correction-next-composition")
    next_validation = validate_experimental_candidate(
        candidate=next_candidate,
        acquisition_examples=[{"input": "a", "expected_output": "new:a:old!",
            "recurrence_context_id": context}],
        validation_examples=[
            {"input": "b", "expected_output": "new:b:old!",
                "recurrence_context_id": context},
            {"input": "c", "expected_output": "new:c:old!",
                "recurrence_context_id": context},
        ])
    next_qualified = build_target_validated_procedure(
        candidate=next_candidate, validation_receipt=next_validation,
        skill_id="correction-next-qualified")
    next_projection = build_learner_procedure_projection(
        qualified_skill=next_qualified,
        learner_skill_id="correction-next-projection")
    assert old_projection["skill_digest"] in dependent_projection[
        "dependency_skill_digests"]
    assert dependent_projection["skill_digest"] in next_projection[
        "dependency_skill_digests"]
    unrelated_qualified = _validated_skill(
        skill_id="unrelated-retained", context=other_context,
        program=[{"op": "text_reverse"}],
        examples=[("abc", "cba"), ("xy", "yx"), ("123", "321")],
    )
    unrelated = build_learner_procedure_projection(
        qualified_skill=unrelated_qualified, learner_skill_id="unrelated-projection")
    archive = build_learner_procedure_archive(
        archive_id="correction-archive",
        projections=[old_projection, dependent_projection, next_projection,
            unrelated],
        source_protocol_digest="sha256:" + "8" * 64)
    replacement = build_experimental_procedure(
        skill_id=old_projection["skill_id"], task_family_id=old_projection["task_family_id"],
        input_type="text", output_type="text",
        program=[{"op": "text_prefix", "value": "new:"}],
        source_bindings=old_projection["source_bindings"], recurrence_context_id=context,
        version=old_projection["version"] + 1)
    updated, receipt = correct_learner_procedure_archive_projection(
        archive=archive, superseded_projection_digest=old_projection["skill_digest"],
        replacement_projection=replacement, source_protocol_digest="sha256:" + "9" * 64)
    assert sorted(row["skill_digest"] for row in updated["projections"]) == sorted([
        replacement["skill_digest"], unrelated["skill_digest"]])
    assert updated["version"] == archive["version"] + 1
    assert archive["archive_digest"] in updated["source_artifact_digests"]
    assert receipt["invalidated_dependent_projection_digests"] == sorted([
        dependent_projection["skill_digest"], next_projection["skill_digest"]])
    assert receipt["preserved_unrelated_projection_digests"] == [unrelated["skill_digest"]]
    assert receipt["correction_projection_scans"] == 16
    assert receipt["correction_dependency_edges_checked"] == 3
    assert receipt["correction_projections_rebuilt"] == 2
    verify_learner_procedure_archive_correction(
        receipt=receipt, prior_archive=archive, updated_archive=updated,
        superseded_projection_digest=old_projection["skill_digest"],
        replacement_projection=replacement, source_protocol_digest="sha256:" + "9" * 64)
    assert execute_experimental_procedure(replacement, "x") == "new:x"
    assert execute_experimental_procedure(unrelated, "abc") == "cba"
    with pytest.raises(ExperimentalProcedureArchiveError,
            match="learner_archive_correction_binding_invalid"):
        verify_learner_procedure_archive_correction(
            receipt=dict(receipt, applicability_established=True), prior_archive=archive,
            updated_archive=updated,
            superseded_projection_digest=old_projection["skill_digest"],
            replacement_projection=replacement, source_protocol_digest="sha256:" + "9" * 64)


def test_learner_archive_correction_counts_dependency_invalidation_work():
    context = _context("e")
    old_qualified = _validated_skill(
        skill_id="correction-count-source", context=context,
        program=[{"op": "text_suffix", "value": ":old"}],
        examples=[("x", "x:old"), ("y", "y:old"), ("z", "z:old")],
    )
    old_projection = build_learner_procedure_projection(
        qualified_skill=old_qualified,
        learner_skill_id="z-correction-count-source-projection")
    dependent = build_experimental_procedure(
        skill_id="b-correction-count-dependent",
        task_family_id=old_projection["task_family_id"],
        input_type="text", output_type="text",
        program=[{"op": "text_reverse"}],
        source_bindings=[{"source_id": old_projection["skill_id"],
            "source_digest": old_projection["skill_digest"]}],
        dependency_skill_digests=[old_projection["skill_digest"]],
        recurrence_context_id=context,
    )
    descendant = build_experimental_procedure(
        skill_id="a-correction-count-descendant",
        task_family_id=old_projection["task_family_id"],
        input_type="text", output_type="text",
        program=[{"op": "text_suffix", "value": ":grandchild"}],
        source_bindings=[{"source_id": dependent["skill_id"],
            "source_digest": dependent["skill_digest"]}],
        dependency_skill_digests=[dependent["skill_digest"]],
        recurrence_context_id=context,
    )
    unrelated = build_experimental_procedure(
        skill_id="m-correction-count-unrelated", task_family_id="other-family",
        input_type="text", output_type="text",
        program=[{"op": "text_prefix", "value": "safe:"}],
        source_bindings=[{"source_id": "unrelated-source",
            "source_digest": "sha256:" + "7" * 64}],
        recurrence_context_id=_context("f"),
    )
    archive = build_learner_procedure_archive(
        archive_id="correction-count-archive",
        projections=[old_projection, dependent, descendant, unrelated],
        source_protocol_digest="sha256:" + "8" * 64)
    replacement = build_experimental_procedure(
        skill_id=old_projection["skill_id"],
        task_family_id=old_projection["task_family_id"],
        input_type="text", output_type="text",
        program=[{"op": "text_prefix", "value": "new:"}],
        source_bindings=old_projection["source_bindings"],
        recurrence_context_id=context, version=old_projection["version"] + 1)

    updated, receipt = correct_learner_procedure_archive_projection(
        archive=archive,
        superseded_projection_digest=old_projection["skill_digest"],
        replacement_projection=replacement,
        source_protocol_digest="sha256:" + "9" * 64)

    assert receipt["invalidated_dependent_projection_digests"] == sorted([
        dependent["skill_digest"], descendant["skill_digest"]])
    assert receipt["correction_dependency_edges_checked"] == 3
    assert receipt["correction_projection_scans"] == 20
    assert receipt["correction_projections_rebuilt"] == 2
    assert {item["skill_digest"] for item in updated["projections"]} == {
        replacement["skill_digest"], unrelated["skill_digest"]}


def test_learner_candidate_prediction_reports_conflict_without_applying_rule():
    context = _context("d")
    candidates = [build_experimental_procedure(
        skill_id=skill_id, task_family_id="integer-affine",
        input_type="integer", output_type="integer",
        program=[{"op": "integer_affine", "multiplier": multiplier, "offset": 1}],
        source_bindings=[{"source_id": "prediction-test",
            "source_digest": "sha256:" + "a" * 64}],
        recurrence_context_id=context)
        for skill_id, multiplier in (("prediction-a", 2), ("prediction-b", 3))]
    archive = build_learner_procedure_archive(
        archive_id="prediction-test-archive", projections=candidates,
        source_protocol_digest="sha256:" + "b" * 64)

    predictions, receipt = predict_learner_procedure_skills(
        archive=archive, task_family_id="integer-affine",
        input_type="integer", output_type="integer", input_value=4,
        allowed_source_context_ids=[context])
    assert [item["predicted_output"] for item in predictions] == [9, 13]
    assert receipt["status"] == "output_conflict"
    assert receipt["distinct_output_count"] == 2
    assert receipt["applicability_assessed"] is False
    assert receipt["application_selected"] is False
    assert receipt["authority"] is False
    verify_learner_procedure_predictions(
        predictions=predictions, receipt=receipt, archive=archive,
        task_family_id="integer-affine", input_type="integer",
        output_type="integer", input_value=4,
        allowed_source_context_ids=[context])
    with pytest.raises(ExperimentalProcedureArchiveError,
            match="learner_procedure_prediction_binding_invalid"):
        verify_learner_procedure_predictions(
            predictions=predictions,
            receipt=dict(receipt, application_selected=True), archive=archive,
            task_family_id="integer-affine", input_type="integer",
            output_type="integer", input_value=4,
            allowed_source_context_ids=[context])


def test_sequence_map_composes_qualified_text_skill_over_tokens_and_survives_archive():
    context = _context("7")
    prefix = _validated_skill(
        skill_id="sequence-map-prefix",
        context=context,
        program=[{"op": "text_prefix", "value": "tag:"}],
        examples=[
            ("red", "tag:red"),
            ("blue", "tag:blue"),
            ("green", "tag:green"),
        ],
    )
    map_skill = build_experimental_procedure(
        skill_id="sequence-map-prefixes",
        task_family_id="sequence-map",
        input_type="sequence_text",
        output_type="sequence_text",
        program=[build_sequence_map_text_operation(prefix)],
        source_bindings=[{
            "source_id": prefix["skill_id"],
            "source_digest": prefix["skill_digest"],
        }],
        dependency_skill_digests=[prefix["skill_digest"]],
        recurrence_context_id=context,
    )
    map_receipt = validate_experimental_procedure(
        skill=map_skill,
        acquisition_examples=[{
            "input": ["red", "blue"],
            "expected_output": ["tag:red", "tag:blue"],
            "recurrence_context_id": context,
        }],
        validation_examples=[
            {"input": ["green"],
                "expected_output": ["tag:green"],
                "recurrence_context_id": context},
            {"input": ["black", "white"],
                "expected_output": ["tag:black", "tag:white"],
                "recurrence_context_id": context},
        ],
    )
    qualified_map = build_target_validated_procedure_from_skill(
        skill=map_skill,
        validation_receipt=map_receipt,
        skill_id="sequence-map-prefixes-qualified",
    )

    join_skill = build_experimental_procedure(
        skill_id="sequence-map-join",
        task_family_id="sequence-map",
        input_type="sequence_text",
        output_type="text",
        program=[{"op": "sequence_join_whitespace"}],
        source_bindings=[{
            "source_id": "sequence-map-join-source",
            "source_digest": "sha256:" + "8" * 64,
        }],
        recurrence_context_id=context,
    )
    join_receipt = validate_experimental_procedure(
        skill=join_skill,
        acquisition_examples=[{
            "input": ["one", "two"],
            "expected_output": "one two",
            "recurrence_context_id": context,
        }],
        validation_examples=[
            {"input": ["three"],
                "expected_output": "three",
                "recurrence_context_id": context},
            {"input": ["four", "five", "six"],
                "expected_output": "four five six",
                "recurrence_context_id": context},
        ],
    )
    qualified_join = build_target_validated_procedure_from_skill(
        skill=join_skill,
        validation_receipt=join_receipt,
        skill_id="sequence-map-join-qualified",
    )

    candidate = compose_experimental_procedures(
        first=qualified_map,
        second=qualified_join,
        candidate_id="sequence-map-then-join",
    )
    assert execute_experimental_candidate(
        candidate, ["red", "blue"]) == "tag:red tag:blue"
    target_receipt = validate_experimental_candidate(
        candidate=candidate,
        acquisition_examples=[{
            "input": ["amber", "violet"],
            "expected_output": "tag:amber tag:violet",
            "recurrence_context_id": context,
        }],
        validation_examples=[
            {"input": ["copper"],
                "expected_output": "tag:copper",
                "recurrence_context_id": context},
            {"input": ["silver", "gold"],
                "expected_output": "tag:silver tag:gold",
                "recurrence_context_id": context},
        ],
    )
    qualified = build_target_validated_procedure(
        candidate=candidate,
        validation_receipt=target_receipt,
        skill_id="qualified-sequence-map-then-join",
    )
    projection = build_learner_procedure_projection(
        qualified_skill=qualified,
        learner_skill_id="learner-sequence-map-then-join",
    )
    archive = build_experimental_procedure_archive(
        archive_id="sequence-map-qualified-archive",
        procedures=[qualified],
        source_protocol_digest=target_receipt["validation_digest"],
    )
    restored = verify_experimental_procedure_archive(
        json.loads(json.dumps(archive)))["procedures"][0]
    assert execute_experimental_procedure(
        restored, ["future", "tokens"]) == "tag:future tag:tokens"
    assert execute_experimental_procedure(
        projection, ["new", "context"]) == "tag:new tag:context"


def test_sequence_map_rejects_changed_source_behavior():
    context = _context("8")
    prefix = _validated_skill(
        skill_id="sequence-map-source-binding",
        context=context,
        program=[{"op": "text_prefix", "value": "x:"}],
        examples=[("a", "x:a"), ("b", "x:b"), ("c", "x:c")],
    )
    operation = build_sequence_map_text_operation(prefix)
    tampered = dict(operation)
    tampered["program"] = [{"op": "text_suffix", "value": ":changed"}]
    with pytest.raises(ExperimentalProcedureError,
            match="procedure_sequence_map_source_program_digest_mismatch"):
        build_experimental_procedure(
            skill_id="sequence-map-tampered-source",
            task_family_id="sequence-map",
            input_type="sequence_text",
            output_type="sequence_text",
            program=[tampered],
            source_bindings=[{
                "source_id": prefix["skill_id"],
                "source_digest": prefix["skill_digest"],
            }],
            dependency_skill_digests=[prefix["skill_digest"]],
            recurrence_context_id=context,
        )

def test_sequence_map_reports_nested_condition_and_withholds_nonapplicable_answer():
    from sentientos.experimental_procedural_skill import (
        predict_experimental_candidate_with_conditions,
    )

    context = _context("9")
    replace_rule = _validated_skill(
        skill_id="sequence-map-conditional-rule",
        context=context,
        program=[{
            "op": "text_replace_after_token",
            "preceding_token": "before",
            "target_token": "old",
            "replacement": "new",
        }],
        examples=[
            ("before old", "before new"),
            ("before keep", "before keep"),
            ("other old", "other old"),
        ],
    )
    map_candidate = build_experimental_procedure(
        skill_id="sequence-map-conditional-candidate",
        task_family_id="sequence-map-conditional",
        input_type="sequence_text",
        output_type="sequence_text",
        program=[build_sequence_map_text_operation(replace_rule)],
        source_bindings=[{
            "source_id": replace_rule["skill_id"],
            "source_digest": replace_rule["skill_digest"],
        }],
        dependency_skill_digests=[replace_rule["skill_digest"]],
        recurrence_context_id=context,
    )
    map_receipt = validate_experimental_procedure(
        skill=map_candidate,
        acquisition_examples=[{
            "input": ["before old", "before keep"],
            "expected_output": ["before new", "before keep"],
            "recurrence_context_id": context,
        }],
        validation_examples=[
            {"input": ["other old"],
                "expected_output": ["other old"],
                "recurrence_context_id": context},
            {"input": ["before old"],
                "expected_output": ["before new"],
                "recurrence_context_id": context},
        ],
    )
    qualified_map = build_target_validated_procedure_from_skill(
        skill=map_candidate,
        validation_receipt=map_receipt,
        skill_id="sequence-map-conditional-qualified",
    )
    join_candidate = build_experimental_procedure(
        skill_id="sequence-map-conditional-join",
        task_family_id="sequence-map-conditional",
        input_type="sequence_text",
        output_type="text",
        program=[{"op": "sequence_join_whitespace"}],
        source_bindings=[{
            "source_id": "sequence-map-conditional-join-source",
            "source_digest": "sha256:" + "b" * 64,
        }],
        recurrence_context_id=context,
    )
    join_receipt = validate_experimental_procedure(
        skill=join_candidate,
        acquisition_examples=[{
            "input": ["one", "two"],
            "expected_output": "one two",
            "recurrence_context_id": context,
        }],
        validation_examples=[
            {"input": ["three"], "expected_output": "three",
                "recurrence_context_id": context},
            {"input": ["four", "five"], "expected_output": "four five",
                "recurrence_context_id": context},
        ],
    )
    qualified_join = build_target_validated_procedure_from_skill(
        skill=join_candidate,
        validation_receipt=join_receipt,
        skill_id="sequence-map-conditional-join-qualified",
    )
    candidate = compose_experimental_procedures(
        first=qualified_map,
        second=qualified_join,
        candidate_id="sequence-map-conditional-compose",
    )
    applicable = predict_experimental_candidate_with_conditions(
        candidate, ["before old"])
    assert applicable["rule_prediction"] == "before new"
    assert applicable["applicability_status"] == "condition_satisfied"
    assert applicable["condition_observations"][0]["operation_path"] == [0, 0, 0]

    inapplicable = predict_experimental_candidate_with_conditions(
        candidate, ["before current"])
    assert inapplicable["rule_prediction"] == "before current"
    assert inapplicable["applicability_status"] == "condition_not_satisfied"
    assert inapplicable["committed_answer"] is None


def test_learner_sequence_map_search_selects_all_context_bound_sources():
    from sentientos.experimental_learner_composition_search import (
        build_learner_sequence_map_transfer_protocol,
        search_learner_sequence_map_candidates,
        verify_learner_sequence_map_search,
    )

    context_a, context_b, target_context = (
        _context("a"), _context("b"), _context("c"))
    prefix = _validated_skill(
        skill_id="map-search-prefix",
        context=context_a,
        program=[{"op": "text_prefix", "value": "p:"}],
        examples=[("one", "p:one"), ("two", "p:two"), ("three", "p:three")],
    )
    reverse = _validated_skill(
        skill_id="map-search-reverse",
        context=context_b,
        program=[{"op": "text_reverse"}],
        examples=[("abc", "cba"), ("xy", "yx"), ("123", "321")],
    )
    projections = [
        build_learner_procedure_projection(
            qualified_skill=prefix, learner_skill_id="learner-map-prefix"),
        build_learner_procedure_projection(
            qualified_skill=reverse, learner_skill_id="learner-map-reverse"),
    ]
    archive = build_learner_procedure_archive(
        archive_id="learner-sequence-map-search",
        projections=projections,
        source_protocol_digest="sha256:" + "c" * 64,
        source_artifact_digests=[
            prefix["skill_digest"], reverse["skill_digest"]],
    )
    protocols = [
        build_learner_sequence_map_transfer_protocol(
            experiment_id="map-search-prefix-transfer",
            source_projection=projections[0],
            target_recurrence_context_id=target_context),
        build_learner_sequence_map_transfer_protocol(
            experiment_id="map-search-reverse-transfer",
            source_projection=projections[1],
            target_recurrence_context_id=target_context),
    ]
    candidates, receipt = search_learner_sequence_map_candidates(
        archive=archive,
        target_recurrence_context_id=target_context,
        transfer_protocols=protocols,
    )
    verify_learner_sequence_map_search(
        receipt,
        archive=archive,
        candidates=candidates,
        target_recurrence_context_id=target_context,
        transfer_protocols=protocols,
    )
    assert receipt["target_examples_used"] is False
    assert receipt["target_skill_identity_used"] is False
    assert receipt["source_evaluations"] == 2
    tampered_protocol = dict(protocols[0])
    tampered_protocol["target_recurrence_context_id"] = _context("f")
    with pytest.raises(ExperimentalProcedureArchiveError,
            match="learner_map_transfer_protocol_binding_invalid"):
        search_learner_sequence_map_candidates(
            archive=archive,
            target_recurrence_context_id=target_context,
            transfer_protocols=[tampered_protocol, protocols[1]],
        )
    assert {item["source_skill_ids"][0] for item in candidates} == {
        "learner-map-prefix", "learner-map-reverse"}
    assert {
        tuple(execute_experimental_candidate(item, ["red", "blue"]))
        for item in candidates
    } == {
        ("p:red", "p:blue"),
        ("der", "eulb"),
    }

    mapped_prefix = next(item for item in candidates
        if item["source_skill_ids"] == ["learner-map-prefix"])
    map_qualification = validate_experimental_candidate(
        candidate=mapped_prefix,
        acquisition_examples=[{
            "input": ["amber", "violet"],
            "expected_output": ["p:amber", "p:violet"],
            "recurrence_context_id": target_context,
        }],
        validation_examples=[
            {"input": ["copper"],
                "expected_output": ["p:copper"],
                "recurrence_context_id": target_context},
            {"input": ["silver", "gold"],
                "expected_output": ["p:silver", "p:gold"],
                "recurrence_context_id": target_context},
        ],
    )
    qualified_map = build_target_validated_procedure(
        candidate=mapped_prefix,
        validation_receipt=map_qualification,
        skill_id="qualified-map-search-prefix",
    )
    join_candidate = build_experimental_procedure(
        skill_id="map-search-join",
        task_family_id="typed_sequence_map",
        input_type="sequence_text",
        output_type="text",
        program=[{"op": "sequence_join_whitespace"}],
        source_bindings=[{
            "source_id": "map-search-join-source",
            "source_digest": "sha256:" + "e" * 64,
        }],
        recurrence_context_id=target_context,
    )
    join_qualification = validate_experimental_procedure(
        skill=join_candidate,
        acquisition_examples=[{
            "input": ["first", "second"],
            "expected_output": "first second",
            "recurrence_context_id": target_context,
        }],
        validation_examples=[
            {"input": ["third"], "expected_output": "third",
                "recurrence_context_id": target_context},
            {"input": ["fourth", "fifth"],
                "expected_output": "fourth fifth",
                "recurrence_context_id": target_context},
        ],
    )
    qualified_join = build_target_validated_procedure_from_skill(
        skill=join_candidate,
        validation_receipt=join_qualification,
        skill_id="qualified-map-search-join",
    )
    composed = compose_experimental_procedures(
        first=qualified_map,
        second=qualified_join,
        candidate_id="qualified-map-search-prefix-join",
    )
    assert execute_experimental_candidate(
        composed, ["amber", "violet"]) == "p:amber p:violet"

    filtered, filtered_receipt = search_learner_sequence_map_candidates(
        archive=archive,
        target_recurrence_context_id=target_context,
        transfer_protocols=protocols,
        allowed_task_family_ids=[prefix["task_family_id"]],
    )
    assert len(filtered) == 1
    assert filtered_receipt["eligible_source_skill_ids"] == [
        "learner-map-prefix"]


def test_learner_sequence_map_search_skips_sources_without_transfer_protocol():
    from sentientos.experimental_learner_composition_search import (
        search_learner_sequence_map_candidates,
    )

    context = _context("d")
    source = _validated_skill(
        skill_id="map-search-missing-protocol",
        context=context,
        program=[{"op": "text_suffix", "value": ":x"}],
        examples=[("one", "one:x"), ("two", "two:x"), ("three", "three:x")],
    )
    projection = build_learner_procedure_projection(
        qualified_skill=source,
        learner_skill_id="learner-map-missing-protocol",
    )
    archive = build_learner_procedure_archive(
        archive_id="learner-map-missing-protocol",
        projections=[projection],
        source_protocol_digest="sha256:" + "d" * 64,
        source_artifact_digests=[source["skill_digest"]],
    )
    candidates, receipt = search_learner_sequence_map_candidates(
        archive=archive,
        target_recurrence_context_id=_context("e"),
        transfer_protocols=[],
    )
    assert candidates == []
    assert receipt["eligible_source_skill_ids"] == [
        "learner-map-missing-protocol"]
    assert receipt["skipped_missing_protocol_count"] == 1


def test_text_replace_literal_qualifies_and_maps_over_sequence():
    context = _context("f")
    source = build_experimental_procedure(
        skill_id="literal-space-newline",
        task_family_id="literal-replacement",
        input_type="text",
        output_type="text",
        program=[{
            "op": "text_replace_literal",
            "target": " ",
            "replacement": "\n",
        }],
        source_bindings=[{
            "source_id": "independent-label-set",
            "source_digest": "sha256:" + "f" * 64,
        }],
        recurrence_context_id=context,
    )
    receipt = validate_experimental_procedure(
        skill=source,
        acquisition_examples=[{
            "input": "a b c",
            "expected_output": "a\nb\nc",
            "recurrence_context_id": context,
        }],
        validation_examples=[
            {"input": "one two", "expected_output": "one\ntwo",
                "recurrence_context_id": context},
            {"input": "no-separator",
                "expected_output": "no-separator",
                "recurrence_context_id": context},
        ],
    )
    qualified = build_target_validated_procedure_from_skill(
        skill=source,
        validation_receipt=receipt,
        skill_id="literal-space-newline-qualified",
    )
    operation = build_sequence_map_text_operation(qualified)
    mapped = build_experimental_procedure(
        skill_id="literal-space-newline-map",
        task_family_id="literal-replacement-sequence-map",
        input_type="sequence_text",
        output_type="sequence_text",
        program=[operation],
        source_bindings=[{
            "source_id": qualified["skill_id"],
            "source_digest": qualified["skill_digest"],
        }],
        dependency_skill_digests=[qualified["skill_digest"]],
        recurrence_context_id=context,
    )
    assert execute_experimental_procedure(
        mapped, ["a b", "c d"]) == ["a\nb", "c\nd"]
