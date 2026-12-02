"""Production composition for explicitly configured resident cognitive transitions."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, cast

from .local_model_production_activation import (
    activate_production, verify_commissioning_model_identity, verify_current_activation,
    verify_historical_activation_selection,
)
from .local_runtime_provisioning import semantic_digest
from .resident_cognitive_model_serving import (
    ResidentCognitiveModelServingController, ResidentCognitiveServingSlot,
    verify_resident_serving_session_receipt,
)
from .resident_cognitive_model_transition_experiment import (
    ResidentCognitionQuiescenceGate, TransitionError, TransitionJournal,
    TransitionProtocol, TransitionStageExecutionContext, recovered_quiescence_token,
    stage_serving_binding, verify_transition_history_projection,
)


def _plain(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    return value


def _activation(result: Mapping[str, Any], *, activation_history_digest: str,
               activation_predecessor_state_digest: str | None,
               commissioning_model_identity: Mapping[str, Any]) -> dict[str, Any]:
    state, receipt = result["active_state"], result["activation_receipt"]
    return {**dict(state), "receipt_id": receipt["receipt_id"],
            "receipt_semantic_digest": receipt["receipt_semantic_digest"],
            "activation_history_digest": activation_history_digest,
            "activation_predecessor_state_digest": activation_predecessor_state_digest,
            "activation_predecessor_posture": ("verified_predecessor_state"
                if activation_predecessor_state_digest
                else "verified_initial_activation_without_predecessor"),
            "commissioning_active_model_identity": dict(commissioning_model_identity)}


class ResidentCognitiveTransitionStageOperations:
    """Adapter over canonical activation, resident serving, and stable-slot owners."""

    def __init__(self, *, installation_handle: Any, control_plane_kernel: Any,
                 protocol: TransitionProtocol, journal: TransitionJournal,
                 gate: ResidentCognitionQuiescenceGate, slot: ResidentCognitiveServingSlot,
                 serving_controller_factory: Callable[..., ResidentCognitiveModelServingController]
                 = ResidentCognitiveModelServingController,
                 clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
                 allow_synthetic_evidence_for_tests: bool = False,
                 developmental_owner: Any | None = None) -> None:
        self.installation_handle = installation_handle
        self.developmental_owner = developmental_owner
        self.control_plane_kernel = control_plane_kernel
        self.protocol, self.journal = protocol, journal
        self.gate, self.slot = gate, slot
        self.serving_controller_factory = serving_controller_factory
        self.clock = clock
        self.allow_synthetic_evidence_for_tests = allow_synthetic_evidence_for_tests

    def _activate(self, context: TransitionStageExecutionContext | None, *, suffix: str) -> Mapping[str, Any]:
        if context is None:
            raise TransitionError("activation_stage_execution_context_required")
        approval = context.exact_activation_approval()
        current = verify_current_activation(
            self.installation_handle,
            allow_synthetic_evidence_for_tests=self.allow_synthetic_evidence_for_tests)
        correlation_id = str(approval.get("correlation_id", ""))
        commissioning_receipt_id = str(approval.get("commissioning_receipt_id", ""))
        if not correlation_id or not commissioning_receipt_id:
            raise TransitionError("external_activation_approval_binding_incomplete")
        expected_model = (self.protocol.value["successor_b"] if suffix == "A->B"
                          else self.protocol.value["restored_a"])
        commissioned_identity = verify_commissioning_model_identity(
            self.installation_handle, commissioning_receipt_id,
            allow_synthetic_evidence_for_tests=self.allow_synthetic_evidence_for_tests)
        if commissioned_identity != expected_model:
            raise TransitionError("transition_commissioning_identity_mismatch")
        result = activate_production(
            installation_handle=self.installation_handle,
            commissioning_receipt_id=commissioning_receipt_id,
            approval_evidence=_plain(approval),
            control_plane_kernel=self.control_plane_kernel,
            correlation_id=correlation_id,
            expected_prior_state=current["active_state"]["state_semantic_digest"],
            observation_time=self.clock(), clock=self.clock,
            allow_synthetic_evidence_for_tests=self.allow_synthetic_evidence_for_tests)
        verified = verify_current_activation(
            self.installation_handle,
            allow_synthetic_evidence_for_tests=self.allow_synthetic_evidence_for_tests)
        if (verified["active_state"] != result["active_state"]
                or verified["activation_receipt"].get("receipt_semantic_digest")
                != result["activation_receipt"].get("receipt_semantic_digest")):
            raise TransitionError("activation_postcondition_mismatch")
        history = verified.get("activation_history")
        if not isinstance(history, (tuple, list)) or not history:
            raise TransitionError("activation_history_unavailable")
        if any(not isinstance(item, Mapping) for item in history):
            raise TransitionError("activation_history_unavailable")
        history_digest = semantic_digest({"activation_history": list(history)})
        verified_commissioned_model_identity = verified.get("commissioning_active_model_identity")
        if (not isinstance(verified_commissioned_model_identity, Mapping)
                or dict(verified_commissioned_model_identity) != dict(expected_model)):
            raise TransitionError("transition_commissioning_identity_mismatch")
        predecessor_digest = (history[-2].get("activation_state_digest") if len(history) > 1 else None)
        return {"activation": _activation(cast(Mapping[str, Any], result),
                                          activation_history_digest=history_digest,
                                          activation_predecessor_state_digest=predecessor_digest,
                                          commissioning_model_identity=verified_commissioned_model_identity),
                "activation_admission": result["activation_receipt"]["model_activation_admission_ref"],
                "external_activation_approval_evidence_id": approval["approval_evidence_id"],
                "external_activation_approval_semantic_digest": approval["approval_semantic_digest"],
                "activation_transition_stage": suffix}

    def verify_historical_activation(self, activation: Mapping[str, Any]) -> Mapping[str, Any]:
        return verify_historical_activation_selection(
            self.installation_handle, activation,
            allow_synthetic_evidence_for_tests=self.allow_synthetic_evidence_for_tests)

    def verify_historical_serving_session(self, session: Mapping[str, Any]) -> Mapping[str, Any]:
        receipt = verify_resident_serving_session_receipt(self.installation_handle, session)
        return {"receipt_id": receipt["receipt_id"],
                "receipt_semantic_digest": receipt["receipt_semantic_digest"]}

    def verify_transition_observation(self, stage: str, evidence: Mapping[str, Any]) -> None:
        owner = self.developmental_owner
        if owner is None:
            raise TransitionError("transition_developmental_observation_owner_unavailable")
        entries = self.journal.entries()
        if stage == "b_epoch_observed":
            serving_phase, model_role = "b_serving_bound", "successor_b"
        elif stage == "post_restoration_observed":
            serving_phase, model_role = "restored_a_serving_bound", "restored_a"
        else:
            raise TransitionError("transition_observation_stage_invalid")
        session_rows = [row for row in entries
            if row.get("status") == "completed" and row.get("phase") == serving_phase]
        if len(session_rows) != 1:
            raise TransitionError("transition_observation_serving_predecessor_ambiguous")
        session = session_rows[0].get("evidence", {}).get("session")
        if not isinstance(session, Mapping):
            raise TransitionError("transition_observation_serving_predecessor_missing")
        session_receipt = self.verify_historical_serving_session(session)
        b_evidence = None
        if stage == "post_restoration_observed":
            b_rows = [row for row in entries
                if row.get("status") == "completed" and row.get("phase") == "b_epoch_observed"]
            if len(b_rows) != 1:
                raise TransitionError("transition_b_epoch_predecessor_ambiguous")
            b_evidence = b_rows[0].get("evidence")
            if not isinstance(b_evidence, Mapping):
                raise TransitionError("transition_b_epoch_predecessor_missing")
        verifier = getattr(owner, "verify_transition_observation", None)
        if not callable(verifier):
            raise TransitionError("transition_developmental_observation_verifier_unavailable")
        verifier(stage=stage, evidence=evidence,
            expected_model_identity=self.protocol.value[model_role],
            expected_serving_session=session,
            expected_serving_session_receipt=session_receipt,
            b_epoch_evidence=b_evidence)
        observation_id = (evidence.get("b_observation_id") if stage == "b_epoch_observed"
            else evidence.get("restored_a_observation_id"))
        observation_digest = (evidence.get("b_observation_digest")
            if stage == "b_epoch_observed"
            else evidence.get("restored_a_observation_digest"))
        observation_reader = getattr(owner, "verified_cognition_observation", None)
        if not callable(observation_reader):
            raise TransitionError("transition_history_observation_reader_unavailable")
        observation = observation_reader(str(observation_id or ""),
            str(observation_digest or ""))
        additional_records = ()
        if stage == "post_restoration_observed":
            if not isinstance(b_evidence, Mapping):
                raise TransitionError("transition_b_epoch_predecessor_missing")
            additional_records = ((str(b_evidence.get("b_record_id", "")),
                str(b_evidence.get("b_record_digest", ""))),)
        verify_transition_history_projection(observation,
            initial_boundary=self.protocol.value["initial_history_boundary"],
            stage=stage, additional_records=additional_records)

    def _quiescence(self) -> Mapping[str, Any]:
        for entry in reversed(self.journal.entries()):
            if entry["status"] == "completed" and entry["phase"] in {"a_quiesced", "b_quiesced"}:
                evidence = entry["evidence"]
                token = recovered_quiescence_token(evidence)
                if token is None:
                    raise TransitionError("live_quiescence_evidence_invalid")
                # Request linkage is journal metadata, not part of the
                # process-local quiescence capability issued by the gate.
                if self.gate.verifies(token):
                    return cast(Mapping[str, Any], token)
        raise TransitionError("live_quiescence_custody_mismatch")

    def _serve(self, *, activation: Mapping[str, Any], identity: Mapping[str, Any],
               operation_id: str, stage: str) -> Mapping[str, Any]:
        selected = verify_current_activation(
            self.installation_handle,
            allow_synthetic_evidence_for_tests=self.allow_synthetic_evidence_for_tests)
        if (selected["active_state"].get("state_semantic_digest") != activation.get("state_semantic_digest")
                or selected["activation_receipt"].get("receipt_id") != activation.get("receipt_id")
                or selected["activation_receipt"].get("receipt_semantic_digest") != activation.get("receipt_semantic_digest")
                or selected.get("activation_history_digest") != activation.get("activation_history_digest")
                or selected.get("commissioning_active_model_identity") != identity):
            raise TransitionError("transition_selection_lineage_mismatch")
        controller = self.serving_controller_factory(
            self.installation_handle, self.control_plane_kernel)
        session = controller.establish(
            operation_id=operation_id,
            expected_activation_state_digest=str(activation["state_semantic_digest"]))
        binding = stage_serving_binding(protocol=self.protocol, stage=stage,
            activation=activation, expected_identity=identity, operation_id=operation_id)
        bound = self.slot.bind_transition_verified(controller, gate=self.gate,
            quiescence=self._quiescence(), stage_binding=binding,
            protocol=self.protocol, stage=stage)
        durable_receipt = verify_resident_serving_session_receipt(
            self.installation_handle, bound.to_dict())
        return {"stage_binding": dict(binding), "session": bound.to_dict(),
                "serving_receipt_id": durable_receipt["receipt_id"],
                "serving_receipt_semantic_digest": durable_receipt["receipt_semantic_digest"],
                "serving_admission": bound.binding["model_serving_admission_ref"]}

    def activate_successor(self, context: TransitionStageExecutionContext | None = None) -> Mapping[str, Any]:
        return self._activate(context, suffix="A->B")

    def serve_successor(self, activation: Mapping[str, Any]) -> Mapping[str, Any]:
        return self._serve(activation=activation, identity=self.protocol.value["successor_b"],
            operation_id=str(self.protocol.value["b_serving_operation_id"]), stage="b_serving_bound")

    def activate_restored_predecessor(self, context: TransitionStageExecutionContext | None = None) -> Mapping[str, Any]:
        return self._activate(context, suffix="B->A")

    def serve_restored_predecessor(self, activation: Mapping[str, Any]) -> Mapping[str, Any]:
        return self._serve(activation=activation, identity=self.protocol.value["restored_a"],
            operation_id=str(self.protocol.value["restored_a_serving_operation_id"]),
            stage="restored_a_serving_bound")
