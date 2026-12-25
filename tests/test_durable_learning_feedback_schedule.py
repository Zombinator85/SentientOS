from __future__ import annotations

from collections.abc import Mapping, Sequence
from types import SimpleNamespace
from typing import Any

import pytest

from sentientos.durable_developmental_learning_experiment import (
    NO_FEEDBACK_POLICY_DIGEST,
    DurableDevelopmentalLearningRunner,
    LocalModelDurableLearningReceiptVerifier,
    make_durable_learning_feedback_record,
)
import sentientos.durable_developmental_learning_experiment as durable_learning

pytestmark = pytest.mark.no_legacy_skip


def _verifier(calls: list[dict[str, Any]]) -> LocalModelDurableLearningReceiptVerifier:
    instance = object.__new__(LocalModelDurableLearningReceiptVerifier)

    def verify_policy(**kwargs: Any) -> bool:
        calls.append(kwargs)
        return True

    instance._feedback_policy_verifier = verify_policy
    return instance


def _record(source_id: str, *, policy_digest: str = "a" * 64,
        label: str = "accepted") -> dict[str, Any]:
    return make_durable_learning_feedback_record(source_id=source_id,
        feedback_policy_digest=policy_digest,
        content={"label": label})


def test_task_specific_feedback_schedule_verifies_each_task_binding() -> None:
    calls: list[dict[str, Any]] = []
    verifier = _verifier(calls)
    policy_digest = "a" * 64
    protocol = {"acquisition_task_digests": ["task-a", "task-b"],
        "feedback_policy_digest": policy_digest}
    records = {
        "task-a": [_record("source-a", policy_digest=policy_digest)],
        "task-b": [
            _record("source-b-1", policy_digest=policy_digest, label="retry"),
            _record("source-b-2", policy_digest=policy_digest, label="accepted"),
        ],
    }

    assert verifier.verify_feedback_batch(protocol=protocol,
        feedback_records=records)

    assert [call["task_digest"] for call in calls] == ["task-a", "task-b"]
    assert [len(call["feedback_refs"]) for call in calls] == [1, 2]
    assert calls[0]["feedback_refs"][0]["source_id"] == "source-a"
    assert {row["source_id"] for row in calls[1]["feedback_refs"]} == {
        "source-b-1", "source-b-2"}


def test_task_specific_feedback_schedule_rejects_missing_and_extra_tasks() -> None:
    calls: list[dict[str, Any]] = []
    verifier = _verifier(calls)
    protocol = {"acquisition_task_digests": ["task-a", "task-b"],
        "feedback_policy_digest": "a" * 64}

    assert not verifier.verify_feedback_batch(protocol=protocol,
        feedback_records={"task-a": [_record("source-a")]})
    assert not verifier.verify_feedback_batch(protocol=protocol,
        feedback_records={"task-a": [_record("source-a")],
            "task-b": [_record("source-b")], "task-c": [_record("source-c")]})
    assert calls == []


def test_partial_feedback_preflight_requires_explicit_ordered_task_scope() -> None:
    calls: list[dict[str, Any]] = []
    verifier = _verifier(calls)
    protocol = {"acquisition_task_digests": ["task-a", "task-b"],
        "feedback_policy_digest": "a" * 64}
    records = {"task-a": [_record("source-a")]}

    assert not verifier.verify_feedback_batch(protocol=protocol,
        feedback_records=records)
    assert verifier.verify_feedback_batch(protocol=protocol,
        feedback_records=records, expected_task_digests=["task-a"])
    assert not verifier.verify_feedback_batch(protocol=protocol,
        feedback_records=records, expected_task_digests=["task-b"])
    assert not verifier.verify_feedback_batch(protocol=protocol,
        feedback_records=records, expected_task_digests=["task-b", "task-a"])
    assert [call["task_digest"] for call in calls] == ["task-a"]


def test_task_specific_feedback_schedule_rejects_duplicate_or_tampered_records() -> None:
    calls: list[dict[str, Any]] = []
    verifier = _verifier(calls)
    policy_digest = "a" * 64
    protocol = {"acquisition_task_digests": ["task-a", "task-b"],
        "feedback_policy_digest": policy_digest}
    first = _record("same-source", policy_digest=policy_digest)
    duplicate = _record("same-source", policy_digest=policy_digest,
        label="different-content")

    assert not verifier.verify_feedback_batch(protocol=protocol,
        feedback_records={"task-a": [first, duplicate], "task-b": [
            _record("source-b", policy_digest=policy_digest)]})
    tampered = _record("source-a", policy_digest=policy_digest)
    tampered["content"] = {"label": "changed"}
    assert not verifier.verify_feedback_batch(protocol=protocol,
        feedback_records={"task-a": [tampered], "task-b": [
            _record("source-b", policy_digest=policy_digest)]})


def test_flat_feedback_schedule_remains_compatible_for_each_task() -> None:
    calls: list[dict[str, Any]] = []
    verifier = _verifier(calls)
    protocol = {"acquisition_task_digests": ["task-a", "task-b"],
        "feedback_policy_digest": "a" * 64}
    records = [_record("source-shared")]

    assert verifier.verify_feedback_batch(protocol=protocol,
        feedback_records=records)
    assert [call["task_digest"] for call in calls] == ["task-a", "task-b"]
    assert all(call["feedback_refs"][0]["source_id"] == "source-shared"
        for call in calls)


def test_no_feedback_schedule_requires_empty_records_for_every_task() -> None:
    calls: list[dict[str, Any]] = []
    verifier = _verifier(calls)
    protocol = {"acquisition_task_digests": ["task-a", "task-b"],
        "feedback_policy_digest": NO_FEEDBACK_POLICY_DIGEST}

    assert verifier.verify_feedback_batch(protocol=protocol,
        feedback_records={"task-a": [], "task-b": []})
    assert [call["task_digest"] for call in calls] == ["task-a", "task-b"]
    assert not verifier.verify_feedback_batch(protocol=protocol,
        feedback_records={"task-a": [], "task-b": [_record("source-b")]})


def test_runner_preflights_and_recovers_with_the_task_specific_schedule(
        monkeypatch: pytest.MonkeyPatch) -> None:
    verifier_calls: list[dict[str, Any]] = []
    receipt_verifier = _verifier(verifier_calls)
    feedback_by_task = {
        "task-a": [_record("source-a")],
        "task-b": [_record("source-b", label="retry"),
            _record("source-b-2", label="accepted")],
    }
    protocol = {
        "acquisition_task_digests": ["task-a", "task-b"],
        "feedback_policy_digest": "a" * 64,
        "condition_contract": {"acquisition_order_by_task": {
            digest: list(durable_learning._CONDITIONS)
            for digest in feedback_by_task}},
    }
    existing = {
        (condition, task_digest): {
            "condition": condition, "task_digest": task_digest,
            "prompt_digest": f"prompt-{condition}-{task_digest}",
        }
        for condition in durable_learning._CONDITIONS
        for task_digest in feedback_by_task
    }
    recovered: dict[str, Any] = {}
    runner = object.__new__(DurableDevelopmentalLearningRunner)
    runner._require_retention_eligible_protocol = lambda _protocol: None
    runner._verify_condition_branch_bindings = lambda *_args, **_kwargs: None
    runner._verify_protocol_is_persisted = lambda _protocol: None
    runner._existing_outcomes = lambda *_args, **_kwargs: existing
    runner._receipt_verifier = receipt_verifier
    runner._recover_interrupted_attempts = lambda **kwargs: (
        recovered.update(kwargs) or [])
    runner._store = SimpleNamespace(
        verify_no_unresolved_attempts=lambda *_args, **_kwargs: None)
    monkeypatch.setattr(durable_learning,
        "verify_durable_learning_acquisition_outcomes",
        lambda *_args, **_kwargs: {})

    outcomes = runner.run_acquisition(protocol=protocol,
        feedback_records_by_task=feedback_by_task)

    assert len(outcomes) == len(existing)
    assert [call["task_digest"] for call in verifier_calls] == [
        "task-a", "task-b"]
    assert [len(call["feedback_refs"]) for call in verifier_calls] == [1, 2]
    assert recovered["feedback_records"] == feedback_by_task


def test_interrupted_attempt_rejects_feedback_record_without_digest() -> None:
    runner = object.__new__(DurableDevelopmentalLearningRunner)
    runner._store = SimpleNamespace(unresolved_invocation_attempts=
        lambda *_args, **_kwargs: [{"condition": durable_learning._CONDITIONS[0],
            "task_digest": "task-a", "prompt_digest": "prompt-a"}])
    runner._receipt_verifier = SimpleNamespace(
        recover_completed_invocation=lambda **_kwargs: {})

    with pytest.raises(ValueError,
            match="durable_learning_attempt_feedback_digest_invalid"):
        runner._recover_interrupted_attempts(protocol={
            "acquisition_experience_digests": []}, phase="acquisition",
            completed_outcomes={},
            feedback_records={"task-a": [{"feedback_digest": None}]})


def test_runner_prompts_receive_only_their_task_feedback(
        monkeypatch: pytest.MonkeyPatch) -> None:
    verifier_calls: list[dict[str, Any]] = []
    receipt_verifier = _verifier(verifier_calls)
    feedback_by_task = {
        "task-a": [_record("source-a")],
        "task-b": [_record("source-b", label="accepted")],
    }
    task_digests = list(feedback_by_task)
    protocol = {
        "acquisition_task_digests": task_digests,
        "acquisition_tasks": [{"task_digest": digest,
            "descriptor": {"task_marker": digest}}
            for digest in task_digests],
        "acquisition_experience_digests": [],
        "feedback_policy_digest": "a" * 64,
        "condition_contract": {"acquisition_order_by_task": {
            digest: list(durable_learning._CONDITIONS)
            for digest in task_digests}},
    }
    observed_prompts: dict[str, list[str]] = {}
    persisted: list[dict[str, Any]] = []

    def build_prompt(*, task_descriptor: Mapping[str, Any],
            feedback_records: Sequence[Mapping[str, Any]], **_kwargs: Any) -> str:
        marker = task_descriptor["task_marker"]
        sources = [row["feedback_source_id"] for row in feedback_records]
        observed_prompts.setdefault(marker, sources)
        return f"{marker}:{','.join(sources)}"

    class FakePromptGuard:
        def __init__(self, *, prompt: str, **_kwargs: Any) -> None:
            self.prompt_digest = f"prompt-digest:{prompt}"
            self.invocation_attempt_id = "devexp-durable-learning-attempt-" + "a" * 24
            self.evidence: dict[str, Any] | None = None

        def __call__(self) -> dict[str, Any]:
            self.evidence = {"retained_state_digest": "state-digest"}
            return self.evidence

    monkeypatch.setattr(durable_learning, "build_durable_learning_prompt",
        build_prompt)
    monkeypatch.setattr(durable_learning, "DurableLearningPromptGuard",
        FakePromptGuard)
    monkeypatch.setattr(durable_learning,
        "make_durable_learning_outcome",
        lambda **kwargs: {"condition": kwargs["condition"],
            "task_digest": kwargs["task_digest"],
            "phase": "acquisition"})
    monkeypatch.setattr(durable_learning,
        "verify_durable_learning_acquisition_outcomes",
        lambda *_args, **_kwargs: {})

    runner = object.__new__(DurableDevelopmentalLearningRunner)
    runner._require_retention_eligible_protocol = lambda _protocol: None
    runner._verify_condition_branch_bindings = lambda *_args, **_kwargs: None
    runner._verify_protocol_is_persisted = lambda _protocol: None
    runner._existing_outcomes = lambda *_args, **_kwargs: {}
    runner._receipt_verifier = receipt_verifier
    runner._recover_interrupted_attempts = lambda **_kwargs: []
    runner._store = SimpleNamespace(
        verify_no_unresolved_attempts=lambda *_args, **_kwargs: None,
        persist_outcome=lambda _protocol, outcome: persisted.append(outcome))
    runner._experience_source_for = lambda _condition: SimpleNamespace(
        records_for_prompt=lambda **_kwargs: [])
    runner._snapshot_resolver_for = lambda _condition: lambda: {}

    def invoke(*, pre_effect_guard: Any, **_kwargs: Any) -> dict[str, str]:
        pre_effect_guard()
        return {"output": "candidate", "invocation_receipt_id": "receipt",
            "invocation_receipt_digest": "receipt-digest"}

    runner._invoke = invoke
    runner._score = lambda *_args, **_kwargs: (0, {"scored": True})

    outcomes = runner.run_acquisition(protocol=protocol,
        feedback_records_by_task=feedback_by_task)

    assert observed_prompts == {"task-a": ["source-a"],
        "task-b": ["source-b"]}
    assert len(persisted) == len(durable_learning._CONDITIONS) * len(task_digests)
    assert len(outcomes) == len(persisted)
