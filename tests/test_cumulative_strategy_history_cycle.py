from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from work.cumulative_strategy_history_cycle import (
    _expected_envelope_id,
    run_cumulative_closed_generation_strategy_history_condition,
    run_cumulative_strategy_history_condition,
    run_static_seed_strategy_history_condition,
)
import work.cumulative_strategy_history_cycle as cycle_module
import work.strategy_feedback_trace_contract as feedback_contract
import work.support_fit_history_selection as support_fit

pytestmark = pytest.mark.no_legacy_skip


_TASKS = ["sha256:" + "1" * 64, "sha256:" + "2" * 64,
    "sha256:" + "3" * 64]
_CONDITION_CONTRACT = {"acquisition": [
    "relevant_experience_available", "relevant_experience_withheld"]}
_PROTOCOL = {"protocol_id": "cycle-runner-test-v1",
    "protocol_digest": "sha256:" + "a" * 64,
    "acquisition_task_digests": _TASKS,
    "condition_contract": _CONDITION_CONTRACT}


def _static_seed_identity(closure_verifier: Any) -> dict[str, Any]:
    return {
        "static_history_source_protocol_id": "seed-protocol-v1",
        "static_history_source_protocol_digest": "sha256:" + "7" * 64,
        "static_history_source_generation_id": "seed-generation-0",
        "static_history_source_generation_index": 0,
        "target_generation_index": 1,
        "static_history_scorer_revision_digest": "sha256:" + "8" * 64,
        "static_history_closure_evidence_ref": {
            "evidence_id": "seed-generation-closure",
            "evidence_digest": "sha256:" + "9" * 64,
            "evidence_type": "closed_strategy_history_generation"},
        "static_history_closure_verifier": closure_verifier,
    }


@pytest.fixture
def cost_projector_calls(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []

    def project(**kwargs: Any) -> list[dict[str, Any]]:
        calls.append(kwargs)
        return [{"condition_id": kwargs["condition_id"],
            "stage_id": kwargs["stage_id"], "dimension": "feedback_labels",
            "amount": 4, "evidence_digest": "sha256:" + "f" * 64,
            "coverage": "complete"}]

    monkeypatch.setattr(cycle_module,
        "strategy_attempt_cost_observations_from_receipt_bundle", project)
    return calls


@pytest.fixture(autouse=True)
def _install_cost_projector(cost_projector_calls: list[dict[str, Any]]) -> None:
    """Keep cycle fixtures small; projector semantics have separate tests."""


def _attempt_specs(condition: str) -> list[dict[str, Any]]:
    result = []
    for index, task_digest in enumerate(_TASKS):
        history_inputs: dict[str, Any] = {
            "frozen_inventory": "fixed",
            "procedure_archive_digest": "sha256:" + "a" * 64,
        }
        if condition == "relevant_experience_withheld":
            history_inputs["history_records"] = []
        result.append({
            "search_inputs": {"search_stage": index},
            "history_selection_inputs": history_inputs,
            "qualification_context": {"target_task_digest": task_digest},
            "qualification_evaluator": lambda **_kwargs: {},
            "qualification_evidence_verifier": lambda **_kwargs: {},
            "record_id": f"attempt-{condition}-{index}",
            "feedback_trace_evidence_ref": {"evidence_id": f"trace-{index}"},
            "execution_evidence_ref": {"evidence_id": f"execution-{index}"},
        })
    return result


class _FakeStore:
    def __init__(self, backing: dict[str, dict[str, Any]], root: Path) -> None:
        self._store = SimpleNamespace(root=root)
        self._backing = backing
        self.history_prefixes: list[list[str]] = []
        self.withheld_inputs: list[list[Any]] = []

    def load_procedural_strategy_outcome_receipt_bundle(self, *,
            protocol: dict[str, Any], envelope_id: str, **_kwargs: Any
            ) -> dict[str, Any]:
        if envelope_id not in self._backing:
            raise ValueError(
                "durable_learning_procedural_strategy_receipt_missing")
        envelope = self._backing[envelope_id]
        assert envelope["protocol_id"] == protocol["protocol_id"]
        return dict(envelope)

    def _persist(self, *, protocol: dict[str, Any], condition: str,
            qualification_context: dict[str, Any],
            strategy_receipt_bundle: dict[str, Any] | None = None
            ) -> dict[str, Any]:
        task_digest = qualification_context["target_task_digest"]
        envelope_id = _expected_envelope_id(protocol_id=protocol["protocol_id"],
            condition=condition, task_digest=task_digest)
        envelope = {"protocol_id": protocol["protocol_id"],
            "condition": condition, "task_digest": task_digest,
            "envelope_id": envelope_id,
            "envelope_digest": "sha256:" + str(len(self._backing)).zfill(64),
            "strategy_receipt_bundle": (strategy_receipt_bundle
                if strategy_receipt_bundle is not None
                else {"fixture_bundle": task_digest})}
        self._backing[envelope_id] = envelope
        return dict(envelope)

    def run_and_persist_procedural_strategy_attempt_from_stored_history(
            self, *, protocol: dict[str, Any], condition: str,
            history_task_digests: list[str], **kwargs: Any) -> dict[str, Any]:
        self.history_prefixes.append(list(history_task_digests))
        expected = protocol["acquisition_task_digests"][:len(history_task_digests)]
        assert history_task_digests == expected
        return self._persist(protocol=protocol, condition=condition,
            qualification_context=kwargs["qualification_context"])

    def run_and_persist_procedural_strategy_attempt(self, *,
            protocol: dict[str, Any], condition: str,
            history_selection_inputs: dict[str, Any], **kwargs: Any
            ) -> dict[str, Any]:
        self.withheld_inputs.append(list(history_selection_inputs["history_records"]))
        return self._persist(protocol=protocol, condition=condition,
            qualification_context=kwargs["qualification_context"])

    def persist_procedural_strategy_attempt(self, *, protocol: dict[str, Any],
            condition: str, attempt_result: dict[str, Any], **kwargs: Any
            ) -> dict[str, Any]:
        history_inputs = kwargs["history_selection_inputs"]
        return self._persist(protocol=protocol, condition=condition,
            qualification_context={"target_task_digest":
                attempt_result["source_task_digest"]},
            strategy_receipt_bundle={"event_capture_payload":
                attempt_result["event_capture_payload"],
                "outcome_record": {
                    "record_id": kwargs["record_id"],
                    "source_task_digest": attempt_result[
                        "source_task_digest"],
                    "procedure_archive_digest": history_inputs[
                        "procedure_archive_digest"],
                }})


def _run(*, condition: str,
        specs: list[dict[str, Any]],
        backing: dict[str, dict[str, Any]] | None = None,
        store_instances: list[_FakeStore] | None = None) -> dict[str, Any]:
    shared = {} if backing is None else backing
    instances = [] if store_instances is None else store_instances
    root = Path("/tmp/cumulative-strategy-cycle-test")

    def factory() -> _FakeStore:
        store = _FakeStore(shared, root)
        instances.append(store)
        return store

    verifier = lambda **_kwargs: {}
    return run_cumulative_strategy_history_condition(
        protocol=_PROTOCOL, condition=condition, attempt_specs=specs,
        store_factory=factory,
        feedback_trace_evidence_verifier=verifier,
        execution_evidence_verifier=verifier,
        outcome_evidence_verifier=verifier)


def test_available_history_uses_exact_preceding_prefix_with_fresh_stores():
    stores: list[_FakeStore] = []
    result = _run(condition="relevant_experience_available",
        specs=_attempt_specs("relevant_experience_available"),
        store_instances=stores)

    assert [store.history_prefixes for store in stores[1:]] == [
        [[]], [[_TASKS[0]]], [[_TASKS[0], _TASKS[1]]]]
    assert result["fresh_store_instances"] == len(_TASKS) + 1
    assert [row["history_prefix_task_count"]
        for row in result["stage_receipts"]] == [0, 1, 2]
    assert [row["cost_observations"][0]["amount"]
        for row in result["stage_receipts"]] == [4, 4, 4]
    assert result["learning_established"] is False


def test_cost_projection_binds_each_receipt_to_its_task_and_condition(
        cost_projector_calls: list[dict[str, Any]]) -> None:
    result = _run(condition="relevant_experience_withheld",
        specs=_attempt_specs("relevant_experience_withheld"))

    assert [call["condition_id"] for call in cost_projector_calls] == [
        "relevant_experience_withheld"] * len(_TASKS)
    assert [call["stage_id"] for call in cost_projector_calls] == _TASKS
    assert [call["receipt_bundle"] for call in cost_projector_calls] == [
        {"fixture_bundle": task_digest} for task_digest in _TASKS]
    assert len(result["stage_receipts"]) == len(_TASKS)


def test_withheld_history_stays_empty_at_every_task():
    stores: list[_FakeStore] = []
    result = _run(condition="relevant_experience_withheld",
        specs=_attempt_specs("relevant_experience_withheld"),
        store_instances=stores)

    assert [store.withheld_inputs for store in stores[1:]] == [
        [[]], [[]], [[]]]
    assert [row["history_prefix_task_count"]
        for row in result["stage_receipts"]] == [0, 0, 0]


@pytest.mark.parametrize("condition,history_inputs", [
    ("relevant_experience_available", {"history_records": []}),
    ("relevant_experience_withheld", {"history_records": [{"id": "x"}]}),
])
def test_rejects_caller_history_posture_before_opening_store(
        condition: str, history_inputs: dict[str, Any]) -> None:
    specs = _attempt_specs(condition)
    specs[0]["history_selection_inputs"] = history_inputs
    factory_calls = 0

    def factory() -> _FakeStore:
        nonlocal factory_calls
        factory_calls += 1
        return _FakeStore({}, Path("/tmp/cumulative-strategy-cycle-test"))

    verifier = lambda **_kwargs: {}
    with pytest.raises(ValueError,
            match="cumulative_strategy_history_cycle_.*history_invalid"):
        run_cumulative_strategy_history_condition(
            protocol=_PROTOCOL, condition=condition, attempt_specs=specs,
            store_factory=factory,
            feedback_trace_evidence_verifier=verifier,
            execution_evidence_verifier=verifier,
            outcome_evidence_verifier=verifier)
    assert factory_calls == 0


def test_rejects_existing_receipt_gap_before_running_any_task() -> None:
    later_id = _expected_envelope_id(protocol_id=_PROTOCOL["protocol_id"],
        condition="relevant_experience_available", task_digest=_TASKS[1])
    backing = {later_id: {"protocol_id": _PROTOCOL["protocol_id"],
        "condition": "relevant_experience_available",
        "task_digest": _TASKS[1], "envelope_id": later_id,
        "envelope_digest": "sha256:" + "b" * 64}}
    stores: list[_FakeStore] = []

    with pytest.raises(ValueError,
            match="cumulative_strategy_history_cycle_receipt_gap"):
        _run(condition="relevant_experience_available",
            specs=_attempt_specs("relevant_experience_available"),
            backing=backing, store_instances=stores)
    assert len(backing) == 1
    assert stores[0].history_prefixes == []


def test_complete_prior_sequence_is_reloaded_without_rerunning():
    backing: dict[str, dict[str, Any]] = {}
    first = _run(condition="relevant_experience_withheld",
        specs=_attempt_specs("relevant_experience_withheld"), backing=backing)
    second = _run(condition="relevant_experience_withheld",
        specs=_attempt_specs("relevant_experience_withheld"), backing=backing)

    assert [(row["task_digest"], row["envelope_id"], row["envelope_digest"])
        for row in first["stage_receipts"]] == [
        (row["task_digest"], row["envelope_id"], row["envelope_digest"])
        for row in second["stage_receipts"]]
    assert all(row["action"] == "reloaded_verified_receipt"
        for row in second["stage_receipts"])


def test_static_seed_arm_rechecks_one_fixed_history_for_every_fresh_task(
        monkeypatch: pytest.MonkeyPatch,
        cost_projector_calls: list[dict[str, Any]]) -> None:
    seed_records = [
        {"record_id": "seed-record-1",
            "record_digest": "sha256:" + "d" * 64,
            "source_task_digest": "sha256:" + "e" * 64},
        {"record_id": "seed-record-2",
            "record_digest": "sha256:" + "c" * 64,
            "source_task_digest": "sha256:" + "b" * 64},
    ]
    source_bundles = [{"outcome_record": record} for record in seed_records]
    verified_source_calls: list[dict[str, Any]] = []

    def verify_bundle(**kwargs: Any) -> dict[str, Any]:
        verified_source_calls.append(kwargs)
        return dict(kwargs["bundle"])

    runner_calls: list[dict[str, Any]] = []
    closure_calls: list[dict[str, Any]] = []

    def run_attempt(**kwargs: Any) -> dict[str, Any]:
        runner_calls.append(kwargs)
        recheck = kwargs["preselection_history_recheck"]
        return {"source_task_digest": kwargs["qualification_context"][
            "target_task_digest"],
            "event_capture_payload": {"event_records": [{
                "event_kind": "history_prefix_recheck",
                "details": {key: value for key, value in recheck.items()
                    if key != "work_kind"}}]}}

    def verify_closure(**kwargs: Any) -> dict[str, Any]:
        closure_calls.append(kwargs)
        return {"evidence_id": kwargs["evidence_ref"]["evidence_id"],
            "evidence_digest": kwargs["evidence_ref"]["evidence_digest"],
            "verified": True,
            "bindings": dict(kwargs["expected_bindings"])}

    monkeypatch.setattr(feedback_contract,
        "verify_strategy_outcome_receipt_bundle", verify_bundle)
    monkeypatch.setattr(support_fit,
        "run_history_selected_support_fit_attempt", run_attempt)
    backing: dict[str, dict[str, Any]] = {}
    stores: list[_FakeStore] = []

    def factory() -> _FakeStore:
        store = _FakeStore(backing, Path("/tmp/static-seed-history-test"))
        stores.append(store)
        return store

    verifier: Any = lambda **_kwargs: {}
    result = run_static_seed_strategy_history_condition(
        protocol=_PROTOCOL,
        attempt_specs=_attempt_specs("relevant_experience_available"),
        static_history_receipt_bundles=source_bundles,
        **_static_seed_identity(verify_closure),
        store_factory=factory,
        feedback_trace_evidence_verifier=verifier,
        execution_evidence_verifier=verifier,
        outcome_evidence_verifier=verifier)

    assert len(runner_calls) == len(_TASKS)
    assert all(call["history_selection_inputs"]["history_records"] == [
        *seed_records] for call in runner_calls)
    assert all(call["preselection_history_recheck"]["prefix_digest"]
        == result["static_history_roster_digest"] for call in runner_calls)
    assert all(call["preselection_history_recheck"]["bundle_count"] == 3
        for call in runner_calls)
    assert len(verified_source_calls) == (len(_TASKS) + 1) * len(seed_records)
    assert len(closure_calls) == len(_TASKS) + 1
    assert all(call["expected_bindings"]["generation_closed"] is True
        and call["expected_bindings"]["independently_scored"] is True
        for call in closure_calls)
    assert result["history_policy"] == "static_seed"
    assert result["schema_version"] == (
        "sentientos.static_seed_strategy_history_condition_run:v1")
    assert result["learning_established"] is False
    assert result["static_history_record_digests"] == [
        row["record_digest"] for row in seed_records]
    assert result["static_history_bundle_digests"]
    assert result["unscored_workbench_seed_preflight"]["bundle_count"] == 2
    assert [row["static_history_record_count"]
        for row in result["stage_receipts"]] == [2] * len(_TASKS)
    assert [call["stage_id"] for call in cost_projector_calls] == _TASKS

    resumed = run_static_seed_strategy_history_condition(
        protocol=_PROTOCOL,
        attempt_specs=_attempt_specs("relevant_experience_available"),
        static_history_receipt_bundles=source_bundles,
        **_static_seed_identity(verify_closure),
        store_factory=factory,
        feedback_trace_evidence_verifier=verifier,
        execution_evidence_verifier=verifier,
        outcome_evidence_verifier=verifier)
    assert len(runner_calls) == len(_TASKS)
    assert resumed["static_history_roster_digest"] == result[
        "static_history_roster_digest"]
    assert all(row["action"] == "reloaded_verified_receipt"
        for row in resumed["stage_receipts"])

    mismatched_specs = _attempt_specs("relevant_experience_available")
    mismatched_specs[0]["record_id"] = "different-attempt-record"
    with pytest.raises(ValueError,
            match="static_seed_strategy_history_receipt_attempt_mismatch"):
        run_static_seed_strategy_history_condition(
            protocol=_PROTOCOL, attempt_specs=mismatched_specs,
            static_history_receipt_bundles=source_bundles,
            **_static_seed_identity(verify_closure),
            store_factory=factory,
            feedback_trace_evidence_verifier=verifier,
            execution_evidence_verifier=verifier,
            outcome_evidence_verifier=verifier)

    mismatched_specs = _attempt_specs("relevant_experience_available")
    mismatched_specs[0]["history_selection_inputs"][
        "procedure_archive_digest"] = "sha256:" + "b" * 64
    with pytest.raises(ValueError,
            match="static_seed_strategy_history_receipt_attempt_mismatch"):
        run_static_seed_strategy_history_condition(
            protocol=_PROTOCOL, attempt_specs=mismatched_specs,
            static_history_receipt_bundles=source_bundles,
            **_static_seed_identity(verify_closure),
            store_factory=factory,
            feedback_trace_evidence_verifier=verifier,
            execution_evidence_verifier=verifier,
            outcome_evidence_verifier=verifier)


def test_static_seed_arm_rejects_overlap_before_opening_target_store(
        monkeypatch: pytest.MonkeyPatch) -> None:
    source_bundle = {"outcome_record": {
        "record_id": "seed-record-1",
        "record_digest": "sha256:" + "d" * 64,
        "source_task_digest": _TASKS[0]}}
    monkeypatch.setattr(feedback_contract,
        "verify_strategy_outcome_receipt_bundle",
        lambda **kwargs: dict(kwargs["bundle"]))
    factory_calls = 0

    def verify_closure(**kwargs: Any) -> dict[str, Any]:
        return {"evidence_id": kwargs["evidence_ref"]["evidence_id"],
            "evidence_digest": kwargs["evidence_ref"]["evidence_digest"],
            "verified": True,
            "bindings": dict(kwargs["expected_bindings"])}

    def factory() -> _FakeStore:
        nonlocal factory_calls
        factory_calls += 1
        return _FakeStore({}, Path("/tmp/static-seed-history-test"))

    verifier: Any = lambda **_kwargs: {}
    with pytest.raises(ValueError,
            match="static_seed_strategy_history_roster_invalid"):
        run_static_seed_strategy_history_condition(
            protocol=_PROTOCOL,
            attempt_specs=_attempt_specs("relevant_experience_available"),
            static_history_receipt_bundles=[source_bundle],
            **_static_seed_identity(verify_closure),
            store_factory=factory,
            feedback_trace_evidence_verifier=verifier,
            execution_evidence_verifier=verifier,
            outcome_evidence_verifier=verifier)
    assert factory_calls == 0


def test_static_seed_arm_rejects_unclosed_generation_before_store_access(
        monkeypatch: pytest.MonkeyPatch) -> None:
    source_bundle = {"outcome_record": {
        "record_id": "seed-record-1",
        "record_digest": "sha256:" + "d" * 64,
        "source_task_digest": "sha256:" + "e" * 64}}
    monkeypatch.setattr(feedback_contract,
        "verify_strategy_outcome_receipt_bundle",
        lambda **kwargs: dict(kwargs["bundle"]))
    factory_calls = 0

    def factory() -> _FakeStore:
        nonlocal factory_calls
        factory_calls += 1
        return _FakeStore({}, Path("/tmp/static-seed-history-test"))

    def reject_closure(**kwargs: Any) -> dict[str, Any]:
        return {"evidence_id": kwargs["evidence_ref"]["evidence_id"],
            "evidence_digest": kwargs["evidence_ref"]["evidence_digest"],
            "verified": False,
            "bindings": dict(kwargs["expected_bindings"])}

    verifier: Any = lambda **_kwargs: {}
    with pytest.raises(ValueError,
            match="static_seed_strategy_history_generation_unclosed"):
        run_static_seed_strategy_history_condition(
            protocol=_PROTOCOL,
            attempt_specs=_attempt_specs("relevant_experience_available"),
            static_history_receipt_bundles=[source_bundle],
            **_static_seed_identity(reject_closure),
            store_factory=factory,
            feedback_trace_evidence_verifier=verifier,
            execution_evidence_verifier=verifier,
            outcome_evidence_verifier=verifier)
    assert factory_calls == 0


def test_static_seed_arm_rejects_seed_from_current_or_future_generation(
        monkeypatch: pytest.MonkeyPatch) -> None:
    source_bundle = {"outcome_record": {
        "record_id": "seed-record-1",
        "record_digest": "sha256:" + "d" * 64,
        "source_task_digest": "sha256:" + "e" * 64}}
    monkeypatch.setattr(feedback_contract,
        "verify_strategy_outcome_receipt_bundle",
        lambda **kwargs: dict(kwargs["bundle"]))
    factory_calls = 0

    def factory() -> _FakeStore:
        nonlocal factory_calls
        factory_calls += 1
        return _FakeStore({}, Path("/tmp/static-seed-history-test"))

    def verify_closure(**kwargs: Any) -> dict[str, Any]:
        return {"evidence_id": kwargs["evidence_ref"]["evidence_id"],
            "evidence_digest": kwargs["evidence_ref"]["evidence_digest"],
            "verified": True,
            "bindings": dict(kwargs["expected_bindings"])}

    identity = _static_seed_identity(verify_closure)
    identity["static_history_source_generation_index"] = 1
    verifier: Any = lambda **_kwargs: {}
    with pytest.raises(ValueError,
            match="static_seed_strategy_history_input_invalid"):
        run_static_seed_strategy_history_condition(
            protocol=_PROTOCOL,
            attempt_specs=_attempt_specs("relevant_experience_available"),
            static_history_receipt_bundles=[source_bundle],
            **identity,
            store_factory=factory,
            feedback_trace_evidence_verifier=verifier,
            execution_evidence_verifier=verifier,
            outcome_evidence_verifier=verifier)
    assert factory_calls == 0


def test_cumulative_closed_history_uses_only_contiguous_closed_generations(
        monkeypatch: pytest.MonkeyPatch) -> None:
    source_rows = []
    for index in range(2):
        source_rows.append({
            "source_protocol_id": f"source-protocol-{index}",
            "source_protocol_digest": "sha256:" + str(index + 1) * 64,
            "source_generation_id": f"generation-{index}",
            "source_generation_index": index,
            "scorer_revision_digest": "sha256:" + str(index + 3) * 64,
            "closure_evidence_ref": {
                "evidence_id": f"closure-{index}",
                "evidence_digest": "sha256:" + str(index + 5) * 64,
                "evidence_type": "closed_strategy_history_generation"},
            "receipt_bundles": [{"outcome_record": {
                "record_id": f"record-{index}",
                "record_digest": "sha256:" + str(index + 7) * 64,
                "source_task_digest": "sha256:" + str(index + 9) * 64}}],
        })

    monkeypatch.setattr(feedback_contract,
        "verify_strategy_outcome_receipt_bundle",
        lambda **kwargs: dict(kwargs["bundle"]))
    runner_calls: list[dict[str, Any]] = []

    def run_attempt(**kwargs: Any) -> dict[str, Any]:
        runner_calls.append(kwargs)
        recheck = kwargs["preselection_history_recheck"]
        return {"source_task_digest": kwargs["qualification_context"][
            "target_task_digest"],
            "event_capture_payload": {"event_records": [{
                "event_kind": "history_prefix_recheck",
                "details": {key: value for key, value in recheck.items()
                    if key != "work_kind"}}]}}

    monkeypatch.setattr(support_fit,
        "run_history_selected_support_fit_attempt", run_attempt)
    closure_calls: list[dict[str, Any]] = []

    def verify_closure(**kwargs: Any) -> dict[str, Any]:
        closure_calls.append(kwargs)
        return {"evidence_id": kwargs["evidence_ref"]["evidence_id"],
            "evidence_digest": kwargs["evidence_ref"]["evidence_digest"],
            "verified": True,
            "bindings": dict(kwargs["expected_bindings"])}

    backing: dict[str, dict[str, Any]] = {}
    verifier: Any = lambda **_kwargs: {}
    result = run_cumulative_closed_generation_strategy_history_condition(
        protocol=_PROTOCOL,
        attempt_specs=_attempt_specs("relevant_experience_available"),
        closed_history_generations=source_rows,
        target_generation_index=2,
        history_generation_closure_verifier=verify_closure,
        store_factory=lambda: _FakeStore(backing,
            Path("/tmp/cumulative-closed-history-test")),
        feedback_trace_evidence_verifier=verifier,
        execution_evidence_verifier=verifier,
        outcome_evidence_verifier=verifier)

    assert result["history_policy"] == "cumulative_closed_generations"
    assert [row["source_generation_index"]
        for row in result["closed_history_generations"]] == [0, 1]
    assert len(runner_calls) == len(_TASKS)
    assert all(len(call["history_selection_inputs"]["history_records"]) == 2
        for call in runner_calls)
    assert all(call["preselection_history_recheck"]["bundle_count"] == 4
        for call in runner_calls)
    assert len(closure_calls) == (len(_TASKS) + 1) * 2


def test_cumulative_closed_history_rejects_generation_gap_before_store(
        monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(feedback_contract,
        "verify_strategy_outcome_receipt_bundle",
        lambda **kwargs: dict(kwargs["bundle"]))
    source = {
        "source_protocol_id": "source-protocol-1",
        "source_protocol_digest": "sha256:" + "1" * 64,
        "source_generation_id": "generation-1",
        "source_generation_index": 1,
        "scorer_revision_digest": "sha256:" + "3" * 64,
        "closure_evidence_ref": {
            "evidence_id": "closure-1",
            "evidence_digest": "sha256:" + "5" * 64,
            "evidence_type": "closed_strategy_history_generation"},
        "receipt_bundles": [{"outcome_record": {
            "record_id": "record-1",
            "record_digest": "sha256:" + "7" * 64,
            "source_task_digest": "sha256:" + "9" * 64}}],
    }
    factory_calls = 0

    def factory() -> _FakeStore:
        nonlocal factory_calls
        factory_calls += 1
        return _FakeStore({}, Path("/tmp/cumulative-closed-history-test"))

    verifier: Any = lambda **_kwargs: {}
    with pytest.raises(ValueError,
            match="cumulative_closed_history_generation_sequence_invalid"):
        run_cumulative_closed_generation_strategy_history_condition(
            protocol=_PROTOCOL,
            attempt_specs=_attempt_specs("relevant_experience_available"),
            closed_history_generations=[source], target_generation_index=2,
            history_generation_closure_verifier=verifier,
            store_factory=factory,
            feedback_trace_evidence_verifier=verifier,
            execution_evidence_verifier=verifier,
            outcome_evidence_verifier=verifier)
    assert factory_calls == 0


def test_cumulative_closed_history_rejects_unverified_source_before_store(
        monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(feedback_contract,
        "verify_strategy_outcome_receipt_bundle",
        lambda **kwargs: dict(kwargs["bundle"]))
    source = {
        "source_protocol_id": "source-protocol-0",
        "source_protocol_digest": "sha256:" + "1" * 64,
        "source_generation_id": "generation-0",
        "source_generation_index": 0,
        "scorer_revision_digest": "sha256:" + "3" * 64,
        "closure_evidence_ref": {
            "evidence_id": "closure-0",
            "evidence_digest": "sha256:" + "5" * 64,
            "evidence_type": "closed_strategy_history_generation"},
        "receipt_bundles": [{"outcome_record": {
            "record_id": "record-0",
            "record_digest": "sha256:" + "7" * 64,
            "source_task_digest": "sha256:" + "9" * 64}}],
    }
    factory_calls = 0

    def factory() -> _FakeStore:
        nonlocal factory_calls
        factory_calls += 1
        return _FakeStore({}, Path("/tmp/cumulative-closed-history-test"))

    def reject_closure(**kwargs: Any) -> dict[str, Any]:
        return {"evidence_id": kwargs["evidence_ref"]["evidence_id"],
            "evidence_digest": kwargs["evidence_ref"]["evidence_digest"],
            "verified": False,
            "bindings": dict(kwargs["expected_bindings"])}

    verifier: Any = lambda **_kwargs: {}
    with pytest.raises(ValueError,
            match="static_seed_strategy_history_generation_unclosed"):
        run_cumulative_closed_generation_strategy_history_condition(
            protocol=_PROTOCOL,
            attempt_specs=_attempt_specs("relevant_experience_available"),
            closed_history_generations=[source], target_generation_index=1,
            history_generation_closure_verifier=reject_closure,
            store_factory=factory,
            feedback_trace_evidence_verifier=verifier,
            execution_evidence_verifier=verifier,
            outcome_evidence_verifier=verifier)
    assert factory_calls == 0
