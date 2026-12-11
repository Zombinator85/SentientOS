from __future__ import annotations

import pytest

from tools.score_strategy_inclusion_pair_independent import (
    IndependentScoreError,
    _digest,
    _outcome_row,
    _task_probe_inputs,
)

pytestmark = pytest.mark.no_legacy_skip


def _probe_bindings(task_digest: str, probes: list[int]) -> list[str]:
    return [_digest({
        "schema_version": "sentientos.objective_probe_binding:v1",
        "task_digest": task_digest,
        "probe_index": index,
        "probe_input": probe,
    }) for index, probe in enumerate(probes)]


def test_task_probe_inputs_reconstructs_only_committed_probe_bindings() -> None:
    task_digest = "sha256:" + "1" * 64
    probes = [5, 8]
    bindings = _probe_bindings(task_digest, probes)
    task_plan = {"task_specification": {"probe_inputs": probes}}
    protocol = {"task_digest": task_digest,
        "probe_binding_digests": bindings}

    assert _task_probe_inputs(task_plan, protocol) == dict(zip(bindings, probes))


def test_task_probe_inputs_rejects_probe_binding_substitution() -> None:
    task_digest = "sha256:" + "2" * 64
    probes = [5, 8]
    bindings = _probe_bindings(task_digest, probes)
    task_plan = {"task_specification": {"probe_inputs": [8, 5]}}
    protocol = {"task_digest": task_digest,
        "probe_binding_digests": bindings}

    with pytest.raises(IndependentScoreError,
            match="private_task_probe_commitment_mismatch"):
        _task_probe_inputs(task_plan, protocol)


def test_wrong_input_copy_diagnostic_separates_wrong_copy_from_other_outcomes() -> None:
    wrong_copy = _outcome_row(probe="p1", answer=5,
        answer_key={"p1": 11}, probe_inputs={"p1": 5})
    correct_copy = _outcome_row(probe="p2", answer=7,
        answer_key={"p2": 7}, probe_inputs={"p2": 7})
    wrong_noncopy = _outcome_row(probe="p3", answer=10,
        answer_key={"p3": 15}, probe_inputs={"p3": 8})
    abstention = _outcome_row(probe="p4", answer=None,
        answer_key={"p4": 17}, probe_inputs={"p4": 8})

    assert [(row["outcome"], row["wrong_input_copy"]) for row in (
        wrong_copy, correct_copy, wrong_noncopy, abstention)] == [
            ("incorrect", True), ("correct", False),
            ("incorrect", False), ("abstained", False)]

