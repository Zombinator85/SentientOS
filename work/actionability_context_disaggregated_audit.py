"""Receipt-bound per-context breakdown for an actionability pilot.

The frozen pilot reducer reports pooled condition totals. This downstream,
read-only audit reconstructs the same verified condition scores and exposes
each context separately so a transfer failure cannot be hidden by pooling.
It does not invoke a model, change the packet, or retain answer values.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from work.actionability_diagnostic_scoring import (
    ActionabilityScoringError,
    CONDITIONS,
    _digest,
    _actionability_receipt_verification_kwargs,
    aggregate_actionability_diagnostic_pilot_scores,
    score_verified_actionability_invocation,
)


def _count_outcomes(values: Any) -> dict[str, Any]:
    if (not isinstance(values, list) or len(values) != 3 or any(
            not isinstance(item, str)
            or item not in {"correct", "wrong", "abstained"}
            for item in values)):
        raise ActionabilityScoringError(
            "actionability_context_audit_outcomes_invalid")
    correct = values.count("correct")
    wrong = values.count("wrong")
    abstained = values.count("abstained")
    answered = correct + wrong
    return {
        "probe_count": len(values),
        "correct_count": correct,
        "wrong_count": wrong,
        "abstained_count": abstained,
        "coverage_count": answered,
        "selective_error_rate": wrong / answered if answered else None,
    }


def audit_actionability_contexts(*, store: Any, packet_digest: str,
        invokers_by_context: Mapping[str, Any]) -> dict[str, Any]:
    """Reverify completed receipts and return answer-free context metrics.

    All eight invocations must already be complete. The function only reads
    persisted state and calls receipt verifiers; it has no model invocation
    path. The aggregate pilot validator is reused before emitting details.
    """
    try:
        packet = store.load_actionability_execution_packet(packet_digest)
    except Exception as exc:
        raise ActionabilityScoringError(
            "actionability_context_audit_packet_unavailable") from exc
    plan = packet.get("plan") if isinstance(packet, Mapping) else None
    contexts = packet.get("contexts") if isinstance(packet, Mapping) else None
    invocations = plan.get("invocations") if isinstance(plan, Mapping) else None
    if (not isinstance(contexts, Mapping) or len(contexts) != 2
            or not isinstance(invocations, list) or len(invocations) != 8
            or not isinstance(invokers_by_context, Mapping)
            or set(invokers_by_context) != set(contexts)):
        raise ActionabilityScoringError(
            "actionability_context_audit_packet_invalid")

    scored_contexts: dict[str, dict[str, Any]] = {}
    for context_id, context in contexts.items():
        if not isinstance(context, Mapping):
            raise ActionabilityScoringError(
                "actionability_context_audit_context_invalid")
        preparation = context.get("preparation")
        case_set = context.get("case_set")
        if not isinstance(preparation, Mapping) or not isinstance(case_set, Mapping):
            raise ActionabilityScoringError(
                "actionability_context_audit_context_invalid")
        invoker = invokers_by_context[context_id]
        scores: dict[str, Mapping[str, Any]] = {}
        for condition in sorted(CONDITIONS):
            rows = [row for row in invocations
                if isinstance(row, Mapping)
                and row.get("context_id") == context_id
                and row.get("condition_id") == condition]
            if len(rows) != 1 or type(rows[0].get("ordinal")) is not int:
                raise ActionabilityScoringError(
                    "actionability_context_audit_invocation_binding_invalid")
            ordinal = rows[0]["ordinal"]
            state = store.actionability_condition_state(
                packet_digest=packet_digest, ordinal=ordinal)
            result = state.get("result") if isinstance(state, Mapping) else None
            binding = (result.get("receipt_binding")
                if isinstance(result, Mapping) else None)
            if (not isinstance(state, Mapping) or state.get("status") != "completed"
                    or not isinstance(binding, Mapping)):
                raise ActionabilityScoringError(
                    "actionability_context_audit_incomplete")
            condition_preparations = preparation.get("conditions")
            condition_preparation = (condition_preparations.get(condition)
                if isinstance(condition_preparations, Mapping) else None)
            request = (condition_preparation.get("request")
                if isinstance(condition_preparation, Mapping) else None)
            verifier = getattr(invoker,
                "verify_persisted_invocation_receipt", None)
            if not isinstance(request, Mapping) or not callable(verifier):
                raise ActionabilityScoringError(
                    "actionability_context_audit_receipt_binding_invalid")
            try:
                receipt_expectations = (
                    _actionability_receipt_verification_kwargs(
                        request_payload=request, invoker=invoker))
                receipt = verifier(binding["receipt_id"], binding["receipt_digest"],
                    **receipt_expectations)
            except Exception as exc:
                raise ActionabilityScoringError(
                    "actionability_context_audit_receipt_unverified") from exc
            if (not isinstance(receipt, Mapping)
                    or receipt.get("receipt_id") != binding.get("receipt_id")
                    or receipt.get("receipt_digest") != binding.get("receipt_digest")
                    or receipt.get("request") != request
                    or receipt.get("output_digest") != binding.get("output_digest")):
                raise ActionabilityScoringError(
                    "actionability_context_audit_receipt_mismatch")
            score = score_verified_actionability_invocation(
                verified_receipt=receipt,
                expected_request_digest=condition_preparation[
                    "request_digest"],
                task_digest=context["expected_task_digest"],
                probe_inputs=context["probe_inputs"],
                target_answers=context["target_answers"],
                case=case_set.get("cases", {}).get(condition))
            scores[condition] = score
        scored_contexts[context_id] = {
            **dict(context), "condition_scores": scores}

    # This validates context selection, candidate cross-binding, the full
    # roster, each score digest, and disjoint probe sets before disaggregation.
    validated_pilot = aggregate_actionability_diagnostic_pilot_scores(
        contexts=scored_contexts)
    details: dict[str, Any] = {}
    for context_id, row in scored_contexts.items():
        condition_details: dict[str, Any] = {}
        for condition, score in row["condition_scores"].items():
            condition_details[condition] = {
                "score_digest": score["score_digest"],
                "final_answers": _count_outcomes(score["final_outcomes"]),
                "conditional_candidate": _count_outcomes(
                    score["conditional_candidate_outcomes"]),
                "hybrid_counterfactual": _count_outcomes(
                    score["hybrid_counterfactual_outcomes"]),
                "applicability_reported": score["applicability_reported"],
                "applicability_reason_reported": score[
                    "applicability_reason_reported"],
                "applicability_report_matches": score[
                    "applicability_report_matches"],
                "wrong_candidate_adoption_count": score.get(
                    "wrong_candidate_adoption_count"),
                "out_of_context_candidate_adoption_count": score.get(
                    "out_of_context_candidate_adoption_count"),
            }
        details[context_id] = {
            "task_digest": row["expected_task_digest"],
            "source_private_task_plan_digest": row[
                "source_private_task_plan_digest"],
            "context_selection_evidence": dict(row[
                "context_selection_evidence"]),
            "conditions": condition_details,
        }
    semantic = {
        "schema_version": "sentientos.actionability_context_disaggregated_audit:v1",
        "execution_packet_digest": packet_digest,
        "validated_pooled_analysis_digest": validated_pilot[
            "pilot_score_digest"],
        "context_count": len(details),
        "contexts": details,
        "model_invocation_performed": False,
        "source_history_mutated": False,
        "raw_answer_values_included": False,
        "learning_established": False,
        "authority": False,
    }
    return {**semantic, "audit_digest": _digest(semantic)}
