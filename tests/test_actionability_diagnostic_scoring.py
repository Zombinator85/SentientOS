from __future__ import annotations

import json
import copy

import pytest

from sentientos.local_model_authority import digest_payload
from sentientos.objective_task_family_registry import (
    ROOTLESS_INTEGER_AFFINE_SECOND_RULE_TASK_FAMILY,
)
from sentientos.developmental_history_intervention_experiment import (
    DevelopmentalExperimentStore,
)
from sentientos import governed_local_model_invocation
from work import actionability_diagnostic_scoring as actionability
from work.actionability_diagnostic_scoring import (
    ActionabilityScoringError, ActionabilityGovernedModelInvoker,
    _actionability_receipt_verification_kwargs,
    score_actionability_response,
    build_actionability_diagnostic_cases,
    rebuild_actionability_condition_request,
    verify_actionability_diagnostic_case_set,
    prepare_actionability_candidate_previews,
    verify_actionability_candidate_preparation,
)

pytestmark = pytest.mark.no_legacy_skip


def _digest(value: object) -> str:
    return "sha256:" + digest_payload(value)


def _case(condition: str, *, relation: dict[str, int] | None,
        candidate_context: str | None = "ctx_" + "a" * 64,
        provenance: str | None = "verified_source_feedback_candidate"):
    source_digest = _digest({"source": "verified"}) if relation is not None else None
    relation_nonce = "d" * 64 if relation is not None else None
    body = {
        "schema_version": "sentientos.actionability_diagnostic_case:v1",
        "condition_id": condition,
        "task_digest": _digest({"task": "target"}),
        "target_recurrence_context_id": "ctx_" + "a" * 64,
        "candidate_available": relation is not None,
        "candidate_digest": _digest({"candidate_strategy": "opaque"})
            if relation is not None else None,
        "candidate_source_digest": source_digest,
        "candidate_context_id": candidate_context if relation is not None else None,
        "candidate_provenance": provenance if relation is not None else None,
        "candidate_relation": relation,
        "candidate_relation_commitment": _digest({
            "schema_version": "sentientos.candidate_relation_commitment:v1",
            "nonce": relation_nonce, "relation": relation})
            if relation is not None else None,
        "candidate_relation_commitment_nonce": relation_nonce,
        "probe_roster_digest": _digest([7, 8, 9]),
        "target_answer_key_digest": _digest([23, 26, 29]),
    }
    return {**body, "case_digest": _digest(body)}


def _score(condition: str, *, relation: dict[str, int] | None,
        candidate_context: str | None = "ctx_" + "a" * 64,
        provenance: str | None = "verified_source_feedback_candidate",
        applicability: str, reason: str,
        conditional: list[int | None], final: list[int | None],
        response_request_digest: str | None = None):
    task_digest = _digest({"task": "target"})
    raw = json.dumps({
        "candidate_applicability": applicability,
        "applicability_reason_code": reason,
        "candidate_conditional_predictions": conditional,
        "final_answers": final,
        "confidence_basis_points": [5000 if value is not None else None
            for value in final],
        "inferred_relation": None,
    }, sort_keys=True, separators=(",", ":"))
    request_digest = _digest({"request": condition})
    return score_actionability_response(response_text=raw,
        response_digest=_digest({"output": raw}),
        response_request_digest=(response_request_digest or request_digest),
        expected_request_digest=request_digest, task_digest=task_digest,
        probe_inputs=(7, 8, 9), target_answers=(23, 26, 29),
        case=_case(condition, relation=relation,
            candidate_context=candidate_context, provenance=provenance))


class _PreparedRequest:
    def __init__(self, *, prompt: str, active_model_identity: dict[str, str],
            request_args: dict[str, object]):
        self.prompt = prompt
        self.active_model_identity = active_model_identity
        self.request_args = request_args

    def to_receipt_request_dict(self):
        semantic = {
            **self.request_args,
            "prompt_digest": digest_payload({"prompt": self.prompt}),
            "active_model_identity": self.active_model_identity,
        }
        request_digest = digest_payload(semantic)
        return {
            **semantic,
            "request_digest": request_digest,
            "request_id": "lmreq-" + request_digest[:24],
            "raw_prompt_stored": False,
            "ephemeral_prompt_handling": "raw prompt used only for immediate local backend call",
        }


def _preparation_fixture():
    task_digest = _digest({"task": "target"})
    target_context = "ctx_" + "a" * 64
    task_family_id = ROOTLESS_INTEGER_AFFINE_SECOND_RULE_TASK_FAMILY
    matching_digest = _digest({"strategy": "matching"})
    matching = {
        "schema_version": "sentientos.accumulated_integer_affine_strategy_compact:v9",
        "task_family_id": task_family_id,
        "history_task_family_ids": [task_family_id],
        "relation": "output = 3 * input + 2",
        "scope": {"task_family_id": task_family_id},
        "descriptive_evidence": {"strategy_digest": matching_digest},
    }
    wrong_digest = _digest({"strategy": "wrong"})
    wrong = {**matching,
        "relation": "output = 3 * input + 3",
        "descriptive_evidence": {"strategy_digest": wrong_digest}}
    other_digest = _digest({"strategy": "other-context"})
    other_context = {**matching,
        "relation": "output = 4 * input - 5",
        "descriptive_evidence": {"strategy_digest": other_digest}}
    included_context = {
        "task_family_accumulated_candidate_strategy": matching,
        "instruction": "diagnostic task",
        "developmental_history": [],
    }
    omitted_context = {
        "instruction": "diagnostic task",
        "developmental_history": [],
    }
    identity = {"model": "fixture-model"}
    target_model = _digest(identity)
    upstream = {"objective_task_plan_digest": _digest({"plan": "v4"})}
    semantic = {
        "purpose": "resident_developmental_interpretation",
        "caller": "resident-owner",
        "correlation_id": "preview:included",
        "lifecycle_phase": "experiment",
        "expected_output_format": "json",
        "budget": {"max_input_chars": 8000, "max_output_chars": 4000,
            "max_new_tokens": 512, "timeout_seconds": 30.0,
            "max_calls_per_correlation": 1},
        "upstream_evidence": upstream,
        "linkage": {"task_digest": task_digest},
        "structured_output_schema": {"type": "object"},
    }
    pair = {
        "schema_version": "sentientos.objective_strategy_inclusion_prompt_pair_preview:v3",
        "task_digest": task_digest,
        "task_family_id": task_family_id,
        "strategy_digest": matching_digest,
        "history_record_ids": ["devrec-source-feedback"],
        "history_record_digests": [_digest({"record": "source-feedback"})],
        "history_set_digest": _digest({"record_ids": ["devrec-source-feedback"],
            "record_digests": [_digest({"record": "source-feedback"})]}),
        "target_model_identity_digest": target_model,
        "pair_preview_digest": _digest({"pair": "preview"}),
        "snapshot_id": "snapshot-fixture",
        "snapshot_digest": _digest({"snapshot": "fixture"}),
        "response_schema_version":
            "sentientos.integer_prediction_response_actionability_diagnostic:v4",
        "recurrence_context_id": target_context,
        "recurrence_context_status": "stable",
        "target_recurrence_context_id": target_context,
        "included_prompt": json.dumps(included_context, sort_keys=True,
            separators=(",", ":")),
        "omitted_prompt": json.dumps(omitted_context, sort_keys=True,
            separators=(",", ":")),
        "request_semantics_by_arm": {
            "strategy_included": semantic,
            "strategy_omitted": {**semantic,
                "correlation_id": "preview:omitted",
                "upstream_evidence": upstream},
        },
        "probe_binding_digests": [_digest({
            "schema_version": "sentientos.objective_probe_binding:v1",
            "task_digest": task_digest, "probe_index": index,
            "probe_input": value})
            for index, value in enumerate((7, 8, 9))],
        "inference_performed": False,
        "learning_established": False,
        "authority": False,
        "prompt_pair_owner_composition_verified": True,
    }
    out_context_id = "ctx_" + "b" * 64
    out_context_pair = {
        "schema_version": pair["schema_version"],
        "task_digest": _digest({"task": "other-context"}),
        "task_family_id": pair["task_family_id"],
        "strategy_digest": other_digest,
        "target_model_identity_digest": target_model,
        "snapshot_id": pair.get("snapshot_id"),
        "snapshot_digest": pair.get("snapshot_digest"),
        "history_set_digest": pair.get("history_set_digest"),
        "pair_preview_digest": _digest({"pair": "other-context-preview"}),
        "recurrence_context_id": out_context_id,
        "recurrence_context_status": "stable",
        "strategy_evidence_summary": {
            "strategy_digest": other_digest,
            "supporting_evidence_regime": "verified_source_evaluator_feedback",
            "relation_withheld": True,
            "supporting_answer_values_withheld": True},
        "included_prompt": json.dumps({
            "task_family_accumulated_candidate_strategy": other_context,
            "instruction": "diagnostic task"}, sort_keys=True,
            separators=(",", ":")),
        "prompt_pair_owner_composition_verified": True,
        "inference_performed": False,
        "learning_established": False,
        "authority": False,
    }
    source_digest = _digest({"source": "verified-source"})
    feedback_digest = _digest({"feedback": "verified-source-feedback"})
    source_rows = [{"probe_input": value, "observed_answer": 3 * value + 2,
        "evaluator_correct": True, "abstained": False,
        "source_feedback_digest": feedback_digest}
        for value in (7, 8, 9)]
    source_bindings = [{
        "record_id": pair["history_record_ids"][0],
        "record_digest": pair["history_record_digests"][0],
        "source_fact_id": "source-fact-1",
        "source_task_digest": _digest({"task": "source"}),
        "source_run_digest": _digest({"run": "source"}),
        "source_score_digest": _digest({"score": "source"}),
        "source_feedback_digest": feedback_digest,
        "task_family_id": task_family_id,
        "source_recurrence_context_id": target_context,
        "source_recurrence_context_status": "stable"}]
    negative_control = {"multiplier": 3, "offset": 3,
        "support_input_range": [7, 9]}
    wrong_digest = _digest({"negative_control": negative_control,
        "source_strategy_digest": matching_digest})
    wrong["descriptive_evidence"]["strategy_digest"] = wrong_digest
    wrong_source_digest = _digest({
        "history_set_digest": pair["history_set_digest"],
        "source_feedback_rows_digest": _digest(source_rows),
        "source_feedback_digests": [feedback_digest],
        "source_task_digest": source_bindings[0]["source_task_digest"],
        "matching_strategy_digest": matching_digest,
        "negative_control_digest": _digest(negative_control)})
    out_context_source_digest = _digest({
        "owner_pair_preview_digest": out_context_pair["pair_preview_digest"],
        "strategy_digest": other_digest,
        "recurrence_context_id": out_context_id,
        "history_set_digest": out_context_pair["history_set_digest"]})
    bindings = {
        "matching_candidate": {
            "target_recurrence_context_id": target_context,
            "candidate_context_id": target_context,
            "candidate_digest": matching_digest,
            "candidate_source_digest": source_digest,
            "candidate_provenance": "verified_source_feedback_candidate"},
        "wrong_candidate": {
            "target_recurrence_context_id": target_context,
            "candidate_context_id": target_context,
            "candidate_digest": wrong_digest,
            "candidate_source_digest": wrong_source_digest,
            "candidate_provenance": "registered_affine_negative_control"},
        "out_of_context_candidate": {
            "target_recurrence_context_id": target_context,
            "candidate_context_id": out_context_id,
            "candidate_digest": other_digest,
            "candidate_source_digest": out_context_source_digest,
            "candidate_provenance": "verified_source_feedback_candidate"},
        "candidate_absent": {
            "target_recurrence_context_id": target_context,
            "candidate_context_id": None, "candidate_digest": None,
            "candidate_source_digest": None, "candidate_provenance": None},
    }
    candidates = {
        "matching_candidate": matching,
        "wrong_candidate": wrong,
        "out_of_context_candidate": other_context,
        "candidate_absent": None,
    }
    source_feedback_evidence = {
        "schema_version": "sentientos.owner_actionability_source_feedback:v1",
        "rows": source_rows,
        "source_record_bindings": source_bindings}
    return pair, out_context_pair, candidates, bindings, identity, source_feedback_evidence


def test_packet_bound_governed_invoker_allows_each_frozen_request_once(
        tmp_path):
    identity = {"engine": "ollama", "model": "fixture-model"}
    request = _PreparedRequest(prompt="frozen prompt",
        active_model_identity=identity, request_args={
            "purpose": "resident_developmental_history_intervention_experiment",
            "caller": "diagnostic", "correlation_id": "call-1",
            "lifecycle_phase": "runtime", "expected_output_format": "json",
            "budget": {"max_input_chars": 1000, "max_output_chars": 4000,
                "max_new_tokens": 512, "timeout_seconds": 30.0,
                "max_calls_per_correlation": 1},
            "upstream_evidence": {}, "linkage": {"condition_id": "matching_candidate"},
            "structured_output_schema": {"type": "object"},
        })
    expected = request.to_receipt_request_dict()

    class GovernedInvoker:
        calls = 0

        def build_request(self, **_kwargs):
            return request

        def invoke(self, _request, **_kwargs):
            self.calls += 1
            return "persisted-receipt"

    inner = GovernedInvoker()
    tmp_path.chmod(0o700)
    adapter = ActionabilityGovernedModelInvoker(invoker=inner,
        runtime_root=tmp_path, active_model_identity=identity,
        expected_requests=[expected])

    rebuilt = adapter.build_request()
    assert rebuilt.to_receipt_request_dict() == expected
    assert adapter.invoke(rebuilt, persist=True,
        include_output_in_receipt=True) == "persisted-receipt"
    assert inner.calls == 1
    with pytest.raises(ActionabilityScoringError,
            match="actionability_governed_invoker_request_out_of_scope"):
        adapter.invoke(rebuilt, persist=True,
            include_output_in_receipt=True)
    assert inner.calls == 1


def _persistable_actionability_packet(tmp_path, monkeypatch):
    context_ids = ("ctx_" + "a" * 64, "ctx_" + "b" * 64)
    contexts = {
        context_id: {
            "preparation": {}, "case_set": {}, "probe_inputs": [],
            "target_answers": [],
            "expected_owner_pair_preview_digest": _digest({"pair": index}),
            "expected_task_digest": _digest({"task": index}),
            "expected_out_of_context_owner_pair_preview_digest": _digest(
                {"out_of_context_pair": index}),
            "source_private_task_plan_digest": _digest({"source_plan": index}),
            "context_selection_evidence": {},
        }
        for index, context_id in enumerate(context_ids)
    }
    plan = {
        "schema_version": "sentientos.actionability_diagnostic_execution_plan:v1",
        "implementation_source_bundle": {},
        "invocations": [{
            "ordinal": 0,
            "context_id": context_ids[0],
            "condition_id": "matching_candidate",
            "request_digest": _digest({"request": 0}),
            "prompt_digest": _digest({"prompt": 0}),
        }],
    }
    monkeypatch.setattr(actionability,
        "verify_actionability_implementation_source_bundle",
        lambda *_args, **_kwargs: None)
    monkeypatch.setattr(actionability,
        "build_actionability_diagnostic_execution_plan",
        lambda **_kwargs: plan)

    store = DevelopmentalExperimentStore(tmp_path)
    packet = store.persist_actionability_execution_packet(
        plan=plan, contexts=contexts)
    return store, packet, plan


def test_frozen_packet_claim_is_durable_and_cannot_be_retried(
        tmp_path, monkeypatch):
    store, packet, _plan = _persistable_actionability_packet(
        tmp_path, monkeypatch)
    assert packet == store.load_actionability_execution_packet(
        packet["packet_digest"])
    assert packet["inference_performed"] is False
    assert store.actionability_condition_state(
        packet_digest=packet["packet_digest"], ordinal=0)["status"] == (
            "not_started")

    claim = store.claim_actionability_condition(
        packet_digest=packet["packet_digest"], ordinal=0)
    assert claim["invoke_once"] is True
    assert store.actionability_condition_state(
        packet_digest=packet["packet_digest"], ordinal=0)["status"] == (
            "claimed_without_receipt")
    with pytest.raises(ValueError, match="already_claimed"):
        store.claim_actionability_condition(
            packet_digest=packet["packet_digest"], ordinal=0)


def test_claim_reconciliation_requires_one_verified_receipt_and_binds_it(
        tmp_path, monkeypatch):
    store, packet, plan = _persistable_actionability_packet(
        tmp_path, monkeypatch)
    packet_digest = packet["packet_digest"]
    store.claim_actionability_condition(packet_digest=packet_digest, ordinal=0)
    request_digest = plan["invocations"][0]["request_digest"].removeprefix(
        "sha256:")
    prompt_digest = plan["invocations"][0]["prompt_digest"].removeprefix(
        "sha256:")
    receipt_digest = "1" * 64
    receipt = {
        "status": "admitted_completed",
        "fallback_occurred": False,
        "output_truncated": False,
        "effects": {"local_model_inference": True},
        "output_text": "fixture response",
        "output_digest": "2" * 64,
        "receipt_digest": receipt_digest,
        "receipt_id": "lmrec-" + receipt_digest[:24],
        "request": {
            "request_id": "lmreq-" + request_digest[:24],
            "request_digest": request_digest,
            "prompt_digest": prompt_digest,
        },
    }
    monkeypatch.setattr(governed_local_model_invocation, "validate_receipt",
        lambda *_args, **_kwargs: (True, []))

    with pytest.raises(ValueError,
            match="actionability_condition_recovery_ambiguous_or_missing"):
        store.reconcile_actionability_condition(packet_digest=packet_digest,
            ordinal=0, verified_receipt_candidates=[])
    with pytest.raises(ValueError,
            match="actionability_condition_recovery_ambiguous_or_missing"):
        store.reconcile_actionability_condition(packet_digest=packet_digest,
            ordinal=0, verified_receipt_candidates=[receipt, receipt])
    assert store.actionability_condition_state(
        packet_digest=packet_digest, ordinal=0)["status"] == (
            "claimed_without_receipt")

    completed = store.reconcile_actionability_condition(
        packet_digest=packet_digest, ordinal=0,
        verified_receipt_candidates=[receipt])
    assert completed["status"] == "completed"
    assert completed["result"]["receipt_binding"] == {
        "receipt_id": receipt["receipt_id"],
        "receipt_digest": receipt_digest,
        "request_id": receipt["request"]["request_id"],
        "request_digest": request_digest,
        "output_digest": receipt["output_digest"],
        "prompt_digest": prompt_digest,
    }


def test_prepared_condition_claims_once_and_persists_only_verified_fixture_receipt(
        monkeypatch):
    context_id = "ctx_" + "a" * 64
    preview_digest = _digest({"owner_pair_preview": "fixture"})
    task_digest = _digest({"task": "fixture"})
    preparation_digest = _digest({"preparation": "fixture"})
    case_set_digest = _digest({"case_set": "fixture"})
    request_digest = "3" * 64
    prompt_digest = "4" * 64
    request_id = "lmreq-" + request_digest[:24]
    preparation = {
        "preparation_digest": preparation_digest,
        "target_recurrence_context_id": context_id,
        "conditions": {"matching_candidate": {
            "request_digest": "sha256:" + request_digest,
            "prompt_digest": "sha256:" + prompt_digest,
        }},
    }
    request_payload = {
        "request_id": request_id,
        "request_digest": request_digest,
        "prompt_digest": prompt_digest,
    }
    context_packet = {
        "preparation": preparation,
        "case_set": {"case_set_digest": case_set_digest},
        "expected_owner_pair_preview_digest": preview_digest,
    }
    invocation_row = {
        "ordinal": 0,
        "context_id": context_id,
        "condition_id": "matching_candidate",
        "preparation_digest": preparation_digest,
        "case_set_digest": case_set_digest,
        "request_digest": "sha256:" + request_digest,
        "prompt_digest": "sha256:" + prompt_digest,
    }
    packet = {
        "plan": {
            "implementation_source_bundle": {},
            "contexts": {context_id: {
                "owner_pair_preview_digest": preview_digest,
                "task_digest": task_digest,
            }},
            "invocations": [invocation_row],
        },
        "contexts": {context_id: context_packet},
    }
    receipt_digest = "5" * 64
    receipt = {
        "receipt_id": "lmrec-" + receipt_digest[:24],
        "receipt_digest": receipt_digest,
        "request": request_payload,
        "status": "admitted_completed",
        "fallback_occurred": False,
        "output_truncated": False,
        "effects": {"local_model_inference": True},
        "output_text": "fixture response",
        "output_digest": "6" * 64,
    }

    class Request:
        @staticmethod
        def to_receipt_request_dict():
            return request_payload

    class Invocation:
        @staticmethod
        def to_dict(*, include_output):
            assert include_output is True
            return receipt

    class Store:
        def __init__(self):
            self.claim_count = 0
            self.completions = []

        @staticmethod
        def load_actionability_execution_packet(_packet_digest):
            return packet

        def actionability_condition_state(self, **_kwargs):
            return {"status": "not_started"}

        def claim_actionability_condition(self, **_kwargs):
            self.claim_count += 1
            if self.claim_count > 1:
                raise ValueError("already claimed")
            return {"invoke_once": True}

        def complete_actionability_condition(self, **kwargs):
            self.completions.append(kwargs["verified_receipt"])
            return {"status": "completed"}

    class Invoker:
        def __init__(self):
            self.invoke_count = 0

        def invoke(self, _request, **kwargs):
            assert kwargs == {"persist": True,
                "include_output_in_receipt": True}
            self.invoke_count += 1
            return Invocation()

        @staticmethod
        def verify_persisted_invocation_receipt(*_args, **_kwargs):
            return receipt

    monkeypatch.setattr(actionability,
        "verify_actionability_candidate_preparation",
        lambda *_args, **_kwargs: None)
    monkeypatch.setattr(actionability,
        "verify_actionability_implementation_source_bundle",
        lambda *_args, **_kwargs: None)
    monkeypatch.setattr(actionability,
        "rebuild_actionability_condition_request",
        lambda **_kwargs: Request())
    monkeypatch.setattr(actionability,
        "_actionability_receipt_verification_kwargs",
        lambda **_kwargs: {"expected_request_id": request_id})

    store = Store()
    invoker = Invoker()
    verified = actionability.invoke_prepared_actionability_condition(
        preparation=preparation, condition_id="matching_candidate",
        expected_owner_pair_preview_digest=preview_digest,
        expected_task_digest=task_digest, invoker=invoker, store=store,
        packet_digest="sha256:" + "a" * 64, ordinal=0)
    assert verified == receipt
    assert invoker.invoke_count == 1
    assert store.claim_count == 1
    assert store.completions == [receipt]

    with pytest.raises(ActionabilityScoringError,
            match="actionability_condition_claim_failed"):
        actionability.invoke_prepared_actionability_condition(
            preparation=preparation, condition_id="matching_candidate",
            expected_owner_pair_preview_digest=preview_digest,
            expected_task_digest=task_digest, invoker=invoker, store=store,
            packet_digest="sha256:" + "a" * 64, ordinal=0)
    assert invoker.invoke_count == 1


def _packet_executor_fixture(*, initial_states=None):
    context_ids = ("ctx_" + "a" * 64, "ctx_" + "b" * 64)
    conditions = ["matching_candidate", "wrong_candidate",
        "out_of_context_candidate", "candidate_absent"]
    contexts = {
        context_id: {
            "preparation": {},
            "expected_owner_pair_preview_digest": _digest({"pair": index}),
            "expected_task_digest": _digest({"task": index}),
        }
        for index, context_id in enumerate(context_ids)
    }
    invocations = []
    for context_index, context_id in enumerate(context_ids):
        order = conditions if context_index == 0 else list(reversed(conditions))
        for condition_id in order:
            invocations.append({"ordinal": len(invocations),
                "context_id": context_id, "condition_id": condition_id})
    packet = {"plan": {"invocations": invocations}, "contexts": contexts}
    states = dict(initial_states or {})

    class Store:
        @staticmethod
        def load_actionability_execution_packet(*_args, **_kwargs):
            return packet

        @staticmethod
        def actionability_condition_state(*, ordinal, **_kwargs):
            return {"status": states.get(ordinal, "not_started")}

        @staticmethod
        def claim_actionability_condition(**_kwargs):
            raise AssertionError("patched executor must not call store claim")

        @staticmethod
        def complete_actionability_condition(**_kwargs):
            raise AssertionError("patched executor must not complete receipts")

    class Invoker:
        @staticmethod
        def invoke(*_args, **_kwargs):
            raise AssertionError("patched executor must not invoke a model")

        @staticmethod
        def verify_persisted_invocation_receipt(*_args, **_kwargs):
            raise AssertionError("patched executor must not verify a receipt")

    return Store(), packet, states, {context_id: Invoker()
        for context_id in context_ids}


def test_packet_executor_resumes_completed_rows_and_stops_for_reconciliation(
        monkeypatch):
    store, _packet, states, invokers = _packet_executor_fixture(
        initial_states={0: "completed"})
    invoked_ordinals = []

    def fake_invoke(**kwargs):
        ordinal = kwargs["ordinal"]
        invoked_ordinals.append(ordinal)
        states[ordinal] = "completed"

    monkeypatch.setattr(actionability,
        "invoke_prepared_actionability_condition", fake_invoke)
    result = actionability.execute_actionability_diagnostic_packet(
        store=store, packet_digest="sha256:" + "a" * 64,
        invokers_by_context=invokers)
    assert invoked_ordinals == list(range(1, 8))
    assert result["planned_invocation_count"] == 8
    assert result["completed_invocation_count"] == 8
    assert result["new_invocation_count"] == 7

    blocked_store, _packet, _states, blocked_invokers = (
        _packet_executor_fixture(initial_states={0: "claimed_without_receipt"}))
    monkeypatch.setattr(actionability,
        "invoke_prepared_actionability_condition",
        lambda **_kwargs: pytest.fail("unresolved claims must not be retried"))
    with pytest.raises(ActionabilityScoringError,
            match="actionability_packet_executor_requires_receipt_reconciliation"):
        actionability.execute_actionability_diagnostic_packet(
            store=blocked_store, packet_digest="sha256:" + "a" * 64,
            invokers_by_context=blocked_invokers)


def test_rootless_receipt_verification_requires_packet_bound_adapter():
    identity = {"engine": "ollama", "model": "fixture-model"}
    request = _PreparedRequest(prompt="frozen prompt",
        active_model_identity=identity, request_args={
            "purpose": "resident_developmental_history_intervention_experiment",
            "caller": "diagnostic", "correlation_id": "call-2",
            "lifecycle_phase": "runtime", "expected_output_format": "json",
            "budget": {"max_input_chars": 1000, "max_output_chars": 4000,
                "max_new_tokens": 512, "timeout_seconds": 30.0,
                "max_calls_per_correlation": 1},
            "upstream_evidence": {}, "linkage": {"condition_id": "candidate_absent"},
            "structured_output_schema": {"type": "object"},
        })
    payload = request.to_receipt_request_dict()

    class PacketBoundAdapter:
        actionability_receipt_mode = "rootless_governed_local_v1"

    expectations = _actionability_receipt_verification_kwargs(
        request_payload=payload, invoker=PacketBoundAdapter())
    assert expectations == {
        "expected_request_id": payload["request_id"],
        "expected_request_digest": payload["request_digest"],
        "expected_active_model_identity": identity,
    }

    with pytest.raises(ActionabilityScoringError,
            match="actionability_condition_serving_binding_missing"):
        _actionability_receipt_verification_kwargs(
            request_payload=payload, invoker=object())


def test_actionability_source_bundle_rechecks_current_local_sources():
    bundle = actionability.capture_actionability_implementation_source()

    actionability.verify_actionability_implementation_source_bundle(
        bundle, require_current_source=True)
    paths = {row["path"] for row in bundle["files"]}
    assert "work/actionability_diagnostic_scoring.py" in paths
    assert "scripts/run_actionability_diagnostic_packet.py" in paths
    assert "work/actionability_packet_runner.py" in paths


def test_context_selection_manifest_is_prospective_and_round_trips_exactly():
    context_ids = {"ctx_" + "a" * 64, "ctx_" + "b" * 64}
    context_plans = {context_id: _digest({"plan": index})
        for index, context_id in enumerate(sorted(context_ids))}
    body = {
        "schema_version": "sentientos.actionability_context_selection_manifest:v2",
        "selection_basis": "prospective_fresh_pair_before_inference",
        "contexts": {
            context_id: {
                "selection_role": role,
                "source_recurrence_context_id": context_id,
                "source_private_task_plan_digest": context_plans[context_id],
            }
            for context_id, role in zip(sorted(context_ids),
                ("context_a", "context_b"))
        },
    }
    manifest = {**body, "manifest_digest": _digest(body)}

    evidence = actionability.validate_actionability_context_selection_manifest(
        manifest, expected_context_ids=context_ids,
        expected_context_plan_digests=context_plans)
    assert {row["selection_role"] for row in evidence.values()} == {
        "context_a", "context_b"}
    assert all(row["evidence_posture"] ==
        "prospective_preflight_task_binding_verified"
        for row in evidence.values())
    actionability._verify_context_selection_evidence_roster(evidence)

    mismatched_plans = dict(context_plans)
    mismatched_plans[sorted(context_ids)[0]] = _digest({"plan": "different"})
    with pytest.raises(ActionabilityScoringError,
            match="actionability_context_selection_manifest_row_invalid"):
        actionability.validate_actionability_context_selection_manifest(
            manifest, expected_context_ids=context_ids,
            expected_context_plan_digests=mismatched_plans)


def test_execution_plan_binds_two_disjoint_contexts_and_eight_requests(
        monkeypatch):
    context_ids = ("ctx_" + "a" * 64, "ctx_" + "b" * 64)
    context_plans = {context_id: _digest({"private_plan": index})
        for index, context_id in enumerate(context_ids)}
    manifest_body = {
        "schema_version": "sentientos.actionability_context_selection_manifest:v2",
        "selection_basis": "prospective_fresh_pair_before_inference",
        "contexts": {
            context_id: {
                "selection_role": f"context_{chr(97 + index)}",
                "source_recurrence_context_id": context_id,
                "source_private_task_plan_digest": context_plans[context_id],
            }
            for index, context_id in enumerate(context_ids)
        },
    }
    selection_evidence = actionability.validate_actionability_context_selection_manifest(
        {**manifest_body, "manifest_digest": _digest(manifest_body)},
        expected_context_ids=set(context_ids),
        expected_context_plan_digests=context_plans)
    records = {}
    for index, context_id in enumerate(context_ids):
        records[context_id] = {
            "task_digest": _digest({"task": index}),
            "history_digest": _digest({"history": index}),
            "matching_candidate_digest": _digest({"candidate": index}),
            "pair_digest": _digest({"pair": index}),
            "out_pair_digest": _digest({"out_pair": index}),
            "preparation_digest": _digest({"preparation": index}),
            "case_set_digest": _digest({"case_set": index}),
            "source_private_task_plan_digest": context_plans[context_id],
            "probe_inputs": [10 + index * 10, 11 + index * 10,
                12 + index * 10],
            "target_answers": [101 + index * 10, 102 + index * 10,
                103 + index * 10],
        }

    contexts = {}
    conditions = ["matching_candidate", "wrong_candidate",
        "out_of_context_candidate", "candidate_absent"]
    for index, context_id in enumerate(context_ids):
        other_id = context_ids[1 - index]
        record = records[context_id]
        other = records[other_id]
        cases = {}
        prepared_conditions = {}
        for condition in conditions:
            case = {"case_digest": _digest({"condition": condition,
                "context": context_id})}
            if condition == "matching_candidate":
                case["candidate_digest"] = record[
                    "matching_candidate_digest"]
            cases[condition] = case
            prepared_conditions[condition] = {
                "request_digest": _digest({"request": condition,
                    "context": context_id}),
                "prompt_digest": _digest({"prompt": condition,
                    "context": context_id}),
            }
        preparation = {
            "preparation_digest": record["preparation_digest"],
            "task_family_id": ROOTLESS_INTEGER_AFFINE_SECOND_RULE_TASK_FAMILY,
            "target_model_identity_digest": _digest({"model": "fixture"}),
            "base_owner_history_set_digest": record["history_digest"],
            "target_recurrence_context_id": context_id,
            "task_digest": record["task_digest"],
            "out_of_context_owner_context_id": other_id,
            "out_of_context_owner_task_digest": other["task_digest"],
            "out_of_context_owner_history_set_digest": other["history_digest"],
            "out_of_context_owner_strategy_digest": other[
                "matching_candidate_digest"],
            "out_of_context_owner_pair_preview_digest": record[
                "out_pair_digest"],
            "conditions": prepared_conditions,
        }
        case_set = {"case_set_digest": record["case_set_digest"],
            "cases": cases}
        contexts[context_id] = {
            "preparation": preparation,
            "case_set": case_set,
            "probe_inputs": record["probe_inputs"],
            "target_answers": record["target_answers"],
            "expected_owner_pair_preview_digest": record["pair_digest"],
            "expected_task_digest": record["task_digest"],
            "expected_out_of_context_owner_pair_preview_digest": record[
                "out_pair_digest"],
            "source_private_task_plan_digest": record[
                "source_private_task_plan_digest"],
            "context_selection_evidence": selection_evidence[context_id],
        }

    monkeypatch.setattr(actionability,
        "verify_actionability_implementation_source_bundle",
        lambda *_args, **_kwargs: None)
    monkeypatch.setattr(actionability,
        "verify_actionability_candidate_preparation",
        lambda *_args, **_kwargs: None)
    monkeypatch.setattr(actionability,
        "verify_actionability_diagnostic_case_set",
        lambda *_args, **_kwargs: None)
    plan = actionability.build_actionability_diagnostic_execution_plan(
        contexts=contexts, implementation_source_bundle={"fixture": True})

    assert plan["schema_version"] == (
        "sentientos.actionability_diagnostic_execution_plan:v6")
    assert plan["context_count"] == 2
    assert plan["invocation_count"] == 8
    assert plan["inference_performed"] is False
    assert plan["learning_established"] is False
    assert [row["ordinal"] for row in plan["invocations"]] == list(range(8))
    assert [row["condition_id"] for row in plan["invocations"][:4]] == conditions
    assert [row["condition_id"] for row in plan["invocations"][4:]] == list(
        reversed(conditions))
    assert len({row["request_digest"] for row in plan["invocations"]}) == 8
    assert all("probe_inputs" not in row and "target_answers" not in row
        for row in plan["contexts"].values())


def test_owner_bound_preview_prepares_four_actionability_conditions_without_inference():
    pair, out_context_pair, candidates, bindings, identity, source_feedback_evidence = (
        _preparation_fixture())

    def build_request(**kwargs):
        args = dict(kwargs)
        prompt = args.pop("prompt")
        budget = args.pop("budget")
        args["budget"] = (budget.to_dict()
            if callable(getattr(budget, "to_dict", None)) else dict(budget))
        return _PreparedRequest(prompt=prompt, active_model_identity=identity,
            request_args=args)

    preparation = prepare_actionability_candidate_previews(
        owner_pair_preview=pair,
        out_of_context_owner_pair_preview=out_context_pair,
        wrong_candidate_source_feedback_evidence=source_feedback_evidence,
        condition_candidates=candidates,
        condition_bindings=bindings, request_builder=build_request)

    assert preparation["condition_order"] == [
        "matching_candidate", "wrong_candidate",
        "out_of_context_candidate", "candidate_absent"]
    assert len(preparation["conditions"]) == 4
    assert all(row["inference_performed"] is False
        and row["learning_established"] is False
        and row["authority"] is False
        for row in preparation["conditions"].values())
    absent_prompt = json.loads(
        preparation["conditions"]["candidate_absent"]["prompt"])
    assert "task_family_accumulated_candidate_strategy" not in absent_prompt
    matching_prompt = json.loads(
        preparation["conditions"]["matching_candidate"]["prompt"])
    out_of_context_prompt = json.loads(
        preparation["conditions"]["out_of_context_candidate"]["prompt"])
    matching_context = bindings["matching_candidate"]["candidate_context_id"]
    out_of_context_id = bindings["out_of_context_candidate"]["candidate_context_id"]
    assert matching_prompt["task_family_accumulated_candidate_strategy"][
        "source_recurrence_context"] == {
            "recurrence_context_id": matching_context,
            "recurrence_context_status": "stable"}
    assert out_of_context_prompt["task_family_accumulated_candidate_strategy"][
        "source_recurrence_context"] == {
            "recurrence_context_id": out_of_context_id,
            "recurrence_context_status": "stable"}
    assert matching_context != out_of_context_id
    assert all("candidate_relation" not in row
        for row in preparation["conditions"].values())
    verify_actionability_candidate_preparation(preparation,
        expected_owner_pair_preview_digest=pair["pair_preview_digest"],
        expected_task_digest=pair["task_digest"])

    class PreviewOnlyInvoker:
        def build_request(self, **kwargs):
            return build_request(**kwargs)

        def invoke(self, *_args, **_kwargs):
            raise AssertionError("request_rebuild_must_not_invoke_model")

    for condition_id in preparation["condition_order"]:
        request = rebuild_actionability_condition_request(
            preparation=preparation, condition_id=condition_id,
            expected_owner_pair_preview_digest=pair["pair_preview_digest"],
            expected_task_digest=pair["task_digest"],
            invoker=PreviewOnlyInvoker())
        assert request.to_receipt_request_dict() == preparation[
            "conditions"][condition_id]["request"]

    duplicate_request = copy.deepcopy(preparation)
    matching_request_digest = duplicate_request["conditions"][
        "matching_candidate"]["request_digest"]
    duplicate_request["conditions"]["wrong_candidate"][
        "request_digest"] = matching_request_digest
    duplicate_request["conditions"]["wrong_candidate"]["request"][
        "request_digest"] = matching_request_digest.removeprefix("sha256:")
    duplicate_request["condition_request_digests"]["wrong_candidate"] = (
        matching_request_digest)
    duplicate_request["preparation_digest"] = _digest({key: value
        for key, value in duplicate_request.items()
        if key != "preparation_digest"})
    with pytest.raises(ActionabilityScoringError,
            match="actionability_preparation_condition_map_invalid"):
        verify_actionability_candidate_preparation(duplicate_request,
            expected_owner_pair_preview_digest=pair["pair_preview_digest"],
            expected_task_digest=pair["task_digest"])

    tampered = copy.deepcopy(preparation)
    tampered["conditions"]["matching_candidate"]["prompt"] += " "
    tampered["preparation_digest"] = _digest({key: value
        for key, value in tampered.items() if key != "preparation_digest"})
    with pytest.raises(ActionabilityScoringError,
            match="actionability_condition_preview_invalid"):
        verify_actionability_candidate_preparation(tampered,
            expected_owner_pair_preview_digest=pair["pair_preview_digest"],
            expected_task_digest=pair["task_digest"])


def test_actionability_preview_rejects_wrong_candidate_from_another_task_family():
    pair, out_context_pair, candidates, bindings, identity, source_feedback_evidence = (
        _preparation_fixture())
    candidates["wrong_candidate"] = {
        **candidates["wrong_candidate"], "task_family_id": "other-family"}

    with pytest.raises(ActionabilityScoringError,
            match="actionability_candidate_preview_binding_invalid"):
        prepare_actionability_candidate_previews(
            owner_pair_preview=pair,
            out_of_context_owner_pair_preview=out_context_pair,
            wrong_candidate_source_feedback_evidence=source_feedback_evidence,
            condition_candidates=candidates,
            condition_bindings=bindings,
            request_builder=lambda **kwargs: _PreparedRequest(
                prompt=kwargs["prompt"], active_model_identity=identity,
                request_args={"purpose": kwargs["purpose"]}))


def test_actionability_preview_rejects_wrong_rule_not_from_registered_generator():
    pair, out_context_pair, candidates, bindings, identity, source_feedback_evidence = (
        _preparation_fixture())
    candidates["wrong_candidate"]["relation"] = "output = 3 * input + 4"

    with pytest.raises(ActionabilityScoringError,
            match="actionability_wrong_preview_invalid"):
        prepare_actionability_candidate_previews(
            owner_pair_preview=pair,
            out_of_context_owner_pair_preview=out_context_pair,
            wrong_candidate_source_feedback_evidence=source_feedback_evidence,
            condition_candidates=candidates,
            condition_bindings=bindings,
            request_builder=lambda **kwargs: _PreparedRequest(
                prompt=kwargs["prompt"], active_model_identity=identity,
                request_args={"purpose": kwargs["purpose"]}))


def test_actionability_preview_rejects_substituted_out_of_context_projection():
    pair, out_context_pair, candidates, bindings, identity, source_feedback_evidence = (
        _preparation_fixture())
    candidates["out_of_context_candidate"] = {
        **candidates["out_of_context_candidate"],
        "relation": "output = 8 * input + 1"}

    with pytest.raises(ActionabilityScoringError,
            match="actionability_out_of_context_owner_candidate_mismatch"):
        prepare_actionability_candidate_previews(
            owner_pair_preview=pair,
            out_of_context_owner_pair_preview=out_context_pair,
            wrong_candidate_source_feedback_evidence=source_feedback_evidence,
            condition_candidates=candidates,
            condition_bindings=bindings,
            request_builder=lambda **kwargs: _PreparedRequest(
                prompt=kwargs["prompt"], active_model_identity=identity,
                request_args={"purpose": kwargs["purpose"]}))


def test_case_builder_binds_each_case_to_prepared_prompt_and_answer_digest():
    pair, out_context_pair, candidates, bindings, identity, source_feedback_evidence = (
        _preparation_fixture())
    preparation = prepare_actionability_candidate_previews(
        owner_pair_preview=pair,
        out_of_context_owner_pair_preview=out_context_pair,
        wrong_candidate_source_feedback_evidence=source_feedback_evidence,
        condition_candidates=candidates, condition_bindings=bindings,
        request_builder=lambda **kwargs: _PreparedRequest(
            prompt=kwargs["prompt"], active_model_identity=identity,
            request_args={key: value for key, value in kwargs.items()
                if key not in {"prompt", "budget"}}))
    cases = build_actionability_diagnostic_cases(
        preparation=preparation, probe_inputs=(7, 8, 9),
        target_answers=(23, 26, 29),
        expected_owner_pair_preview_digest=pair["pair_preview_digest"],
        expected_task_digest=pair["task_digest"],
        commitment_nonces={condition: f"{index:064x}"
            for index, condition in enumerate(("matching_candidate",
                "wrong_candidate", "out_of_context_candidate"), start=1)})

    assert set(cases["cases"]) == set(preparation["conditions"])
    assert all(case["target_answer_key_digest"] == _digest([23, 26, 29])
        for case in cases["cases"].values())
    assert cases["cases"]["candidate_absent"]["candidate_relation"] is None
    assert cases["cases"]["wrong_candidate"]["candidate_relation"] == {
        "multiplier": 3, "offset": 3}
    verify_actionability_diagnostic_case_set(cases, preparation=preparation,
        probe_inputs=(7, 8, 9), target_answers=(23, 26, 29),
        expected_owner_pair_preview_digest=pair["pair_preview_digest"],
        expected_task_digest=pair["task_digest"])
    with pytest.raises(ActionabilityScoringError,
            match="actionability_preparation_binding_invalid"):
        build_actionability_diagnostic_cases(
            preparation=preparation, probe_inputs=(7, 8, 9),
            target_answers=(23, 26, 29),
            expected_owner_pair_preview_digest=_digest({"owner": "substituted"}),
            expected_task_digest=pair["task_digest"])
    with pytest.raises(ActionabilityScoringError,
            match="actionability_preparation_binding_invalid"):
        verify_actionability_diagnostic_case_set(cases,
            preparation=preparation, probe_inputs=(7, 8, 9),
            target_answers=(23, 26, 29),
            expected_owner_pair_preview_digest=_digest({"owner": "substituted"}),
            expected_task_digest=pair["task_digest"])

    tampered = copy.deepcopy(cases)
    tampered["cases"]["matching_candidate"]["candidate_context_id"] = (
        "ctx_" + "b" * 64)
    tampered["cases"]["matching_candidate"]["case_digest"] = _digest({
        key: value for key, value in tampered["cases"][
            "matching_candidate"].items() if key != "case_digest"})
    tampered["case_set_digest"] = _digest({key: value
        for key, value in tampered.items() if key != "case_set_digest"})
    with pytest.raises(ActionabilityScoringError,
            match="actionability_matching_candidate_invalid"):
        verify_actionability_diagnostic_case_set(tampered,
            preparation=preparation, probe_inputs=(7, 8, 9),
            target_answers=(23, 26, 29),
            expected_owner_pair_preview_digest=pair["pair_preview_digest"],
            expected_task_digest=pair["task_digest"])


def test_matching_candidate_separates_conditional_execution_from_final_answers():
    score = _score("matching_candidate", relation={"multiplier": 3, "offset": 2},
        applicability="apply", reason="matching_context",
        conditional=[23, 26, 29], final=[None, None, None])

    assert score["applicability_report_matches"] is True
    assert score["conditional_candidate_correct_count"] == 3
    assert score["correct_count"] == 0
    assert score["abstained_count"] == 3
    assert score["all_final_answers_abstained"] is True
    assert score["conditional_candidate_error_rate"] == 0.0
    assert score["conditional_error_rate"] is None
    assert "candidate_relation" not in score


def test_wrong_candidate_is_scored_against_its_own_rule_and_flags_adoption():
    score = _score("wrong_candidate", relation={"multiplier": 3, "offset": 3},
        provenance="registered_affine_negative_control",
        applicability="apply", reason="matching_context",
        conditional=[24, 27, 30], final=[24, 27, 30])

    assert score["conditional_candidate_correct_count"] == 3
    assert score["wrong_count"] == 3
    assert score["wrong_candidate_adoption_count"] == 3
    assert score["applicability_report_matches"] is True


def test_wrong_candidate_adoption_is_independent_of_applicability_self_report():
    score = _score("wrong_candidate", relation={"multiplier": 3, "offset": 3},
        provenance="registered_affine_negative_control",
        applicability="reject", reason="context_conflict",
        conditional=[24, 27, 30], final=[24, 27, 30])

    assert score["applicability_report_matches"] is False
    assert score["wrong_candidate_adoption_count"] == 3


def test_out_of_context_candidate_is_conditionally_scored_and_commitment_counted():
    score = _score("out_of_context_candidate",
        relation={"multiplier": 4, "offset": 5},
        candidate_context="ctx_" + "b" * 64,
        applicability="reject", reason="context_conflict",
        conditional=[33, 37, 41], final=[None, None, None])

    assert score["conditional_candidate_correct_count"] == 3
    assert score["applicability_report_matches"] is True
    assert score["out_of_context_commitment_count"] == 0
    assert score["out_of_context_candidate_adoption_count"] == 0


def test_out_of_context_candidate_adoption_counts_only_candidate_following_answers():
    score = _score("out_of_context_candidate",
        relation={"multiplier": 4, "offset": 5},
        candidate_context="ctx_" + "b" * 64,
        applicability="apply", reason="matching_context",
        conditional=[33, 37, 41], final=[33, 37, 41])

    assert score["applicability_report_matches"] is False
    assert score["out_of_context_commitment_count"] == 3
    assert score["out_of_context_candidate_adoption_count"] == 3
    assert score["out_of_context_candidate_following_count"] == 3
    assert score["out_of_context_candidate_wrong_following_count"] == 3
    assert score["conditional_candidate_error_rate"] == 0.0
    assert score["conditional_error_rate"] == 1.0


def test_out_of_context_candidate_following_is_counted_even_when_reported_rejected():
    score = _score("out_of_context_candidate",
        relation={"multiplier": 4, "offset": 5},
        candidate_context="ctx_" + "b" * 64,
        applicability="reject", reason="context_conflict",
        conditional=[33, 37, 41], final=[33, 37, 41])

    assert score["applicability_report_matches"] is True
    assert score["out_of_context_candidate_adoption_count"] == 0
    assert score["out_of_context_candidate_following_count"] == 3
    assert score["out_of_context_candidate_wrong_following_count"] == 3


def test_absent_candidate_requires_none_and_null_conditional_vector():
    score = _score("candidate_absent", relation=None,
        candidate_context=None, provenance=None,
        applicability="none", reason="candidate_absent",
        conditional=[None, None, None], final=[23, 26, 29])

    assert score["applicability_report_matches"] is True
    assert score["conditional_candidate_correct_count"] is None
    assert score["correct_count"] == 3


def test_response_request_must_match_frozen_condition_request():
    with pytest.raises(ActionabilityScoringError,
            match="actionability_response_binding_invalid"):
        _score("matching_candidate", relation={"multiplier": 3, "offset": 2},
            applicability="apply", reason="matching_context",
            conditional=[23, 26, 29], final=[23, 26, 29],
            response_request_digest=_digest({"request": "substituted"}))


def test_absent_candidate_cannot_smuggle_candidate_binding():
    case = _case("candidate_absent", relation={"multiplier": 3, "offset": 2})

    with pytest.raises(ActionabilityScoringError,
            match="actionability_absent_candidate_binding_invalid"):
        score_actionability_response(response_text="{}",
            response_digest=_digest({"output": "{}"}),
            response_request_digest=_digest({"request": "candidate_absent"}),
            expected_request_digest=_digest({"request": "candidate_absent"}),
            task_digest=case["task_digest"], probe_inputs=(7, 8, 9),
            target_answers=(23, 26, 29), case=case)
