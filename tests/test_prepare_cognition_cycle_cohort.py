from __future__ import annotations

import functools
import itertools

import pytest
import tools.score_boolean_procedure_cycle_independent as cycle_scorer
from sentientos.experimental_procedural_skill import (
    _execute_program,
    _program_digest,
    build_experimental_procedure,
    build_target_validated_procedure_from_skill,
    build_sequence_map_text_operation,
    validate_experimental_procedure,
)
from sentientos.experimental_procedural_skill_archive import (
    build_experimental_procedure_archive,
)

import tools.search_boolean_procedure_cycle_candidates as runner_candidates
from tools.boolean_procedure_cycle_library import (
    build_cycle_library_candidate_inventory,
)
from tools.prepare_cognition_cycle_cohort import (
    audit_sequence_cycle_minimum_depth,
    audit_sequence_task_prefreeze_identifiability,
    bind_sequence_task_to_verified_procedure_archive,
    cycle_task_profile_digest,
    prepare_cycle_seed_cohort,
    prepare_sequence_cycle_cohort,
    prepare_cognition_cycle_cohort,
    TEXT_PROFILE_CONDITIONAL_MODULO3,
    TEXT_PROFILE_DOUBLE_CONDITIONAL_MODULO3,
    _task,
    verify_cohort_matches_design,
)
from tools.prepare_cognition_cycle_frozen_cohorts import (
    _audit_confirmatory_nonoverlap,
    build_cycle_freeze_record,
)
from tools.score_boolean_procedure_cycle_independent import (
    BooleanProcedureScoreError,
    CYCLE_CONDITIONS,
    PROGRAM_RESPONSE_SCHEMA,
    boolean_procedure_task_digest,
    audit_sequence_candidate_minimum_depth,
    release_boolean_procedure_acquisition_examples,
    audit_text_candidate_minimum_depth,
    score_boolean_procedure_cycle_qualification,
    score_boolean_procedure_cycle_program,
)


pytestmark = pytest.mark.no_legacy_skip


def test_prepared_roster_has_two_matched_tasks_at_each_increasing_depth():
    design_digest = "sha256:" + "a" * 64
    cohort, audit = prepare_cognition_cycle_cohort(
        cycle_design_digest=design_digest)
    assert cohort["conditions"] == list(CYCLE_CONDITIONS)
    assert audit["generation_count"] == 3
    assert audit["unique_task_count"] == 6
    assert audit["matched_task_rosters_verified"] is True
    assert audit["cross_task_input_overlap_count"] == 0
    assert audit["cross_generation_program_reuse_count"] == 0
    assert [row["task_count_per_condition"]
        for row in audit["generation_rows"]] == [2, 2, 2]
    assert [row["minimum_program_depth"]
        for row in audit["generation_rows"]] == [1, 2, 3]
    assert all(row["minimum_candidate_depth_verified"]
        for row in audit["generation_rows"])
    assert "probe_rows" not in str(audit)
    for task in cohort["generations"][0]["tasks_by_condition"][
            CYCLE_CONDITIONS[0]]:
        assert str(task["program"]) not in str(audit)

    for generation in cohort["generations"]:
        for task in generation["tasks_by_condition"][CYCLE_CONDITIONS[0]]:
            score = score_boolean_procedure_cycle_program(task=task,
                response={"schema_version": PROGRAM_RESPONSE_SCHEMA,
                    "task_digest": boolean_procedure_task_digest(task=task),
                    "status": "candidate",
                    "candidate_program": task["program"]})
            assert score["candidate_qualified"] is True
            assert score["heldout_accuracy_numerator"] == score[
                "heldout_accuracy_denominator"]

    verified = verify_cohort_matches_design(cohort=cohort,
        cycle_design_digest=design_digest)
    assert verified["roster_digest"] == audit["roster_digest"]


@pytest.mark.parametrize("depth", [1, 2, 3])
def test_generated_text_target_is_representable_by_actual_search_grammar(depth):
    task = _task(generation=max(1, depth - 1), task_index=0,
        program_depth=depth)
    acquisition = [{"input": row["input"],
        "expected_output": cycle_scorer._reference_answer(task, row["input"])}
        for row in task["probe_rows"] if row["role"] == "acquisition"]
    words = tuple(sorted({word for row in acquisition
        for word in row["input"].split()}))
    target_digest = runner_candidates._digest(task["program"])

    target_candidate = next((program for _, program
        in runner_candidates._candidate_programs(
            words, runner_candidates.DEFAULT_STRATEGY_ORDER)
        if runner_candidates._digest(program) == target_digest), None)

    assert target_candidate is not None
    assert runner_candidates._fits(target_candidate, acquisition,
        candidate_digest=target_digest)


@pytest.mark.parametrize(("profile_id", "depth"), [
    (TEXT_PROFILE_CONDITIONAL_MODULO3, 2),
    (TEXT_PROFILE_DOUBLE_CONDITIONAL_MODULO3, 3),
])
def test_modulo3_profiles_are_searchable_balanced_and_minimum_depth(
        profile_id, depth):
    task = _task(generation=1, task_index=0, program_depth=depth,
        operator_profile_id=profile_id)
    visible = [{"input": row["input"],
        "expected_output": cycle_scorer._reference_answer(task, row["input"])}
        for row in task["probe_rows"]
        if row["role"] in {"acquisition", "qualification"}]
    heldout = [row for row in task["probe_rows"] if row["role"] == "heldout"]
    heldout_answers = [cycle_scorer._reference_answer(task, row["input"])
        for row in heldout]
    words = tuple(sorted({word for row in task["probe_rows"]
        if row["role"] == "acquisition" for word in row["input"].split()}))
    target_digest = runner_candidates._digest(task["program"])
    target_candidate = next((program for _, program
        in runner_candidates._candidate_programs(
            words, runner_candidates.DEFAULT_STRATEGY_ORDER)
        if runner_candidates._digest(program) == target_digest), None)

    assert task["program"][-1]["op"] == "text_length_modulo"
    assert task["program"][-1]["modulus"] == 3
    assert len(heldout_answers) == 8
    assert sum(heldout_answers) == 4
    assert target_candidate == task["program"]
    assert runner_candidates._fits(target_candidate, visible,
        candidate_digest=target_digest)
    assert audit_text_candidate_minimum_depth(task=task)[
        "minimum_depth_verified"] is True


@pytest.mark.parametrize("depth", [2, 3])
def test_generated_composed_text_tasks_reject_actual_one_stage_shortcuts(depth):
    task = _task(generation=max(1, depth - 1), task_index=0,
        program_depth=depth)
    examples = [{"input": row["input"],
        "expected_output": cycle_scorer._reference_answer(task, row["input"])}
        for row in task["probe_rows"]
        if row["role"] in {"acquisition", "qualification"}]
    acquisition_words = tuple(sorted({word for row in task["probe_rows"]
        if row["role"] == "acquisition" for word in row["input"].split()}))

    assert len({len(row["input"]) for row in examples}) == 1
    for _, program in runner_candidates._candidate_programs(
            acquisition_words, runner_candidates.DEFAULT_STRATEGY_ORDER):
        if len(program) != 1:
            continue
        digest = runner_candidates._digest(program)
        assert not runner_candidates._fits(program, examples,
            candidate_digest=digest)


@pytest.mark.parametrize("depth", [1, 2, 3])
def test_generated_text_heldout_probes_balance_and_partition_candidates(depth):
    task = _task(generation=max(1, depth - 1), task_index=0,
        program_depth=depth)
    visible = [row for row in task["probe_rows"]
        if row["role"] in {"acquisition", "qualification"}]
    heldout = [row for row in task["probe_rows"]
        if row["role"] == "heldout"]
    assert len(heldout) == 8
    heldout_answers = tuple(cycle_scorer._reference_answer(
        task, row["input"]) for row in heldout)
    assert heldout_answers.count(False) == 4
    assert heldout_answers.count(True) == 4
    if depth > 1:
        assert len({len(row["input"]) for row in heldout}) == 1
    visible_orders = {tuple(row["input"].split()) for row in visible}
    assert all(tuple(row["input"].split()) not in visible_orders
        for row in heldout)

    acquisition = [{"input": row["input"],
        "expected_output": cycle_scorer._reference_answer(task, row["input"])}
        for row in task["probe_rows"] if row["role"] == "acquisition"]
    words = tuple(sorted({word for row in acquisition
        for word in row["input"].split()}))
    target_digest = runner_candidates._digest(task["program"])
    visible_fit_predictions = set()
    target_found = False
    target_match_count = 0
    candidate_count = 0
    candidate_digests = set()
    visible_examples = [{"input": row["input"],
        "expected_output": cycle_scorer._reference_answer(task, row["input"])}
        for row in visible]
    for _, program in runner_candidates._candidate_programs(
            words, runner_candidates.DEFAULT_STRATEGY_ORDER):
        digest = runner_candidates._digest(program)
        if digest in candidate_digests:
            continue
        candidate_digests.add(digest)
        if not runner_candidates._fits(program, visible_examples,
                candidate_digest=digest):
            continue
        candidate_count += 1
        predictions = tuple(
            functools.reduce(
                lambda value, operation: runner_candidates._apply(
                    value, operation), program, row["input"])
            for row in heldout)
        visible_fit_predictions.add(predictions)
        if digest == target_digest:
            target_found = True
        if predictions == heldout_answers:
            target_match_count += 1

    assert target_found
    assert len(visible_fit_predictions) > 1
    assert target_match_count < candidate_count


def test_prepared_roster_binds_novel_related_profile_schedule():
    design_digest = "sha256:" + "d" * 64
    schedule = [
        [TEXT_PROFILE_CONDITIONAL_MODULO3] * 2,
        [TEXT_PROFILE_DOUBLE_CONDITIONAL_MODULO3] * 2,
        [TEXT_PROFILE_DOUBLE_CONDITIONAL_MODULO3] * 2,
    ]
    cohort, audit = prepare_cognition_cycle_cohort(
        cycle_design_digest=design_digest,
        target_profile_ids_by_generation=schedule)

    assert cohort["target_profile_ids_by_generation"] == schedule
    assert cohort["target_depths_by_generation"] == [[2, 2], [3, 3], [3, 3]]
    assert [row["minimum_program_depth"] for row in
        audit["generation_rows"]] == [2, 3, 3]
    assert all(row["minimum_candidate_depth_verified"]
        for row in audit["generation_rows"])
    assert verify_cohort_matches_design(cohort=cohort,
        cycle_design_digest=design_digest)["roster_digest"] == (
            audit["roster_digest"])

    with pytest.raises(BooleanProcedureScoreError,
            match="boolean_cycle_profile_depth_schedule_conflict"):
        prepare_cognition_cycle_cohort(
            cycle_design_digest=design_digest,
            target_depths_by_generation=[2, 3, 3],
            target_profile_ids_by_generation=schedule)

    invalid_profile_schedule = [[[] for _ in range(2)] for _ in range(3)]
    with pytest.raises(BooleanProcedureScoreError,
            match="boolean_cycle_target_profile_schedule_invalid"):
        prepare_cognition_cycle_cohort(
            cycle_design_digest=design_digest,
            target_profile_ids_by_generation=invalid_profile_schedule)
    invalid_roster = dict(cohort)
    invalid_roster["target_profile_ids_by_generation"] = invalid_profile_schedule
    with pytest.raises(BooleanProcedureScoreError,
            match="boolean_cycle_roster_invalid"):
        cycle_scorer.audit_boolean_procedure_cycle_roster(
            cohort=invalid_roster)


def test_prepared_roster_binds_a_same_depth_schedule():
    design_digest = "sha256:" + "b" * 64
    cohort, audit = prepare_cognition_cycle_cohort(
        cycle_design_digest=design_digest,
        target_depths_by_generation=[2, 2, 2])
    assert cohort["target_depths_by_generation"] == [2, 2, 2]
    assert [row["minimum_program_depth"]
        for row in audit["generation_rows"]] == [2, 2, 2]
    assert all(row["minimum_candidate_depth_verified"]
        for row in audit["generation_rows"])
    assert verify_cohort_matches_design(cohort=cohort,
        cycle_design_digest=design_digest)["roster_digest"] == (
            audit["roster_digest"])

    for schedule in ([2, 2], [1, 2, 4], [True, 2, 2]):
        with pytest.raises(BooleanProcedureScoreError,
                match="boolean_cycle_target_depth_schedule_invalid"):
            prepare_cognition_cycle_cohort(
                cycle_design_digest=design_digest,
                target_depths_by_generation=schedule)


def test_prepared_roster_binds_per_task_depths_within_each_generation():
    design_digest = "sha256:" + "c" * 64
    schedule = [[1, 1, 2, 2, 3, 3] for _ in range(3)]
    cohort, audit = prepare_cognition_cycle_cohort(
        cycle_design_digest=design_digest, target_tasks_per_generation=6,
        target_depths_by_generation=schedule)

    assert cohort["target_depths_by_generation"] == schedule
    assert [row["task_depth_counts"] for row in audit["generation_rows"]] == [
        [{"depth": 1, "count": 2}, {"depth": 2, "count": 2},
            {"depth": 3, "count": 2}]] * 3
    assert all(row["minimum_candidate_depth_verified"]
        for row in audit["generation_rows"])
    assert verify_cohort_matches_design(cohort=cohort,
        cycle_design_digest=design_digest)["roster_digest"] == (
            audit["roster_digest"])

    tampered_schedule = [[*row] for row in schedule]
    tampered_schedule[0][0] = 2
    with pytest.raises(BooleanProcedureScoreError,
            match="boolean_cycle_roster_depth_schedule_mismatch"):
        cycle_scorer.audit_boolean_procedure_cycle_roster(cohort={
            **cohort, "target_depths_by_generation": tampered_schedule})

    for invalid in (
            [[1, 1, 2, 2, 3] for _ in range(3)],
            [[1, 1, 2, 2, 3, 4] for _ in range(3)],
            [[1, 1, 2, 2, 3, 3], [1, 1, 2, 2, 3, 3]]):
        with pytest.raises(BooleanProcedureScoreError,
                match="boolean_cycle_target_depth_schedule_invalid"):
            prepare_cognition_cycle_cohort(
                cycle_design_digest=design_digest,
                target_tasks_per_generation=6,
                target_depths_by_generation=invalid)


def test_custodian_binds_map_task_only_to_qualified_archive_source():
    context = "ctx_" + "f" * 64
    source = build_experimental_procedure(
        skill_id="source-suffix", task_family_id="source-text-transform",
        input_type="text", output_type="text",
        program=[{"op": "text_suffix", "value": "!"}],
        source_bindings=[{"source_id": "source-example",
            "source_digest": "sha256:" + "e" * 64}],
        recurrence_context_id=context)
    receipt = validate_experimental_procedure(skill=source,
        acquisition_examples=[{"input": "alpha", "expected_output": "alpha!",
            "recurrence_context_id": context}],
        validation_examples=[
            {"input": "beta", "expected_output": "beta!",
                "recurrence_context_id": context},
            {"input": "gamma", "expected_output": "gamma!",
                "recurrence_context_id": context},
        ])
    qualified = build_target_validated_procedure_from_skill(skill=source,
        validation_receipt=receipt, skill_id="source-suffix-qualified")
    alternate_context = "ctx_" + "9" * 64
    alternate_source = build_experimental_procedure(
        skill_id="source-alternate", task_family_id="source-text-transform",
        input_type="text", output_type="text",
        program=[{"op": "text_suffix", "value": "?"}],
        source_bindings=[{"source_id": "alternate-source",
            "source_digest": "sha256:" + "c" * 64}],
        recurrence_context_id=alternate_context)
    alternate_receipt = validate_experimental_procedure(
        skill=alternate_source,
        acquisition_examples=[{"input": "alpha", "expected_output": "alpha?",
            "recurrence_context_id": alternate_context}],
        validation_examples=[
            {"input": "beta", "expected_output": "beta?",
                "recurrence_context_id": alternate_context},
            {"input": "gamma", "expected_output": "gamma?",
                "recurrence_context_id": alternate_context},
        ])
    alternate_qualified = build_target_validated_procedure_from_skill(
        skill=alternate_source, validation_receipt=alternate_receipt,
        skill_id="source-alternate-qualified")
    archive = build_experimental_procedure_archive(
        archive_id="typed-sequence-source-archive",
        procedures=[qualified, alternate_qualified],
        source_protocol_digest="sha256:" + "d" * 64)
    map_operation = build_sequence_map_text_operation(qualified)
    task = {
        "schema_version": "sentientos.boolean_procedure_cycle_task:v1",
        "task_id": "map-source-binding-task",
        "task_family_id": "sequence-map-target-family",
        "input_type": "sequence_text",
        "program": [map_operation,
            {"op": "sequence_contains_literal", "value": "!"}],
        "recurrence_context_id": "ctx_" + "a" * 64,
        "recurrence_context_status": "stable",
        "custody_nonce": "b" * 64,
        "probe_rows": [
            {"probe_id": "a", "role": "acquisition", "input": ["alpha"]},
            {"probe_id": "q", "role": "qualification", "input": ["beta"]},
            {"probe_id": "h", "role": "heldout", "input": ["gamma"]},
        ],
    }
    bound = bind_sequence_task_to_verified_procedure_archive(
        task=task, archive=archive,
        eligible_source_skill_ids=sorted([
            qualified["skill_id"], alternate_qualified["skill_id"]]))
    assert bound["schema_version"] == "sentientos.boolean_procedure_cycle_task:v2"
    assert bound["source_procedure_archive_digest"] == archive["archive_digest"]
    assert bound["source_skill_digests"] == sorted([
        qualified["skill_digest"], alternate_qualified["skill_digest"]])
    task_digest = boolean_procedure_task_digest(task=bound)
    release = release_boolean_procedure_acquisition_examples(task=bound)
    assert release["task_digest"] == task_digest
    assert release["examples"] == [{"probe_id": "a", "input": ["alpha"],
        "expected_output": True}]
    response = {"schema_version": PROGRAM_RESPONSE_SCHEMA,
        "task_digest": task_digest, "status": "candidate",
        "candidate_program": bound["program"]}
    qualification = score_boolean_procedure_cycle_qualification(
        task=bound, response=response)
    assert qualification["candidate_qualified"] is True
    assert qualification["heldout_evaluated"] is False

    alternate_map = build_sequence_map_text_operation(alternate_qualified)
    alternate_response = {**response, "candidate_program": [alternate_map,
        {"op": "sequence_contains_literal", "value": "!"}]}
    alternate_score = score_boolean_procedure_cycle_qualification(
        task=bound, response=alternate_response)
    assert alternate_score["candidate_qualified"] is False
    assert alternate_score["outcomes_by_role"]["acquisition"]["wrong"] == 1

    tampered = {**task, "program": [dict(map_operation,
        source_skill_digest="sha256:" + "c" * 64), task["program"][1]]}
    with pytest.raises(BooleanProcedureScoreError,
            match="boolean_cycle_source_operation_archive_mismatch"):
        bind_sequence_task_to_verified_procedure_archive(
            task=tampered, archive=archive,
            eligible_source_skill_ids=sorted([
                qualified["skill_id"], alternate_qualified["skill_id"]]))


def test_sequence_prefreeze_audit_requires_one_full_roster_candidate(
        monkeypatch):
    import tools.prepare_cognition_cycle_cohort as cohort_module

    original_candidates = cohort_module._sequence_candidate_programs
    candidate_words = set()
    candidate_roles = set()

    def capture_acquisition_vocabulary(**kwargs):
        candidate_words.update(kwargs["words"])
        candidate_roles.update(row["role"] for row in kwargs["examples"])
        yield from original_candidates(**kwargs)

    monkeypatch.setattr(cohort_module, "_sequence_candidate_programs",
        capture_acquisition_vocabulary)
    task = {
        "schema_version": "sentientos.boolean_procedure_cycle_task:v2",
        "task_id": "sequence-prefreeze-unique-task",
        "task_family_id": "sequence-prefreeze-unique-family",
        "input_type": "sequence_text",
        "program": [{"op": "sequence_join_whitespace"},
            {"op": "text_contains_literal", "value": "alpha beta"}],
        "source_procedure_archive_digest": "sha256:" + "d" * 64,
        "source_skill_digests": [],
        "recurrence_context_id": "ctx_" + "a" * 64,
        "recurrence_context_status": "stable",
        "custody_nonce": "b" * 64,
        "probe_rows": [
            {"probe_id": "a1", "role": "acquisition",
                "input": ["tail alpha beta"]},
            {"probe_id": "a2", "role": "acquisition",
                "input": ["x alpha beta tail"]},
            {"probe_id": "a3", "role": "acquisition",
                "input": ["alpha tail beta"]},
            {"probe_id": "a4", "role": "acquisition",
                "input": ["beta alpha"]},
            {"probe_id": "q1", "role": "qualification",
                "input": ["beta alpha tail"]},
            {"probe_id": "h1", "role": "heldout",
                "input": ["x alpha beta tail pad"]},
        ],
    }
    audit = audit_sequence_task_prefreeze_identifiability(task=task)
    assert audit["prefreeze_status"] == "search_exhausted"
    assert audit["target_program_is_unique_in_declared_grammar"] is True
    assert audit["full_roster_fitting_candidate_count"] == 1
    assert audit["target_program_digest_match_count"] == 1
    assert audit["qualification_answer_count_evaluated"] == 1
    assert audit["heldout_answer_count_evaluated"] == 1
    assert audit["answer_values_recorded"] is False
    assert "pad" not in candidate_words
    assert candidate_roles == {"acquisition"}


def test_sequence_cohort_preparation_builds_three_recursive_cost_generations(
        monkeypatch):
    def qualify(*, skill_id: str, context_char: str,
            program: list[dict], examples: list[tuple[str, str]]):
        context = "ctx_" + context_char * 64
        skill = build_experimental_procedure(
            skill_id=skill_id, task_family_id="independent-source-family",
            input_type="text", output_type="text", program=program,
            source_bindings=[{"source_id": "source-" + skill_id,
                "source_digest": "sha256:" + context_char * 64}],
            recurrence_context_id=context)
        acquisition = [{"input": source, "expected_output": output,
            "recurrence_context_id": context}
            for source, output in examples[:1]]
        validation = [{"input": source, "expected_output": output,
            "recurrence_context_id": context}
            for source, output in examples[1:]]
        receipt = validate_experimental_procedure(skill=skill,
            acquisition_examples=acquisition, validation_examples=validation)
        return build_target_validated_procedure_from_skill(skill=skill,
            validation_receipt=receipt, skill_id=skill_id + "-qualified")

    single = qualify(skill_id="source-single", context_char="f",
        program=[{"op": "text_replace_after_token",
            "preceding_token": "prior", "target_token": "alpha",
            "replacement": "xray"}],
        examples=[("prior alpha", "prior xray"),
            ("prior  alpha", "prior  xray"),
            ("prior tail alpha", "prior tail alpha")])
    single_alternate = qualify(skill_id="source-single-alternate",
        context_char="7", program=[{"op": "text_replace_after_token",
            "preceding_token": "outside", "target_token": "theta",
            "replacement": "amber"}],
        examples=[("outside theta", "outside amber"),
            ("outside  theta", "outside  amber"),
            ("outside filler theta", "outside filler theta")])
    additional_singles = [qualify(skill_id=f"source-single-{index}",
        context_char=str(index), program=[{"op": "text_replace_after_token",
            "preceding_token": f"lead{index}",
            "target_token": f"word{index}",
            "replacement": f"mark{index}"}],
        examples=[(f"lead{index} word{index}", f"lead{index} mark{index}"),
            (f"lead{index}  word{index}", f"lead{index}  mark{index}"),
            (f"lead{index} filler word{index}",
                f"lead{index} filler word{index}")])
        for index in range(1, 5)]
    double = qualify(skill_id="source-double", context_char="9",
        program=[{"op": "text_replace_after_token",
            "preceding_token": "before", "target_token": "beta",
            "replacement": "cobalt"},
            {"op": "text_suffix", "value": "signal"}],
        examples=[("before beta", "before cobaltsignal"),
            ("before  beta", "before  cobaltsignal"),
            ("before tail beta", "before tail betasignal")])
    double_conditional = qualify(skill_id="source-double-conditional",
        context_char="8",
        program=[{"op": "text_replace_after_token",
            "preceding_token": "earlier", "target_token": "delta",
            "replacement": "next"},
            {"op": "text_replace_after_token",
                "preceding_token": "next", "target_token": "gamma",
                "replacement": "indigo"}],
        examples=[("earlier delta gamma", "earlier next indigo"),
            ("earlier  delta  gamma", "earlier  next  indigo"),
            ("earlier filler delta gamma", "earlier filler delta gamma")])
    additional_doubles = [qualify(skill_id=f"source-double-{index}",
        context_char=str(index + 1), program=[
            {"op": "text_replace_after_token",
                "preceding_token": f"head{index}",
                "target_token": f"token{index}",
                "replacement": f"link{index}"},
            {"op": "text_replace_after_token",
                "preceding_token": f"link{index}",
                "target_token": f"finish{index}",
                "replacement": f"done{index}"}],
        examples=[(f"head{index} token{index} finish{index}",
                f"head{index} link{index} done{index}"),
            (f"head{index}  token{index}  finish{index}",
                f"head{index}  link{index}  done{index}"),
            (f"head{index} filler token{index} finish{index}",
                f"head{index} filler token{index} finish{index}")])
        for index in range(1, 5)]
    archive = build_experimental_procedure_archive(
        archive_id="sequence-cycle-source-fixture",
        procedures=[single, double, double_conditional],
        source_protocol_digest="sha256:" + "d" * 64)
    balanced_archive = build_experimental_procedure_archive(
        archive_id="sequence-cycle-balanced-source-fixture",
        procedures=[single, single_alternate, *additional_singles, double,
            double_conditional, *additional_doubles],
        source_protocol_digest="sha256:" + "e" * 64)

    cohort, audit = prepare_sequence_cycle_cohort(
        cycle_design_digest="sha256:" + "a" * 64,
        source_archive=archive)
    assert [row["minimum_program_depth"]
        for row in audit["roster_audit"]["generation_rows"]] == [2, 3, 4]
    for invalid_count in (3, 2.0, True):
        with pytest.raises(BooleanProcedureScoreError,
                match="boolean_cycle_sequence_task_count_invalid"):
            prepare_sequence_cycle_cohort(
                cycle_design_digest="sha256:" + "a" * 64,
                source_archive=archive,
                target_tasks_per_generation=invalid_count)

    balanced_cohort, balanced_audit = prepare_sequence_cycle_cohort(
        cycle_design_digest="sha256:" + "c" * 64,
        source_archive=balanced_archive,
        target_tasks_per_generation=6)
    assert balanced_cohort["target_tasks_per_generation"] == 6
    assert balanced_audit["roster_audit"]["unique_task_count"] == 18
    assert [(row["minimum_program_depth"], row["maximum_program_depth"])
        for row in balanced_audit["roster_audit"]["generation_rows"]] == [
            (2, 4), (2, 4), (2, 4)]
    with pytest.raises(BooleanProcedureScoreError,
            match="boolean_cycle_roster_difficulty_not_increasing"):
        cycle_scorer.audit_boolean_procedure_cycle_roster(
            cohort=balanced_cohort)
    frozen_depth_audit = audit_sequence_cycle_minimum_depth(
        cohort=balanced_cohort, source_archive=balanced_archive)
    assert frozen_depth_audit["generation_depth_verified"] is True
    assert len(frozen_depth_audit["task_certificates"]) == 18
    seed_cohort, _ = prepare_cycle_seed_cohort(
        seed_design_digest="sha256:" + "f" * 64,
        target_cohort=balanced_cohort)
    certificate_map = {row["task_digest"]: row["certificate"]
        for row in frozen_depth_audit["task_certificates"]}
    separation = _audit_confirmatory_nonoverlap(source_seed_cohort=None,
        seed_cohort=seed_cohort, cohort=balanced_cohort,
        sequence_minimum_depth_certificates=certificate_map)
    assert separation["cross_stage_task_overlap_count"] == 0
    freeze = build_cycle_freeze_record(cohort=balanced_cohort,
        seed_cohort=seed_cohort,
        protocol_digest="sha256:" + "1" * 64,
        signing_key_id="cycle-oracle-test",
        source_archive_digest=balanced_archive["archive_digest"],
        source_close_digest=None,
        external_source_evidence_digest="sha256:" + "2" * 64,
        source_archive=balanced_archive)
    assert freeze["sequence_depth_audit"]["generation_depth_verified"] is True
    for generation in balanced_cohort["generations"]:
        tasks = generation["tasks_by_condition"][CYCLE_CONDITIONS[0]]
        assert len(tasks) == 6
        certificates_by_digest = {
            item["task_digest"]: item["independent_minimum_depth_certificate"]
            for item in balanced_audit["task_prefreeze_audits"]}
        depths = [certificates_by_digest[
            cycle_scorer.boolean_procedure_task_digest(task=task)][
                "minimum_candidate_depth"] for task in tasks]
        assert sorted(depths) == [2, 2, 3, 3, 4, 4]
        assert len({cycle_scorer._digest({"input_type": task["input_type"],
            "program": task["program"]}) for task in tasks}) == 6
        assert all(cycle_scorer.boolean_procedure_task_digest(task=task)
            in certificates_by_digest for task in tasks)

    assert cohort["target_tasks_per_generation"] == 2
    assert audit["source_procedure_archive_digest"] == archive["archive_digest"]
    assert audit["schema_version"] == (
        "sentientos.sequence_cycle_prefreeze_cohort_audit:v2")
    assert len(audit["task_prefreeze_audits"]) == 6
    assert all(item["schema_version"] == (
        "sentientos.sequence_task_prefreeze_identifiability:v2")
        for item in audit["task_prefreeze_audits"])
    assert all(item["target_program_is_unique_in_declared_grammar"]
        for item in audit["task_prefreeze_audits"])
    assert all(item["minimum_candidate_depth_verified"]
        and item["target_program_is_minimum_depth_candidate"]
        and item["minimum_candidate_depth"] == item["target_program_depth"]
        and item["visible_probe_count"] == (
            item["acquisition_answer_count_evaluated"]
            + item["qualification_answer_count_evaluated"])
        and item["visible_probe_count"] < item["full_roster_probe_count"]
        for item in audit["task_prefreeze_audits"])
    assert all(row["minimum_candidate_depth_verified"]
        and row["candidate_grammar_id"]
            == "sentientos.boolean_procedure_candidate_search:typed-sequence-v1"
        for row in audit["roster_audit"]["generation_rows"])
    certificates = [item["independent_minimum_depth_certificate"]
        for item in audit["task_prefreeze_audits"]]
    assert all(certificate["minimum_depth_verified"]
        and certificate["target_program_is_minimum_depth_candidate"]
        and certificate["minimum_candidate_depth"]
            == certificate["target_program_depth"]
        and certificate["heldout_answers_accessed"] is False
        for certificate in certificates)
    inventory = build_cycle_library_candidate_inventory(archive=archive,
        expected_archive_digest=archive["archive_digest"],
        input_type="text", output_type="text")
    sequence_tasks = [task for generation in cohort["generations"]
        for task in generation["tasks_by_condition"][CYCLE_CONDITIONS[0]]]
    assert cycle_scorer.MAX_SEQUENCE_CANDIDATE_PROGRAMS == 8_192
    over_old_bound = {**certificates[-1], "candidate_count": 4_161}
    over_old_bound["certificate_digest"] = cycle_scorer._digest({
        key: value for key, value in over_old_bound.items()
        if key != "certificate_digest"})
    assert cycle_scorer._sequence_depth_certificate_matches(
        task=sequence_tasks[-1], certificate=over_old_bound)
    monkeypatch.setattr(runner_candidates, "_sequence_candidate_programs",
        lambda **_: pytest.fail("independent verifier called runner generator"))
    heldout_inputs = {tuple(row["input"]) for task in sequence_tasks
        for row in task["probe_rows"] if row["role"] == "heldout"}
    original_reference_answer = cycle_scorer._reference_answer
    def visible_only_reference(task, value):
        if isinstance(value, list) and tuple(value) in heldout_inputs:
            pytest.fail("minimum-depth verifier evaluated a held-out label")
        return original_reference_answer(task, value)
    monkeypatch.setattr(cycle_scorer, "_reference_answer",
        visible_only_reference)
    replayed_certificate = audit_sequence_candidate_minimum_depth(
        task=sequence_tasks[-1], library_inventory=inventory)
    assert replayed_certificate["certificate_digest"] == certificates[-1][
        "certificate_digest"]
    bounded_certificate = audit_sequence_candidate_minimum_depth(
        task=sequence_tasks[-1], library_inventory=inventory,
        max_candidates=1)
    assert bounded_certificate["search_status"] == "candidate_count_bound_exceeded"
    assert bounded_certificate["minimum_depth_verified"] is False
    assert [row["minimum_program_depth"] for row in audit[
        "roster_audit"]["generation_rows"]] == [2, 3, 4]
    generation_two_program_shapes = {
        tuple(operation["op"] for operation in task["program"][0]["program"])
        for task in cohort["generations"][2]["tasks_by_condition"][
            CYCLE_CONDITIONS[0]]}
    assert generation_two_program_shapes == {
        ("text_replace_after_token", "text_suffix"),
        ("text_replace_after_token", "text_replace_after_token")}

    conditional_only_archive = build_experimental_procedure_archive(
        archive_id="sequence-cycle-conditional-source-fixture",
        procedures=[single, double_conditional],
        source_protocol_digest="sha256:" + "e" * 64)
    conditional_cohort, conditional_audit = prepare_sequence_cycle_cohort(
        cycle_design_digest="sha256:" + "b" * 64,
        source_archive=conditional_only_archive)
    assert all(item["target_program_is_unique_in_declared_grammar"]
        for item in conditional_audit["task_prefreeze_audits"])
    assert all(item["minimum_candidate_depth_verified"]
        and item["target_program_is_minimum_depth_candidate"]
        for item in conditional_audit["task_prefreeze_audits"])
    assert all(tuple(operation["op"]
            for operation in task["program"][0]["program"])
        == ("text_replace_after_token", "text_replace_after_token")
        for task in conditional_cohort["generations"][2]["tasks_by_condition"][
            CYCLE_CONDITIONS[0]])
    generation_one_task = cohort["generations"][1]["tasks_by_condition"][
        CYCLE_CONDITIONS[0]][0]
    generation_two_task = cohort["generations"][2]["tasks_by_condition"][
        CYCLE_CONDITIONS[0]][0]
    assert cycle_task_profile_digest(task=generation_one_task) != (
        cycle_task_profile_digest(task=generation_two_task))

    target_tasks = [task for generation in cohort["generations"]
        for task in generation["tasks_by_condition"][CYCLE_CONDITIONS[0]]]
    assert all({_execute_program(row["input"], task["program"],
            "sequence_text", "boolean") for row in task["probe_rows"]}
        == {False, True} for task in target_tasks)
    for task in target_tasks:
        mapped = task["program"][0]
        if (mapped.get("op") != "sequence_map_text"
                or len(mapped.get("program", [])) != 2
                or mapped["program"][1].get("op")
                    != "text_replace_after_token"):
            continue
        source_program = mapped["program"]
        positive_inputs = [row["input"] for row in task["probe_rows"]
            if _execute_program(row["input"], task["program"],
                "sequence_text", "boolean")]
        first, second = source_program
        assert first["replacement"] == second["preceding_token"]
        assert any(any(
            f"{first['preceding_token']} {first['target_token']} "
                f"{second['target_token']}" in element
            for element in input_value) for input_value in positive_inputs)
        for operation in source_program:
            one_operation = [{**mapped, "program": [operation],
                    "source_program_digest": _program_digest([operation])},
                task["program"][1]]
            assert not any(_execute_program(input_value, one_operation,
                "sequence_text", "boolean") for input_value in positive_inputs)
    constants = set()
    terminal_literals = set()
    for task in target_tasks:
        for operation in task["program"]:
            if operation.get("op") == "sequence_map_text":
                operations = operation["program"]
            else:
                operations = [operation]
            for nested in operations:
                for field in ("value", "preceding_token", "target_token",
                        "replacement"):
                    value = nested.get(field)
                    if isinstance(value, str) and value:
                        constants.add(value)
                        constants.update(value.split())
            final = task["program"][-1]
            if final.get("op") in {
                    "sequence_contains_literal",
                    "sequence_first_contains_literal",
                    "sequence_last_contains_literal"}:
                terminal_literals.add(final["value"])

    items = set(constants)
    items.update(left + " " + right
        for left, right in itertools.product(constants, repeat=2))
    items.update(("prior  alpha", "prior\talpha", "earlier  delta",
        "earlier\tdelta", "next  gamma", "next\tgamma"))
    domain = [list(value) for value in sorted({tuple(row)
        for task in target_tasks for row in task["probe_rows"]})]
    domain.extend([list(row) for size in range(3)
        for row in itertools.product(sorted(items), repeat=size)])

    def behavior(program):
        return tuple(_execute_program(value, program, "sequence_text",
            "boolean") for value in domain)

    target_vectors = [behavior(task["program"]) for task in target_tasks]
    assert len(set(target_vectors)) == len(target_vectors)
    assert all(any(vector) and not all(vector) for vector in target_vectors)
    historical_programs = [
        [{"op": operation, "value": literal}]
        for operation in ("sequence_contains_literal",
            "sequence_first_contains_literal",
            "sequence_last_contains_literal")
        for literal in terminal_literals]
    historical_programs.extend([[
        {"op": "sequence_length_parity", "parity": parity}]
        for parity in (0, 1)])
    historical_vectors = {behavior(program) for program in historical_programs}
    assert not any(vector in historical_vectors for vector in target_vectors)


def test_prepared_roster_binds_a_larger_generation_count():
    design_digest = "sha256:" + "e" * 64
    cohort, audit = prepare_cognition_cycle_cohort(
        cycle_design_digest=design_digest,
        target_tasks_per_generation=6)

    assert cohort["target_tasks_per_generation"] == 6
    assert audit["unique_task_count"] == 18
    assert [row["task_count_per_condition"]
        for row in audit["generation_rows"]] == [6, 6, 6]
    assert audit["matched_task_rosters_verified"] is True
    assert verify_cohort_matches_design(cohort=cohort,
        cycle_design_digest=design_digest)["unique_task_count"] == 18


@pytest.mark.parametrize("target_count", [1, 135, True, 2.0])
def test_prepared_roster_rejects_unbounded_or_non_integer_task_count(
        target_count):
    with pytest.raises(BooleanProcedureScoreError,
            match="boolean_cycle_target_task_count_invalid"):
        prepare_cognition_cycle_cohort(
            cycle_design_digest="sha256:" + "e" * 64,
            target_tasks_per_generation=target_count)


def test_candidate_depth_audit_rejects_a_finite_roster_shortcut():
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "d" * 64)
    task = cohort["generations"][1]["tasks_by_condition"][
        CYCLE_CONDITIONS[0]][0]
    task["program"] = [{"op": "text_reverse"},
        {"op": "text_contains_literal", "value": "abc"}]
    values = {
        "acquisition": ("cba yes", "abc no", "cba sample"),
        "qualification": ("cba check", "abc check"),
        "heldout": ("cba held0", "cba held1", "cba held2", "cba held3",
            "abc held4", "abc held5", "abc held6", "abc held7"),
    }
    offsets = {"acquisition": 0, "qualification": 0, "heldout": 0}
    for row in task["probe_rows"]:
        role = row["role"]
        row["input"] = values[role][offsets[role]]
        offsets[role] += 1
    # Reverse + contains(abc) has the direct one-stage equivalent contains(cba).
    certificate = audit_text_candidate_minimum_depth(task=task)
    assert certificate["minimum_depth_verified"] is False


def test_prepared_roster_fails_closed_when_frozen_design_binding_changes():
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "b" * 64)
    with pytest.raises(BooleanProcedureScoreError,
            match="boolean_cycle_design_binding_mismatch"):
        verify_cohort_matches_design(cohort=cohort,
            cycle_design_digest="sha256:" + "c" * 64)
