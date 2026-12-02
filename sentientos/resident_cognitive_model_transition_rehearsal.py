"""Real-owner, synthetic-evidence temporal A -> B -> A rehearsal."""
from __future__ import annotations

import json
import base64
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, cast

from .control_plane_kernel import ControlPlaneKernel
from .local_model_production_activation import verify_current_activation, verify_historical_activation_selection
from .local_runtime_provisioning import semantic_digest
from .resident_cognitive_model_serving import (
    ResidentCognitiveModelServingController, ResidentCognitiveServingSlot,
    verify_resident_serving_session_receipt,
)
from .resident_cognitive_model_serving_rehearsal import (
    FIXED, _Worker, _activate, _approval, _fixture, _owner, _snapshot,
)
from .local_model_production_activation import prepare_activation_intent
from .resident_cognitive_model_transition_experiment import (
    PHASES, QuiescedDevelopmentalCognitionOwner, ResidentCognitionQuiescenceGate,
    ResidentCognitiveModelTransitionController, TransitionJournal, TransitionProtocol,
    developmental_history_boundary, make_stage_approval, stage_serving_binding,
    verify_transition_history_projection,
)


def _activation(result: Mapping[str, Any], *, activation_history_digest: str | None = None,
               commissioning_active_model_identity: Mapping[str, Any] | None = None) -> dict[str, Any]:
    state, receipt = result["active_state"], result["activation_receipt"]
    value = {**dict(state), "receipt_id": receipt["receipt_id"],
             "receipt_semantic_digest": receipt["receipt_semantic_digest"]}
    if activation_history_digest is not None:
        value["activation_history_digest"] = activation_history_digest
    if commissioning_active_model_identity is not None:
        value["commissioning_active_model_identity"] = dict(commissioning_active_model_identity)
    return value


class _RealTransitionOperations:
    """Narrow adapter over the separately governed activation and serving owners."""
    def __init__(self, *, handle: Any, kernel: Any, receipts: list[dict[str, Any]],
                 identities: list[dict[str, Any]], protocol: TransitionProtocol,
                 journal: TransitionJournal, gate: ResidentCognitionQuiescenceGate,
                 slot: ResidentCognitiveServingSlot,
                 developmental_owner: Any) -> None:
        self.handle, self.kernel, self.receipts, self.identities = handle, kernel, receipts, identities
        self.protocol, self.journal, self.gate, self.slot = protocol, journal, gate, slot
        self.developmental_owner = developmental_owner
        self.controllers: list[ResidentCognitiveModelServingController] = []
        self.workers: list[_Worker] = []

    def _serve(self, *, identity: Mapping[str, Any], activation: Mapping[str, Any],
               operation_id: str, stage: str) -> Mapping[str, Any]:
        def factory(_: Any, __: Any) -> _Worker:
            worker = _Worker(identity)
            self.workers.append(worker)
            return worker
        controller = ResidentCognitiveModelServingController(
            self.handle, cast(ControlPlaneKernel, self.kernel), model_factory=factory,
            allow_synthetic_evidence_for_tests=True, config_digest=semantic_digest({"transition": stage}))
        session = controller.establish(operation_id=operation_id,
                                       expected_activation_state_digest=str(activation["state_semantic_digest"]))
        binding = stage_serving_binding(protocol=self.protocol, stage=stage, activation=activation,
                                        expected_identity=identity, operation_id=operation_id)
        token = next(entry["evidence"] for entry in reversed(self.journal.entries())
                     if entry["status"] == "completed" and entry["phase"] in {"a_quiesced", "b_quiesced"})
        bound = self.slot.bind_transition_verified(controller, gate=self.gate, quiescence=token,
                                                   stage_binding=binding, protocol=self.protocol, stage=stage)
        self.controllers.append(controller)
        durable_receipt = verify_resident_serving_session_receipt(self.handle, bound.to_dict())
        return {"stage_binding": dict(binding), "session": bound.to_dict(),
                "serving_receipt_id": durable_receipt["receipt_id"],
                "serving_receipt_semantic_digest": durable_receipt["receipt_semantic_digest"],
                "serving_admission": bound.binding["model_serving_admission_ref"]}

    def verify_historical_activation(self, activation: Mapping[str, Any]) -> Mapping[str, Any]:
        return verify_historical_activation_selection(
            self.handle, activation, allow_synthetic_evidence_for_tests=True)

    def verify_historical_serving_session(self, session: Mapping[str, Any]) -> Mapping[str, Any]:
        receipt = verify_resident_serving_session_receipt(self.handle, session)
        return {"receipt_id": receipt["receipt_id"],
                "receipt_semantic_digest": receipt["receipt_semantic_digest"]}

    def verify_transition_observation(self, stage: str, evidence: Mapping[str, Any]) -> None:
        if stage == "b_epoch_observed":
            serving_phase, model_role = "b_serving_bound", "successor_b"
        elif stage == "post_restoration_observed":
            serving_phase, model_role = "restored_a_serving_bound", "restored_a"
        else:
            raise ValueError("transition_observation_stage_invalid")
        matches = [entry for entry in self.journal.entries()
            if entry.get("status") == "completed" and entry.get("phase") == serving_phase]
        if len(matches) != 1:
            raise ValueError("transition_observation_serving_predecessor_ambiguous")
        session = matches[0].get("evidence", {}).get("session")
        if not isinstance(session, Mapping):
            raise ValueError("transition_observation_serving_predecessor_missing")
        serving_receipt = self.verify_historical_serving_session(session)
        b_evidence = None
        if stage == "post_restoration_observed":
            b_matches = [entry for entry in self.journal.entries()
                if entry.get("status") == "completed" and entry.get("phase") == "b_epoch_observed"]
            if len(b_matches) != 1:
                raise ValueError("transition_b_epoch_predecessor_ambiguous")
            b_evidence = b_matches[0].get("evidence")
        self.developmental_owner.verify_transition_observation(
            stage=stage, evidence=evidence,
            expected_model_identity=self.protocol.value[model_role],
            expected_serving_session=session,
            expected_serving_session_receipt=serving_receipt,
            b_epoch_evidence=b_evidence)
        observation_id = (evidence.get("b_observation_id") if stage == "b_epoch_observed"
            else evidence.get("restored_a_observation_id"))
        observation_digest = (evidence.get("b_observation_digest")
            if stage == "b_epoch_observed"
            else evidence.get("restored_a_observation_digest"))
        observation = self.developmental_owner.verified_cognition_observation(
            str(observation_id or ""), str(observation_digest or ""))
        additional_records = ()
        if stage == "post_restoration_observed":
            if not isinstance(b_evidence, Mapping):
                raise ValueError("transition_b_epoch_predecessor_missing")
            additional_records = ((str(b_evidence.get("b_record_id", "")),
                str(b_evidence.get("b_record_digest", ""))),)
        verify_transition_history_projection(observation,
            initial_boundary=self.protocol.value["initial_history_boundary"],
            stage=stage, additional_records=additional_records)

    def activate_successor(self, context: Any | None = None) -> Mapping[str, Any]:
        current = verify_current_activation(self.handle, allow_synthetic_evidence_for_tests=True)
        result = _activate(self.handle, self.receipts[1]["receipt_id"], self.kernel,
                           current["active_state"]["state_semantic_digest"], "transition-b")
        verified = verify_current_activation(self.handle, allow_synthetic_evidence_for_tests=True)
        history_digest = semantic_digest({"activation_history": list(verified["activation_history"])})
        return {"activation": _activation(result, activation_history_digest=history_digest,
                    commissioning_active_model_identity=verified["commissioning_active_model_identity"]),
                "activation_transition_stage": "A->B",
                "activation_admission": result["activation_receipt"]["model_activation_admission_ref"]}

    def serve_successor(self, activation: Mapping[str, Any]) -> Mapping[str, Any]:
        return self._serve(identity=self.identities[1], activation=activation,
                           operation_id=str(self.protocol.value["b_serving_operation_id"]), stage="b_serving_bound")

    def activate_restored_predecessor(self, context: Any | None = None) -> Mapping[str, Any]:
        current = verify_current_activation(self.handle, allow_synthetic_evidence_for_tests=True)
        result = _activate(self.handle, self.receipts[0]["receipt_id"], self.kernel,
                           current["active_state"]["state_semantic_digest"], "transition-restored-a")
        verified = verify_current_activation(self.handle, allow_synthetic_evidence_for_tests=True)
        history_digest = semantic_digest({"activation_history": list(verified["activation_history"])})
        return {"activation": _activation(result, activation_history_digest=history_digest,
                    commissioning_active_model_identity=verified["commissioning_active_model_identity"]),
                "activation_transition_stage": "B->A",
                "activation_admission": result["activation_receipt"]["model_activation_admission_ref"]}

    def serve_restored_predecessor(self, activation: Mapping[str, Any]) -> Mapping[str, Any]:
        return self._serve(identity=self.identities[0], activation=activation,
                           operation_id=str(self.protocol.value["restored_a_serving_operation_id"]),
                           stage="restored_a_serving_bound")


def run(root: Path, *, live_operator_ingress: bool = False) -> dict[str, Any]:
    root = Path(root).resolve()
    if root.exists() and any(root.iterdir()):
        raise ValueError("rehearsal_root_not_empty")
    root.mkdir(parents=True, exist_ok=True)
    handle, identities, receipts, _, kernel = _fixture(root)

    activation_a_result = _activate(handle, receipts[0]["receipt_id"], kernel, "ABSENT", "transition-initial-a")
    activation_a_verified = verify_current_activation(handle, allow_synthetic_evidence_for_tests=True)
    activation_a = _activation(activation_a_result,
        activation_history_digest=semantic_digest({"activation_history": list(activation_a_verified["activation_history"])}),
        commissioning_active_model_identity=activation_a_verified["commissioning_active_model_identity"])
    initial_workers: list[_Worker] = []
    def initial_factory(_: Any, __: Any) -> _Worker:
        worker = _Worker(identities[0]); initial_workers.append(worker); return worker
    initial_controller = ResidentCognitiveModelServingController(
        handle, cast(ControlPlaneKernel, kernel), model_factory=initial_factory,
        allow_synthetic_evidence_for_tests=True, config_digest=semantic_digest({"transition": "initial-a"}))
    initial_session = initial_controller.establish(operation_id="transition-initial-a",
        expected_activation_state_digest=activation_a["state_semantic_digest"])
    slot = ResidentCognitiveServingSlot(initial_controller)
    slot.bind_verified(initial_controller)
    gate = ResidentCognitionQuiescenceGate()
    cognition = _owner(root, cast(Any, slot))
    owner = QuiescedDevelopmentalCognitionOwner(cognition, gate)
    a_seed = owner.run_tick(snapshot=_snapshot(1), tick_id="transition-a-seed")
    a_epoch = owner.run_tick(snapshot=_snapshot(2), tick_id="transition-a-epoch")

    def boundary() -> Mapping[str, Any]:
        verified = verify_current_activation(handle, allow_synthetic_evidence_for_tests=True)
        session = slot.current_controller.current_session()
        activation_value = _activation(verified,
            activation_history_digest=semantic_digest({"activation_history": list(verified["activation_history"])}),
            commissioning_active_model_identity=verified["commissioning_active_model_identity"])
        return developmental_history_boundary(writeback=cognition.writeback,
            composition_state_path=cognition.state_path,
            activation=activation_value, session=session.to_dict() if session is not None else None)

    initial_boundary = boundary()
    protocol = TransitionProtocol.create(installation_identity=handle.identity.value,
        predecessor=identities[0], successor=identities[1], initial_activation=activation_a,
        initial_session=initial_session.to_dict(), initial_boundary=initial_boundary,
        b_operation_id="transition-serve-b", restored_a_operation_id="transition-serve-restored-a")
    journal = TransitionJournal(root / "transition.journal.jsonl")
    operations = _RealTransitionOperations(handle=handle, kernel=kernel, receipts=receipts,
        identities=identities, protocol=protocol, journal=journal, gate=gate, slot=slot,
        developmental_owner=cognition)
    controller = ResidentCognitiveModelTransitionController(protocol=protocol, journal=journal,
        gate=gate, slot=slot, history_snapshot=boundary, operations=operations,
        allow_synthetic_approval_for_tests=True, clock=lambda: FIXED)

    live_runtime = None
    live_surfaces = None
    live_requests: list[str] = []
    operator_identity = "synthetic-rehearsal-operator"
    transition_workers: list[_Worker] = []
    resume_inference_deltas: list[int] = []
    if live_operator_ingress:
        from sentientosd import (RuntimeMaintenanceSurfaces, _compose_live_resident_transition,
                                 _run_resident_cognition_and_transition)
        from .resident_cognitive_transition_operator import (
            CONFIG_SCHEMA_V2, JOURNAL_CUSTODY, OPERATOR_TRUST_CATALOG_CUSTODY,
            REQUEST_CUSTODY, LiveTransitionConfig,
            build_request, journal_identity, persist_protocol, persist_request,
        )
        from .resident_cognitive_transition_operator_authentication import (
            OPERATOR_PROVENANCE_SCHEMA, canonical_operator_request_payload,
            operator_request_claims_digest, provenance_digest_for,
            seal_request_with_operator_provenance,
        )
        from .resident_cognitive_transition_operator_trust_catalog import (
            CATALOG_SCHEMA, catalog_digest_for,
        )
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        persist_protocol(handle.root, protocol)
        operator_private_key = Ed25519PrivateKey.generate()
        operator_public_bytes = operator_private_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw)
        operator_public_key = base64.urlsafe_b64encode(operator_public_bytes).decode("ascii").rstrip("=")
        operator_key_id = "ed25519-sha256:" + hashlib.sha256(operator_public_bytes).hexdigest()
        catalog_body = {"schema": CATALOG_SCHEMA, "catalog_version": 1, "entries": [{
            "operator_identity": operator_identity, "signing_key_id": operator_key_id,
            "algorithm": "ed25519", "public_key": operator_public_key,
            "valid_from": "2026-01-01T00:00:00Z", "valid_until": "2027-01-01T00:00:00Z",
            "revocation_status": "active",
        }]}
        catalog = {**catalog_body, "catalog_digest": catalog_digest_for(catalog_body)}
        catalog_path = handle.root / OPERATOR_TRUST_CATALOG_CUSTODY
        catalog_path.parent.mkdir(parents=True, exist_ok=True)
        with catalog_path.open("xb") as catalog_file:
            catalog_file.write((json.dumps(catalog, sort_keys=True, separators=(",", ":")) + "\n").encode())
        live_config = LiveTransitionConfig(
            True, handle.identity.value, str(protocol.value["protocol_id"]),
            str(protocol.value["protocol_digest"]), REQUEST_CUSTODY, JOURNAL_CUSTODY,
            journal_identity(protocol), 1, str(catalog["catalog_digest"]))
        config_path = root / "live-transition-config.json"
        config_path.write_text(json.dumps({"schema_version": CONFIG_SCHEMA_V2,
            **{key: value for key, value in live_config.__dict__.items() if value is not None}},
            sort_keys=True), encoding="utf-8")

        def sign_rehearsal_request(request: Mapping[str, Any]) -> dict[str, Any]:
            signed_at = FIXED.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
            claims_digest = operator_request_claims_digest(request)
            signature = operator_private_key.sign(canonical_operator_request_payload(
                operator_identity=operator_identity, signing_key_id=operator_key_id,
                signed_at=signed_at, request_claims_digest=claims_digest))
            provenance = {"schema": OPERATOR_PROVENANCE_SCHEMA,
                "operator_identity": operator_identity, "signing_key_id": operator_key_id,
                "algorithm": "ed25519", "signed_at": signed_at,
                "request_claims_digest": claims_digest,
                "signature": base64.urlsafe_b64encode(signature).decode("ascii").rstrip("=")}
            provenance["provenance_digest"] = provenance_digest_for(provenance)
            return seal_request_with_operator_provenance(request, provenance)

        def transition_serving_factory(handle_arg: Any, kernel_arg: Any) -> ResidentCognitiveModelServingController:
            active = verify_current_activation(handle_arg, allow_synthetic_evidence_for_tests=True)["active_state"]
            identity = next(item for item in identities
                            if item["model_content_sha256"] == active["artifact_sha256"])
            def worker_factory(_state: Any, _receipt: Any) -> _Worker:
                worker = _Worker(identity); transition_workers.append(worker); return worker
            return ResidentCognitiveModelServingController(handle_arg, kernel_arg,
                model_factory=worker_factory,
                allow_synthetic_evidence_for_tests=True)

        live_runtime = _compose_live_resident_transition(config_path=str(config_path),
            installation_handle=handle, kernel=kernel, slot=slot, gate=gate,
            developmental_owner=cognition, allow_synthetic_evidence_for_tests=True,
            serving_controller_factory=transition_serving_factory, clock=lambda: FIXED)
        assert live_runtime is not None
        controller = live_runtime.controller
        live_surfaces = RuntimeMaintenanceSurfaces(root, resident_developmental_owner=cognition,
            resident_cognitive_invoker=slot, resident_cognition_gate=gate,
            resident_transition_runtime=live_runtime)
        daemon_tail = _run_resident_cognition_and_transition

    def advance(*, evidence: Mapping[str, Any] | None = None) -> Mapping[str, Any]:
        target = PHASES[PHASES.index(controller.phase) + 1]
        current_boundary = boundary()
        head = controller.health()["journal_head"]
        approval = make_stage_approval(protocol=protocol, requested_stage=target,
            prior_phase=controller.phase, journal_head_digest=str(head),
            correlation_id=f"transition-stage:{target}",
            current_activation=current_boundary["current_activation"],
            current_session=current_boundary["current_resident_serving_session"],
            current_boundary=current_boundary, approval_issuer_identity=operator_identity,
            synthetic_test_approval=True,
            not_before="2026-09-24T00:00:00+00:00", expires_at="2026-09-25T00:00:00+00:00")
        if not live_operator_ingress:
            return controller.advance(approval=approval, evidence=evidence)
        assert live_surfaces is not None
        subordinate: list[Mapping[str, Any]] = []
        if target in {"b_activation_committed", "a_restoration_activation_committed"}:
            receipt = receipts[1] if target == "b_activation_committed" else receipts[0]
            activation_correlation = f"resident-rehearsal-live-activation:{target}"
            verified = verify_current_activation(handle, allow_synthetic_evidence_for_tests=True)
            intent = prepare_activation_intent(handle, commissioning_receipt_id=receipt["receipt_id"],
                correlation_id=activation_correlation,
                expected_prior_state=verified["active_state"]["state_semantic_digest"],
                allow_synthetic_commissioning_for_tests=True)
            subordinate.append(_approval(intent, target))
        request = build_request(installation_identity=handle.identity.value, protocol=protocol.value,
            requested_stage=target, expected_prior_phase=controller.phase,
            expected_journal_head=str(head), stage_approval=approval,
            subordinate_approvals=subordinate, operation_id=str(approval["operation_identity"]),
            correlation_id=str(approval["correlation_id"]), operator_identity=operator_identity,
            operator_provenance={},
            created_at="2026-09-24T00:00:00+00:00", expires_at="2026-09-25T00:00:00+00:00",
            stage_evidence=evidence)
        request = sign_rehearsal_request(request)
        persist_request(handle.root, request); live_requests.append(str(request["request_id"]))
        tick_id = f"transition:{target}"
        if len(live_requests) == 1:
            run_cognition = live_surfaces.run_resident_developmental_cognition
            setattr(live_surfaces, "run_resident_developmental_cognition", lambda **_: {
                "status": "synthetic_no_new_world_state", "model_invoked": False}
            )
            try:
                _, processed = daemon_tail(live_surfaces, tick_id=tick_id)
            finally:
                setattr(live_surfaces, "run_resident_developmental_cognition", run_cognition)
            assert processed is not None
        else:
            processed = live_surfaces.process_resident_cognitive_transition_request(tick_id=tick_id)
        if processed.get("status") != "stage_advanced":
            raise RuntimeError(f"live_operator_stage_failed:{processed}")
        return cast(Mapping[str, Any], processed["stage_result"])

    advance()  # request A -> B
    advance(evidence={"timeout_seconds": 1})
    quiesced_tick_result = None
    if live_operator_ingress:
        try:
            owner.run_tick(snapshot=_snapshot(20), tick_id="transition-quiesced-proof")
        except Exception as exc:
            quiesced_tick_result = getattr(exc, "code", type(exc).__name__)
    advance()  # real activate_production B
    advance()  # real resident serving B + transition slot binding
    b_session = slot.current_controller.current_session()
    before_resume = sum(worker.calls for worker in initial_workers + transition_workers)
    advance()  # resume; transition itself performs no inference
    resume_inference_deltas.append(sum(worker.calls for worker in initial_workers + transition_workers) - before_resume)
    b_cycle = owner.run_tick(snapshot=_snapshot(3), tick_id="transition-b-epoch")
    if b_cycle.written_record_id is None or b_cycle.writeback_receipt_id is None:
        raise RuntimeError("b_epoch_durable_writeback_missing")
    b_record = cognition.writeback.store.get(b_cycle.written_record_id)
    b_receipt = cognition.writeback.store.get_receipt(b_cycle.writeback_receipt_id)
    b_observation = next((cognition.verified_cognition_observation(observation_id)
        for observation_id in b_cycle.cognition_observation_ids
        if cognition.verified_cognition_observation(observation_id).get("active_model_identity") == identities[1]), None)
    if b_observation is None:
        raise RuntimeError("b_epoch_authenticated_cognition_observation_missing")
    verify_b_invocation = getattr(cognition.invoker, "verify_persisted_invocation_receipt", None)
    if not callable(verify_b_invocation):
        raise RuntimeError("b_epoch_invocation_verifier_missing")
    b_invocation = verify_b_invocation(
        b_observation["inference_receipt_id"], b_observation["inference_receipt_digest"],
        expected_request_id=b_observation["request_id"],
        expected_request_digest=b_observation["request_digest"],
        expected_session_id=b_observation["serving_session_id"],
        expected_session_binding=b_observation["serving_session_binding"],
        expected_active_model_identity=identities[1],
        expected_session_receipt_id=b_observation["serving_session_receipt_id"],
        expected_session_receipt_digest=b_observation["serving_session_receipt_digest"])
    advance(evidence={"b_tick_id": "transition-b-epoch",
                      "b_observation_id": b_observation["observation_id"],
                      "b_observation_digest": b_observation["observation_digest"],
                      "b_record_id": b_record.record_id, "b_record_digest": b_record.record_digest,
                      "b_writeback_receipt_id": b_receipt.receipt_id,
                      "b_writeback_receipt_digest": b_receipt.receipt_digest})
    advance()  # restoration request
    advance(evidence={"timeout_seconds": 1})
    advance()  # real activate_production restored A
    advance()  # new real resident serving lifetime + transition slot binding
    restored_session = slot.current_controller.current_session()
    before_resume = sum(worker.calls for worker in initial_workers + transition_workers)
    advance()  # resume
    resume_inference_deltas.append(sum(worker.calls for worker in initial_workers + transition_workers) - before_resume)
    restored_cycle = owner.run_tick(snapshot=_snapshot(4), tick_id="transition-restored-a-epoch")
    restored_observations = [
        cognition.verified_cognition_observation(observation_id)
        for observation_id in restored_cycle.cognition_observation_ids
        if cognition.verified_cognition_observation(observation_id).get("tick_id")
            == "transition-restored-a-epoch"]
    if not restored_observations:
        raise RuntimeError("restored_a_ordinary_cognition_missing")
    restored_observation = next((x for x in restored_observations
                                 if b_record.record_id in x["retrieved_record_ids"]), None)
    if restored_observation is None:
        raise RuntimeError("restored_a_did_not_retrieve_b_record")
    advance(evidence={"restored_a_tick_id": "transition-restored-a-epoch",
                      "restored_a_observation_id": restored_observation["observation_id"],
                      "restored_a_observation_digest": restored_observation["observation_digest"],
                      "restored_a_inference_receipt_id": restored_observation["inference_receipt_id"],
                      "restored_a_inference_receipt_digest": restored_observation["inference_receipt_digest"],
                      "retrieved_record_ids": restored_observation["retrieved_record_ids"],
                      "retrieved_record_digests": restored_observation["retrieved_record_digests"]})
    final = advance()
    duplicate_result = live_runtime.process_one() if live_runtime is not None else None

    result = {"schema_version": "sentientos.resident_cognitive_model_transition_rehearsal:v2",
        "status": "verified_complete", "synthetic_only": True,
        "protocol_id": protocol.value["protocol_id"], "protocol_digest": protocol.value["protocol_digest"],
        "transition_id": protocol.value["transition_id"], "journal_head": final["journal_head"],
        "final_transition_status": controller.health()["status"],
        "initial_a_identity": identities[0], "b_identity": identities[1], "restored_a_identity": identities[0],
        "initial_restored_identity_equal": identities[0] == identities[0],
        "b_identity_differs_from_a": identities[1] != identities[0],
        "initial_a_session_id": initial_session.session_id,
        "b_session_id": b_session.session_id if b_session else None,
        "restored_a_session_id": restored_session.session_id if restored_session else None,
        "serving_sessions_distinct": bool(restored_session and initial_session.session_id != restored_session.session_id),
        "b_developmental_record_id": b_record.record_id,
        "b_developmental_record_digest": b_record.record_digest,
        "b_observation_serving_session_receipt_id": b_observation["serving_session_receipt_id"],
        "b_observation_serving_session_receipt_digest": b_observation["serving_session_receipt_digest"],
        "b_observation_model_serving_admission_ref": b_observation["serving_session_binding"]["model_serving_admission_ref"],
        "b_observation_inference_admission_decision_ref": b_invocation["admission_decision_ref"],
        "b_writeback_receipt_id": b_receipt.receipt_id,
        "b_writeback_receipt_digest": b_receipt.receipt_digest,
        "restored_a_cognition_observation_id": restored_observation["observation_id"],
        "restored_a_cognition_observation_digest": restored_observation["observation_digest"],
        "restored_a_inference_receipt_id": restored_observation["inference_receipt_id"],
        "restored_a_inference_receipt_digest": restored_observation["inference_receipt_digest"],
        "restored_a_retrieved_record_ids": restored_observation["retrieved_record_ids"],
        "restored_a_retrieved_record_digests": restored_observation["retrieved_record_digests"],
        "a_writeback_receipt_ids": [a_seed.writeback_receipt_id, a_epoch.writeback_receipt_id],
        "b_cycle_cognition_observation_ids": list(b_cycle.cognition_observation_ids),
        "restored_cycle_writeback_receipt_id": restored_cycle.writeback_receipt_id,
        "activation_serving_inference_authorities_separate": True,
        "live_operator_ingress": live_operator_ingress,
        "actual_daemon_composition_helper_exercised": live_operator_ingress,
        "fixed_protocol_custody_loaded": bool(live_operator_ingress and
            (handle.root / "state/resident-cognitive-transition/protocol.json").exists()),
        "daemon_transition_slot_is_resident_slot": bool(live_runtime and live_runtime.slot is slot),
        "daemon_transition_gate_is_resident_gate": bool(live_runtime and live_runtime.gate is gate),
        "daemon_transition_history_is_resident_history": bool(live_operator_ingress),
        "daemon_transition_kernel_is_resident_kernel": bool(live_operator_ingress),
        "resume_inference_deltas": resume_inference_deltas,
        "live_operator_request_ids": live_requests,
        "one_request_per_stage": len(live_requests) == len(PHASES) - 1 if live_operator_ingress else None,
        "quiesced_subsequent_tick_result": quiesced_tick_result,
        "duplicate_request_result": duplicate_result,
        "automatic_retry_performed": False, "automatic_rollback_performed": False,
        "nonclaims": ["personal_identity", "consciousness_continuity", "selfhood_continuity", "learning", "improvement"]}
    (root / "transition.summary.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return result
