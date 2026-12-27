from __future__ import annotations

import pytest

from tools.search_boolean_procedure_cycle_candidates import (
    ACQUISITION_SCHEMA,
    _digest,
    _fits,
    as_program_response,
)
from tools.score_boolean_procedure_cycle_independent import (
    PROGRAM_RESPONSE_SCHEMA,
    release_boolean_procedure_acquisition_examples,
    score_boolean_procedure_cycle_qualification,
)
from tools.stitch_procedure_template import (
    StitchProcedureTemplateError,
    build_text_rewrite_template,
    instantiate_text_rewrite_grid,
    instantiate_text_rewrite_template,
    propose_text_stitch_template_candidate,
    summarize_text_rewrite_instance,
    verify_text_rewrite_instance,
    verify_text_rewrite_template,
)


pytestmark = pytest.mark.no_legacy_skip


def _template():
    return build_text_rewrite_template(
        source_archive_digest="sha256:" + "a" * 64,
        abstract_program=[{"op": "text_replace_after_token",
            "preceding_token": {"slot": 0},
            "target_token": "target",
            "replacement": {"slot": 1}}],
        source_use_count=3,
        stitch_version="0.1.29")


def _release():
    semantic = {
        "schema_version": ACQUISITION_SCHEMA,
        "task_digest": "sha256:" + "c" * 64,
        "examples": [
            {"probe_id": "a", "input": ["before", "target"],
                "expected_output": True},
            {"probe_id": "b", "input": ["before", "other"],
                "expected_output": False},
        ],
        "qualification_answers_released": False,
        "heldout_answers_released": False,
        "authority": False,
    }
    return {**semantic, "release_digest": _digest(semantic)}


def _text_release():
    semantic = {
        "schema_version": ACQUISITION_SCHEMA,
        "task_digest": "sha256:" + "c" * 64,
        "examples": [
            {"probe_id": "a", "input": "before target",
                "expected_output": True},
            {"probe_id": "b", "input": "x before zz",
                "expected_output": False},
        ],
        "qualification_answers_released": False,
        "heldout_answers_released": False,
        "authority": False,
    }
    return {**semantic, "release_digest": _digest(semantic)}


def _sequence_release():
    semantic = {
        "schema_version": ACQUISITION_SCHEMA,
        "task_digest": "sha256:" + "d" * 64,
        "examples": [
            {"probe_id": "a", "input": ["before target"],
                "expected_output": True},
            {"probe_id": "b", "input": ["before other"],
                "expected_output": False},
        ],
        "qualification_answers_released": False,
        "heldout_answers_released": False,
        "authority": False,
    }
    return {**semantic, "release_digest": _digest(semantic)}


def _task():
    return {
        "schema_version": "sentientos.boolean_procedure_cycle_task:v1",
        "task_id": "stitch-template-fixture",
        "task_family_id": "stitch-template-fixture-family",
        "input_type": "text",
        "program": [
            {"op": "text_replace_after_token",
                "preceding_token": "before", "target_token": "target",
                "replacement": "x"},
            {"op": "text_length_parity", "parity": 0},
        ],
        "recurrence_context_id": "ctx_" + "e" * 64,
        "recurrence_context_status": "stable",
        "custody_nonce": "f" * 64,
        "probe_rows": [
            {"probe_id": "acq-1", "role": "acquisition",
                "input": "before target x"},
            {"probe_id": "acq-2", "role": "acquisition",
                "input": "before zz"},
            {"probe_id": "qual-1", "role": "qualification",
                "input": "before target"},
            {"probe_id": "heldout-1", "role": "heldout",
                "input": "x target"},
        ],
    }


def test_template_instance_is_typed_provenance_bound_and_unqualified():
    template = _template()
    release = _text_release()
    instance = instantiate_text_rewrite_template(template=template,
        acquisition_release=release, preceding_token="before",
        replacement="x")

    assert instance["input_type"] == "text"
    assert instance["output_type"] == "text"
    assert instance["candidate_program"] == [{
        "op": "text_replace_after_token",
        "preceding_token": "before",
        "target_token": "target",
        "replacement": "x",
    }]
    assert instance["source_archive_digest"] == template[
        "source_archive_digest"]
    assert instance["template_digest"] == template["template_digest"]
    assert instance["acquisition_release_digest"] == release["release_digest"]
    assert instance["target_qualification_status"] == "unqualified"
    assert instance["source_qualification_inherited"] is False
    composed_program = [*instance["candidate_program"],
        {"op": "text_ends_with_literal", "value": "x"}]
    assert _fits(composed_program, [
        {"input": "before target", "expected_output": True},
        {"input": "x before zz", "expected_output": False},
    ], candidate_digest=instance["candidate_program_digest"])


def test_text_rewrite_instance_cannot_be_rebound_to_sequence_input():
    template = _template()
    instance = instantiate_text_rewrite_template(template=template,
        acquisition_release=_text_release(), preceding_token="before",
        replacement="x")
    sequence_release = _sequence_release()
    rebound = {key: value for key, value in instance.items()
        if key != "instance_digest"}
    rebound["task_digest"] = sequence_release["task_digest"]
    rebound["acquisition_release_digest"] = sequence_release["release_digest"]
    rebound["instance_digest"] = _digest(rebound)

    with pytest.raises(StitchProcedureTemplateError,
            match="stitch_template_instance_invalid"):
        verify_text_rewrite_instance(instance=rebound, template=template,
            acquisition_release=sequence_release)


def test_public_summary_omits_fixed_and_bound_literals():
    release = _text_release()
    instance = instantiate_text_rewrite_template(template=_template(),
        acquisition_release=release, preceding_token="before", replacement="x")
    summary = summarize_text_rewrite_instance(instance=instance,
        template=_template(), acquisition_release=release)

    assert "candidate_program" not in summary
    assert "'before'" not in repr(summary)
    assert "'x'" not in repr(summary)
    assert "'target'" not in repr(summary)
    assert summary["target_qualification_status"] == "unqualified"


def test_grid_is_deduplicated_and_has_stable_order():
    template = _template()
    release = _release()
    first = instantiate_text_rewrite_grid(template=template,
        acquisition_release=release)
    second = instantiate_text_rewrite_grid(template=template,
        acquisition_release=release)

    assert first == second
    assert len(first) == 9
    assert [item["candidate_program"][0]["preceding_token"]
        for item in first[:3]] == ["before", "before", "before"]
    assert all(item["acquisition_release_digest"] == release["release_digest"]
        for item in first)


def test_template_mutation_is_rejected():
    template = _template()
    template["fixed_fields"]["target_token"] = "changed"
    with pytest.raises(StitchProcedureTemplateError,
            match="stitch_template_digest_mismatch"):
        verify_text_rewrite_template(template=template)


def test_extractor_rejects_reordered_or_untyped_abstraction_slots():
    with pytest.raises(StitchProcedureTemplateError,
            match="stitch_abstraction_shape_invalid"):
        build_text_rewrite_template(
            source_archive_digest="sha256:" + "a" * 64,
            abstract_program=[{"op": "text_replace_after_token",
                "preceding_token": {"slot": 1},
                "target_token": "target",
                "replacement": {"slot": 0}}],
            source_use_count=3,
            stitch_version="0.1.29")


@pytest.mark.parametrize("preceding,replacement", [
    ("", "replacement"), ("preceding", ""), (None, "replacement"),
])
def test_instance_rejects_invalid_parameter_values(preceding, replacement):
    with pytest.raises(StitchProcedureTemplateError):
        instantiate_text_rewrite_template(template=_template(),
            acquisition_release=_text_release(),
            preceding_token=preceding, replacement=replacement)


def test_grid_budget_is_explicit():
    with pytest.raises(StitchProcedureTemplateError,
            match="stitch_template_grid_budget_exceeded"):
        semantic = _release()
        semantic["examples"] = [
            {"probe_id": "a", "input": ["a", "b", "c"],
                "expected_output": False}]
        release = {key: value for key, value in semantic.items()
            if key != "release_digest"}
        semantic["release_digest"] = _digest(release)
        instantiate_text_rewrite_grid(template=_template(),
            acquisition_release=semantic, max_instances=8)


def test_grid_rejects_release_with_hidden_material():
    release = _release()
    release["heldout_answers"] = [True]
    with pytest.raises(StitchProcedureTemplateError,
            match="stitch_template_acquisition_release_invalid"):
        instantiate_text_rewrite_grid(template=_template(),
            acquisition_release=release)


def test_template_strategy_proposals_remain_subject_to_qualification_gate():
    task = _task()
    release = release_boolean_procedure_acquisition_examples(task=task)
    result = propose_text_stitch_template_candidate(template=_template(),
        acquisition_release=release)

    assert result["status"] == "candidate_found"
    assert result["strategy_id"] == "stitch_parameter_template"
    assert result["acquisition_release_digest"] == release["release_digest"]
    assert result["candidate_evaluations"] > 0
    assert result["candidate_example_evaluations"] == (
        result["candidate_evaluations"] * len(release["examples"]))
    assert result["candidate_qualification_status"] == "unqualified"
    response = as_program_response(search_result=result)
    assert response["schema_version"] == PROGRAM_RESPONSE_SCHEMA
    qualification = score_boolean_procedure_cycle_qualification(task=task,
        response=response)
    assert qualification["candidate_qualified"] is False
    assert qualification["heldout_evaluated"] is False
    next_result = propose_text_stitch_template_candidate(template=_template(),
        acquisition_release=release,
        excluded_candidate_digests=[result["candidate_program_digest"]])
    assert next_result["status"] == "candidate_found"
    assert next_result["candidate_program_digest"] != result[
        "candidate_program_digest"]
