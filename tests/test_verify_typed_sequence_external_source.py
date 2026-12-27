from __future__ import annotations

import hashlib
import json

import pytest

from sentientos.experimental_procedural_skill import (
    build_experimental_procedure,
    build_target_validated_procedure_from_skill,
    validate_experimental_procedure,
)
from sentientos.experimental_procedural_skill_archive import (
    build_experimental_procedure_archive,
)
from tools.verify_typed_sequence_external_source import (
    TypedSequenceExternalSourceError,
    verify_typed_sequence_external_source,
)


pytestmark = pytest.mark.no_legacy_skip


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value):
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _seal(value, field):
    return {**value, field: _digest(value)}


def _qualified_transform(*, skill_id, context_char, program, expected):
    context = "ctx_" + context_char * 64
    skill = build_experimental_procedure(skill_id=skill_id,
        task_family_id="external-source-fixture", input_type="text",
        output_type="text", program=program,
        source_bindings=[{"source_id": "fixture-" + skill_id,
            "source_digest": "sha256:" + context_char * 64}],
        recurrence_context_id=context)
    acquisition = [
        {"input": "lead mark alpha", "expected_output": expected("alpha"),
            "recurrence_context_id": context},
        {"input": "other mark beta", "expected_output": "other mark beta"
            + ("!" if program[-1].get("op") == "text_suffix" else ""),
            "recurrence_context_id": context},
    ]
    validation = [
        {"input": "lead mark gamma", "expected_output": expected("gamma"),
            "recurrence_context_id": context},
        {"input": "other mark delta", "expected_output": "other mark delta"
            + ("!" if program[-1].get("op") == "text_suffix" else ""),
            "recurrence_context_id": context},
    ]
    receipt = validate_experimental_procedure(skill=skill,
        acquisition_examples=acquisition, validation_examples=validation)
    return build_target_validated_procedure_from_skill(skill=skill,
        validation_receipt=receipt, skill_id=skill_id + "-qualified")


def _bundle(*, include_two_step=True):
    protocol = _seal({
        "schema_version": "sentientos.acquired_conditional_depth3_protocol:v1",
        "experiment_id": "external-source-fixture",
        "cuda_used": False,
        "model_inference": False,
    }, "protocol_digest")
    one = _qualified_transform(skill_id="single", context_char="a",
        program=[{"op": "text_replace_after_token",
            "preceding_token": "lead", "target_token": "mark",
            "replacement": "done"}],
        expected=lambda suffix: f"lead done {suffix}")
    procedures = [one]
    if include_two_step:
        two = _qualified_transform(skill_id="double", context_char="b",
            program=[{"op": "text_replace_after_token",
                "preceding_token": "lead", "target_token": "mark",
                "replacement": "done"},
                {"op": "text_suffix", "value": "!"}],
            expected=lambda suffix: f"lead done {suffix}!")
        procedures.append(two)
    archive = build_experimental_procedure_archive(
        archive_id="external-source-fixture",
        procedures=procedures,
        source_protocol_digest=protocol["protocol_digest"],
        source_artifact_digests=[protocol["protocol_digest"]])
    archive_bytes = _canonical(archive)
    archive_sha = "sha256:" + hashlib.sha256(archive_bytes).hexdigest()
    source_archives = {"warm_digest": archive["archive_digest"],
        "warm_sha256": archive_sha}
    results = _seal({
        "schema_version": "sentientos.acquired_conditional_depth3_run_results:v1",
        "experiment_id": protocol["experiment_id"],
        "protocol_digest": protocol["protocol_digest"],
        "cuda_used": False,
        "model_inference": False,
        "answer_key_opened": False,
        "heldout_values_read": False,
        "source_archives": source_archives,
        "source_acquisition": [{"status": "selected_unique",
            "qualification_passed": True, "labels_used": 1,
            "qualification_rows": 2}],
    }, "results_digest")
    results_bytes = _canonical(results)
    results_sha = "sha256:" + hashlib.sha256(results_bytes).hexdigest()
    receipt = _seal({
        "schema_version": "sentientos.acquired_conditional_depth3_run_receipt:v1",
        "experiment_id": protocol["experiment_id"],
        "protocol_digest": protocol["protocol_digest"],
        "complete": True,
        "cuda_used": False,
        "model_inference": False,
        "answer_key_opened": False,
        "heldout_values_read": False,
        "results_digest": results["results_digest"],
        "results_sha256": results_sha,
        "source_count": 1,
        "source_archives": source_archives,
    }, "receipt_digest")
    return {
        "archive": archive_bytes,
        "protocol": _canonical(protocol),
        "results": results_bytes,
        "receipt": _canonical(receipt),
    }


def _verify(bundle):
    return verify_typed_sequence_external_source(
        archive_bytes=bundle["archive"], protocol_bytes=bundle["protocol"],
        run_results_bytes=bundle["results"],
        run_receipt_bytes=bundle["receipt"])


def test_prior_cpu_archive_binds_receipt_and_projects_candidate_shapes():
    result = _verify(_bundle())

    assert result["candidate_count"] == 2
    assert result["one_step_conditional_rewrite_count"] == 1
    assert result["two_step_conditional_rewrite_count"] == 1
    assert result["source_task_count"] == 1
    assert result["fresh_target_qualification_required"] is True
    assert result["historical_process_cost_complete"] is False
    assert result["authority"] is False


def test_external_source_fails_closed_if_prior_receipt_says_answers_were_opened():
    bundle = _bundle()
    receipt = json.loads(bundle["receipt"])
    receipt["answer_key_opened"] = True
    bundle["receipt"] = _canonical(_seal(
        {key: value for key, value in receipt.items() if key != "receipt_digest"},
        "receipt_digest"))

    with pytest.raises(TypedSequenceExternalSourceError,
            match="typed_sequence_external_answer_boundary_invalid"):
        _verify(bundle)


def test_external_source_fails_closed_when_archive_is_not_bound_to_results():
    bundle = _bundle()
    receipt = json.loads(bundle["receipt"])
    results = json.loads(bundle["results"])
    results["source_archives"]["warm_digest"] = "sha256:" + "f" * 64
    results = _seal({key: value for key, value in results.items()
        if key != "results_digest"}, "results_digest")
    bundle["results"] = _canonical(results)
    receipt["results_digest"] = results["results_digest"]
    receipt["results_sha256"] = "sha256:" + hashlib.sha256(
        bundle["results"]).hexdigest()
    receipt["source_archives"] = results["source_archives"]
    bundle["receipt"] = _canonical(_seal({key: value
        for key, value in receipt.items() if key != "receipt_digest"},
        "receipt_digest"))

    with pytest.raises(TypedSequenceExternalSourceError,
            match="typed_sequence_external_archive_not_in_run"):
        _verify(bundle)


def test_external_source_requires_both_sequence_composition_shapes():
    with pytest.raises(TypedSequenceExternalSourceError,
            match="typed_sequence_external_required_shapes_missing"):
        _verify(_bundle(include_two_step=False))
