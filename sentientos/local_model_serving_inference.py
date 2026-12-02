"""Separately admitted inference against an opaque, current serving lifetime."""
from __future__ import annotations

import hashlib
import json
import math
import re
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Protocol

from .config import GenerationConfig, ModelCandidate, ModelConfig
from .chat_response_grounding import corrected_gaming_output
from .control_plane_kernel import (
    AdmissionOutcome,
    AuthorityClass,
    ControlActionDecision,
    ControlActionRequest,
    LifecyclePhase,
)
from .governed_local_model_invocation import (
    GovernedLocalModelInvoker,
    GovernedLocalModelResourceInvocationContext,
    LocalModelInvocationBudget,
    LocalModelInvocationDeferred,
    LocalModelInvocationReceipt,
    MAX_INVOCATION_RECEIPT_BYTES,
    MAX_INVOCATION_RECEIPTS,
    validate_receipt,
)
from .governed_local_model_resource_allocation import (
    GovernedLocalModelResourceAllocation,
)
from .local_model_authority import LocalModelAuthorityMap, build_local_model_authority_map, digest_payload
from .local_model_resource_profile import (
    LocalModelResourceProfileError,
    llama_cpp_resource_profile_digest,
    validate_llama_cpp_resource_profile,
)
from .installation_state import InstallationStateError
from .gaming_workload_policy import EffectiveWorkloadMode, GamingWorkloadPolicy, WorkloadMode
from .game_performance_bridge import GAME_PROCESS_CPU_PRESSURE_PERCENT
from .host_resource_policy import (
    host_resource_policy_decision_digest,
    host_resource_policy_decision_from_dict,
)
from .foreground_game_detection import (
    CONSERVATIVE_RESOURCE_GOVERNANCE_FAILURE_STATUSES,
    ForegroundGameDetector,
    ForegroundGameObservation,
    normalize_game_process_names,
)
from .chat_process_generation import (
    ChatProcessGenerationError,
    verify_current_chat_process_handoff,
    verify_stored_chat_process_handoff,
)
from .local_model_production_serving import (
    ProductionServingController,
    ProductionServingError,
    ServingSession,
    read_serving_operation_history,
)
from .host_resource_runtime import (
    HOST_RESOURCE_EVIDENCE_MAX_AGE_SECONDS,
    HostResourceRuntimeCoordinator,
    gpu_telemetry_complete,
    summarize_gpu_telemetry_source,
    validate_evaluation as validate_host_resource_evaluation,
)
from .host_resource_governor import ACTIONABLE_RESOURCE_PRESSURE_LABELS


class ProductionServingInferenceError(RuntimeError):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def _resource_release_admission_witness(
        decision: ControlActionDecision) -> dict[str, Any]:
    """Bind release custody to the exact kernel decision facts used by runtime."""
    return {
        "schema_version": "sentientos.resource_release_admission_witness:v1",
        "outcome": decision.outcome.value,
        "reason_codes": list(decision.reason_codes),
        "current_phase": decision.current_phase.value,
        "requested_phase": decision.requested_phase.value,
        "authority_class": decision.authority_class.value,
        "action_kind": decision.action_kind,
        "actor": decision.actor,
        "target_subsystem": decision.target_subsystem,
        "correlation_id": decision.correlation_id,
        "admission_decision_ref": decision.admission_decision_ref,
    }


def _bounded_thermal_zone_temperatures(snapshot: Any) -> dict[str, float]:
    """Keep bounded, validated thermal measurements in durable decision evidence."""
    values = (snapshot.get("thermal_zone_temperatures_c")
        if isinstance(snapshot, Mapping)
        else getattr(snapshot, "thermal_zone_temperatures_c", None))
    if not isinstance(values, Mapping):
        return {}
    result: dict[str, float] = {}
    for index, (key, raw_temperature) in enumerate(values.items()):
        if index >= 128 or len(result) >= 32:
            break
        if (not isinstance(key, str)
                or re.fullmatch(r"[A-Za-z0-9_.:/-]{1,128}", key) is None
                or isinstance(raw_temperature, bool)
                or not isinstance(raw_temperature, (int, float))
                or not math.isfinite(float(raw_temperature))
                or not 0 <= float(raw_temperature) <= 150):
            continue
        result[key] = float(raw_temperature)
    return result


class ForegroundGameObserver(Protocol):
    def observe(self, process_names: tuple[str, ...] | list[str]) -> ForegroundGameObservation: ...


def unavailable_chat_process_software_generation() -> dict[str, Any]:
    """Describe the unimplemented chat-process generation issuer without inferring one."""
    return {
        "status": "unavailable",
        "reason_code": "authenticated_chat_process_generation_issuer_not_composed",
        "generation_identity": None,
        "process_instance_id": None,
    }


def _resource_release_correlation(trigger_kind: str, trigger_correlation: str, *,
        bind_active_invocation: bool = False,
        active_invocation_reference: Mapping[str, str] | None = None) -> str:
    context = (trigger_correlation if trigger_kind == "deferred_inference" else
        trigger_kind + ":" + trigger_correlation)
    suffix = hashlib.sha256(context.encode("utf-8")).hexdigest()[:24]
    if not bind_active_invocation:
        return "production-chat-resource-release-" + suffix
    if not isinstance(active_invocation_reference, Mapping):
        return "active-resource-release::" + suffix
    return "active-resource-release:" + digest_payload(
        dict(active_invocation_reference)) + ":" + suffix


class ProductionServingInferenceController:
    """Narrow bridge; callers provide an operation, never a model or its custody."""

    __slots__ = ("_serving", "_runtime_handoff_id", "_receipt_capacity_lock",
                 "_workload_lock", "_workload_mode", "_game_process_names",
                 "_foreground_game_detector", "_host_resource_observation_owner",
                 "_active_invoker_lock", "_active_invoker",
                 "_resource_reconciliation_wakeup", "_preemption_lock",
                 "_last_active_game_preemption_attempt",
                 "_last_active_host_resource_sample_at")

    RESOURCE_RECONCILIATION_INTERVAL_SECONDS = 5.0
    ACTIVE_RESOURCE_PRIORITY_RECONCILIATION_INTERVAL_SECONDS = 0.5
    GPU_RESIDENCY_PRIORITY_RECONCILIATION_INTERVAL_SECONDS = 1.0

    def __init__(self, serving_controller: ProductionServingController, *,
                 runtime_handoff_id: str | None = None,
                 foreground_game_detector: ForegroundGameObserver | None = None,
                 host_resource_observation_owner: HostResourceRuntimeCoordinator | None = None) -> None:
        if not isinstance(serving_controller, ProductionServingController):
            raise ProductionServingInferenceError("production_serving_controller_required")
        if (host_resource_observation_owner is not None
                and type(host_resource_observation_owner) is not HostResourceRuntimeCoordinator):
            raise ProductionServingInferenceError("exact_host_resource_observation_owner_required")
        self._serving = serving_controller
        self._runtime_handoff_id = runtime_handoff_id
        self._receipt_capacity_lock = threading.Lock()
        self._workload_lock = threading.Lock()
        self._workload_mode: WorkloadMode = "normal"
        self._game_process_names: tuple[str, ...] = ()
        self._foreground_game_detector = foreground_game_detector or ForegroundGameDetector()
        self._host_resource_observation_owner = host_resource_observation_owner
        self._active_invoker_lock = threading.Lock()
        self._active_invoker: GovernedLocalModelInvoker | None = None
        self._resource_reconciliation_wakeup: Callable[[], None] | None = None
        self._preemption_lock = threading.Lock()
        self._last_active_game_preemption_attempt: (
            tuple[str, ...] | None) = None
        self._last_active_host_resource_sample_at: float | None = None

    def cancel_pending_generation(self, *, reason: str = "client_disconnect",
                                 cancellation_admission_decision: ControlActionDecision | None = None) -> bool:
        """Forward cancellation to the exact governed invocation currently in flight."""
        with self._active_invoker_lock:
            invoker = self._active_invoker
        if invoker is None:
            return False
        if cancellation_admission_decision is None:
            return invoker.cancel_pending_generation(reason=reason)
        return invoker.cancel_pending_generation(reason=reason,
            cancellation_admission_decision=cancellation_admission_decision)

    def _active_inference_request_reference(self) -> Mapping[str, str] | None:
        with self._active_invoker_lock:
            invoker = self._active_invoker
        if invoker is None:
            return None
        return invoker.active_invocation_request_reference()

    @staticmethod
    def _active_invocation_attempt_key(session_id: str, purpose: str,
            invoker: GovernedLocalModelInvoker) -> tuple[str, ...] | None:
        """Deduplicate against the request identity, not a recyclable object id."""
        reference = invoker.active_invocation_request_reference()
        if (not isinstance(reference, Mapping)
                or set(reference) != {"request_id", "request_digest", "correlation_id"}
                or not all(isinstance(reference.get(key), str) and reference.get(key)
                    for key in ("request_id", "request_digest", "correlation_id"))):
            return None
        return (session_id, purpose, digest_payload(dict(reference)))

    def resource_reconciliation_interval_seconds(self) -> float:
        """Poll resource governance faster while optional inference is active.

        The active path can observe host pressure and request governed
        cancellation, or prioritize a verified gaming workload. It runs more
        often only while a backend invocation is pending.
        """
        with self._active_invoker_lock:
            inference_active = self._active_invoker is not None
        if inference_active:
            return self.ACTIVE_RESOURCE_PRIORITY_RECONCILIATION_INTERVAL_SECONDS
        # Automatic game detection must release optional GPU residency quickly
        # when a game starts, even while no inference request is active. Keep
        # the faster cadence scoped to an actually resident GPU-backed model
        # under the automatic workload policy; ordinary idle chat retains the
        # lower-cost baseline cadence.
        if self.current_workload_mode() == "automatic":
            session = self._serving.current_session()
            load_configuration = (session.binding.get("load_configuration")
                if session is not None else None)
            gpu_layers = (load_configuration.get("n_gpu_layers")
                if isinstance(load_configuration, Mapping) else None)
            if type(gpu_layers) is int and 1 <= gpu_layers <= 256:
                return self.GPU_RESIDENCY_PRIORITY_RECONCILIATION_INTERVAL_SECONDS
        return self.RESOURCE_RECONCILIATION_INTERVAL_SECONDS

    def set_resource_reconciliation_wakeup(
            self, callback: Callable[[], None] | None) -> None:
        """Bind a scheduler wakeup; it carries no decision or effect authority."""
        if callback is not None and not callable(callback):
            raise TypeError("resource_reconciliation_wakeup_must_be_callable")
        with self._active_invoker_lock:
            self._resource_reconciliation_wakeup = callback

    def _notify_resource_reconciliation_wakeup(self) -> None:
        with self._active_invoker_lock:
            callback = self._resource_reconciliation_wakeup
        if callback is not None:
            try:
                callback()
            except Exception:
                # A failed optimization must not fail a governed inference.
                pass

    def _observe_host_resources(self, correlation_id: str, *,
                                observation_namespace: str = "local-chat-inference") -> dict[str, Any]:
        owner = self._host_resource_observation_owner
        observation_id = observation_namespace + "-" + hashlib.sha256(
            correlation_id.encode("utf-8")).hexdigest()[:32]
        if owner is None:
            return {"schema_version": "sentientos.production_chat_host_resource_observation:v1",
                    "status": "not_configured", "observation_correlation_id": observation_id,
                    "no_effect_authority": True}
        try:
            evaluation = owner.run_cycle(correlation_id=observation_id)
        except Exception as exc:
            return {"schema_version": "sentientos.production_chat_host_resource_observation:v1",
                    "status": "unavailable", "observation_correlation_id": observation_id,
                    "reason_code": "collector_owner_error_" + type(exc).__name__,
                    "no_effect_authority": True}
        if evaluation is None:
            return {"schema_version": "sentientos.production_chat_host_resource_observation:v1",
                    "status": "unavailable", "observation_correlation_id": observation_id,
                    "reason_code": "observation_not_admitted",
                    "no_effect_authority": True}
        validation = validate_host_resource_evaluation(evaluation)
        if not validation.ok or not evaluation.no_effect_authority:
            return {"schema_version": "sentientos.production_chat_host_resource_observation:v1",
                    "status": "invalid", "observation_correlation_id": observation_id,
                    "reason_code": "observation_validation_failed",
                    "no_effect_authority": True}
        return {
            "schema_version": "sentientos.production_chat_host_resource_observation:v1",
            "status": "current", "evaluation_id": evaluation.evaluation_id,
            "observation_correlation_id": evaluation.epoch.correlation_id,
            "epoch_id": evaluation.epoch.epoch_id, "snapshot_id": evaluation.snapshot.snapshot_id,
            "report_id": evaluation.pressure_report.report_id,
            "report_digest": evaluation.policy_decision.report_digest,
            "policy_decision_id": evaluation.policy_decision.decision_id,
            "policy_decision_status": evaluation.policy_decision.status,
            "policy_decision_digest": host_resource_policy_decision_digest(
                evaluation.policy_decision),
            "policy_decision": json.loads(json.dumps(
                evaluation.policy_decision.to_dict(), sort_keys=True)),
            "policy_proposal_only": evaluation.policy_decision.proposal_only,
            "semantic_digest": evaluation.semantic_digest,
            "observed_at": evaluation.epoch.observed_at,
            "pressure_labels": list(evaluation.pressure_report.pressure_labels),
            "thermal_zone_temperatures_c": _bounded_thermal_zone_temperatures(
                evaluation.snapshot),
            "cpu_utilization_percent": evaluation.snapshot.cpu_utilization_percent,
            "ram_utilization_percent": evaluation.snapshot.ram_utilization_percent,
            "gpu_utilization_percent": evaluation.snapshot.gpu_utilization_percent,
            "vram_utilization_percent": evaluation.snapshot.vram_utilization_percent,
            "gpu_telemetry_sources": [
                summarize_gpu_telemetry_source(result)
                for result in evaluation.epoch.results
                if result.collector_id == "nvidia_gpu"
            ],
            "gpu_telemetry_available": (
                evaluation.snapshot.gpu_utilization_percent is not None
                or evaluation.snapshot.vram_utilization_percent is not None),
            "gpu_telemetry_complete": gpu_telemetry_complete(
                evaluation.epoch.results),
            "no_effect_authority": True,
        }

    def _latest_cached_host_resources(
            self, *, max_age_seconds: float = HOST_RESOURCE_EVIDENCE_MAX_AGE_SECONDS
            ) -> dict[str, Any] | None:
        """Summarize a fresh cached sample without starting or waiting for collection."""
        owner = self._host_resource_observation_owner
        getter = getattr(owner, "latest_evaluation", None)
        if not callable(getter):
            return None
        try:
            evaluation = getter(max_age_seconds=max_age_seconds)
        except Exception:
            return None
        if (evaluation is None
                or not validate_host_resource_evaluation(evaluation).ok
                or not evaluation.no_effect_authority):
            return None
        return {
            "status": "current",
            "evaluation_id": evaluation.evaluation_id,
            "semantic_digest": evaluation.semantic_digest,
            "epoch_id": evaluation.epoch.epoch_id,
            "observation_correlation_id": evaluation.epoch.correlation_id,
            "snapshot_id": evaluation.snapshot.snapshot_id,
            "report_id": evaluation.pressure_report.report_id,
            "report_digest": evaluation.policy_decision.report_digest,
            "policy_decision_id": evaluation.policy_decision.decision_id,
            "policy_decision_status": evaluation.policy_decision.status,
            "policy_decision_digest": host_resource_policy_decision_digest(
                evaluation.policy_decision),
            "policy_decision": json.loads(json.dumps(
                evaluation.policy_decision.to_dict(), sort_keys=True)),
            "policy_proposal_only": evaluation.policy_decision.proposal_only,
            "observed_at": evaluation.epoch.observed_at,
            "pressure_labels": list(evaluation.pressure_report.pressure_labels),
            "thermal_zone_temperatures_c": _bounded_thermal_zone_temperatures(
                evaluation.snapshot),
            "cpu_utilization_percent": evaluation.snapshot.cpu_utilization_percent,
            "ram_utilization_percent": evaluation.snapshot.ram_utilization_percent,
            "gpu_utilization_percent": evaluation.snapshot.gpu_utilization_percent,
            "vram_utilization_percent": evaluation.snapshot.vram_utilization_percent,
            "gpu_telemetry_sources": [
                summarize_gpu_telemetry_source(result)
                for result in evaluation.epoch.results
                if result.collector_id == "nvidia_gpu"
            ],
            "gpu_telemetry_available": (
                evaluation.snapshot.gpu_utilization_percent is not None
                or evaluation.snapshot.vram_utilization_percent is not None),
            "gpu_telemetry_complete": gpu_telemetry_complete(
                evaluation.epoch.results),
            "no_effect_authority": True,
        }

    def _host_observation_is_current_for_release(
            self, observation: Mapping[str, Any]) -> bool:
        """Bind deferred-request evidence to the exact fresh owner cache entry."""
        owner = self._host_resource_observation_owner
        if owner is None:
            return False
        evaluation = owner.latest_evaluation(
            max_age_seconds=HOST_RESOURCE_EVIDENCE_MAX_AGE_SECONDS)
        if (evaluation is None or not validate_host_resource_evaluation(evaluation).ok
                or not evaluation.no_effect_authority):
            return False
        expected = {
            "status": "current",
            "evaluation_id": evaluation.evaluation_id,
            "semantic_digest": evaluation.semantic_digest,
            "epoch_id": evaluation.epoch.epoch_id,
            "observation_correlation_id": evaluation.epoch.correlation_id,
            "snapshot_id": evaluation.snapshot.snapshot_id,
            "report_id": evaluation.pressure_report.report_id,
            "report_digest": evaluation.policy_decision.report_digest,
            "policy_decision_id": evaluation.policy_decision.decision_id,
            "policy_decision_status": evaluation.policy_decision.status,
            "policy_decision_digest": host_resource_policy_decision_digest(
                evaluation.policy_decision),
            "policy_decision": json.loads(json.dumps(
                evaluation.policy_decision.to_dict(), sort_keys=True)),
            "policy_proposal_only": evaluation.policy_decision.proposal_only,
            "observed_at": evaluation.epoch.observed_at,
            "pressure_labels": list(evaluation.pressure_report.pressure_labels),
            "cpu_utilization_percent": evaluation.snapshot.cpu_utilization_percent,
            "ram_utilization_percent": evaluation.snapshot.ram_utilization_percent,
            "gpu_utilization_percent": evaluation.snapshot.gpu_utilization_percent,
            "vram_utilization_percent": evaluation.snapshot.vram_utilization_percent,
            "thermal_zone_temperatures_c": _bounded_thermal_zone_temperatures(
                evaluation.snapshot),
            "gpu_telemetry_sources": [
                summarize_gpu_telemetry_source(result)
                for result in evaluation.epoch.results
                if result.collector_id == "nvidia_gpu"],
            "gpu_telemetry_available": (
                evaluation.snapshot.gpu_utilization_percent is not None
                or evaluation.snapshot.vram_utilization_percent is not None),
            "gpu_telemetry_complete": gpu_telemetry_complete(
                evaluation.epoch.results),
            "no_effect_authority": True,
        }
        return all(observation.get(key) == value for key, value in expected.items())

    def set_workload_mode(self, mode: str,
                          game_process_names: tuple[str, ...] | list[str] = ()) -> WorkloadMode:
        """Set a process-local chat budget mode; this grants no host authority."""
        validated = GamingWorkloadPolicy.validate_mode(mode)
        names = (normalize_game_process_names(game_process_names)
                 if validated == "automatic" else ())
        with self._workload_lock:
            self._workload_mode = validated
            self._game_process_names = names
        if validated in {"automatic", "gaming"}:
            self._notify_resource_reconciliation_wakeup()
        return validated

    def current_workload_mode(self) -> WorkloadMode:
        with self._workload_lock:
            return self._workload_mode

    def current_workload_state(self) -> dict[str, Any]:
        with self._workload_lock:
            configured_mode = self._workload_mode
            names = self._game_process_names
        if configured_mode != "automatic":
            effective: EffectiveWorkloadMode = configured_mode
            evidence: dict[str, Any] = {
                "configured_mode": configured_mode,
                "mode_source": "operator_selected",
                "observation_status": "not_requested",
                "game_foreground": None,
                "process_name_digest": None,
                "observed_at": None,
                "transport_provenance": None,
            }
        else:
            observed = self._foreground_game_detector.observe(names)
            if observed.status == "available":
                if observed.game_foreground is True:
                    effective, source = "gaming", "foreground_allowlist_match"
                elif observed.game_process_running is True:
                    effective, source = "gaming", "allowlisted_game_process_running"
                elif observed.game_process_running is False:
                    effective, source = "normal", "foreground_allowlist_no_match"
                else:
                    effective, source = "gaming", "game_process_observation_unavailable_conservative_gaming"
            else:
                # If automatic detection is unavailable, keep the safer low-work profile.
                effective = "gaming"
                source = "foreground_observation_unavailable_conservative_gaming"
            evidence = {
                "configured_mode": "automatic", "mode_source": source,
                "observation_status": observed.status,
                "game_foreground": observed.game_foreground,
                "game_process_running": observed.game_process_running,
                "running_process_name_digests": (
                    list(observed.running_process_name_digests)
                    if observed.running_process_name_digests is not None else None),
                "process_name_digest": observed.process_name_digest,
                "observed_at": observed.observed_at,
                "transport_provenance": (dict(observed.transport_provenance)
                    if observed.transport_provenance is not None else None),
            }
        state = {"mode": configured_mode, "effective_mode": effective, **evidence}
        if configured_mode == "automatic":
            state["configured_game_process_names"] = list(names)
        return state

    def _release_workload_evidence_is_current(
            self, trigger_kind: str,
            expected_configured_mode: str | None = None) -> bool:
        """Recheck workload authorization at the release admission boundary."""
        current = self.current_workload_state()
        if expected_configured_mode == "gaming" or trigger_kind in {
                "gaming_profile_resource_reconciliation",
                "active_gaming_profile_resource_reconciliation",
                "idle_gaming_profile_gpu_residency"}:
            return (current.get("configured_mode") == "gaming"
                and current.get("mode_source") == "operator_selected"
                and current.get("observation_status") == "not_requested")
        if expected_configured_mode == "automatic" and trigger_kind in {
                "conservative_automatic_gaming_resource_reconciliation",
                "active_conservative_automatic_gaming_resource_reconciliation"}:
            return (current.get("configured_mode") == "automatic"
                and current.get("mode_source") in {
                    "foreground_observation_unavailable_conservative_gaming",
                    "game_process_observation_unavailable_conservative_gaming"}
                and current.get("observation_status") in
                    CONSERVATIVE_RESOURCE_GOVERNANCE_FAILURE_STATUSES)
        if (expected_configured_mode == "normal"
                and trigger_kind in {"idle_game_frame_pressure_reconciliation",
                    "idle_game_performance_gpu_residency",
                    "idle_host_gpu_resource_reconciliation",
                    "idle_host_memory_resource_reconciliation"}):
            if current.get("configured_mode") != "normal":
                return False
            if trigger_kind == "idle_game_performance_gpu_residency":
                getter = getattr(self._serving._kernel,
                    "current_verified_game_performance_evidence", None)
                try:
                    performance = getter() if callable(getter) else None
                except Exception:
                    performance = None
                return (isinstance(performance, Mapping)
                    and isinstance(performance.get("message_id"), str))
            return True
        provenance = current.get("transport_provenance")
        return (current.get("configured_mode") == "automatic"
            and current.get("observation_status") == "available"
            and (current.get("game_foreground") is True
                or current.get("game_process_running") is True)
            and isinstance(provenance, Mapping)
            and isinstance(provenance.get("message_id"), str))

    def _software_generation_attribution(self) -> dict[str, Any]:
        if self._runtime_handoff_id is None:
            return unavailable_chat_process_software_generation()
        try:
            return verify_current_chat_process_handoff(
                handle=self._serving._handle, handoff_id=self._runtime_handoff_id)
        except ChatProcessGenerationError as exc:
            raise ProductionServingInferenceError("chat_process_generation_handoff_invalid") from exc

    def current_conversation_model_identity(self) -> Mapping[str, Any]:
        """Return stable activation/model provenance, never a worker-lifetime identity."""
        session = self._serving.current_session()
        if session is None:
            raise ProductionServingInferenceError("current_serving_session_required")
        binding = session.binding
        return {
            key: binding[key]
            for key in (
                "installation_identity", "activation_state_semantic_digest", "activation_generation",
                "activation_predecessor_state_digest",
                "activation_receipt_id", "activation_receipt_semantic_digest", "model_id",
                "observed_loaded_model_identity", "artifact_id", "artifact_sha256",
                "runtime_id", "authority_map_digest", "serving_receipt_id",
                "serving_receipt_semantic_digest", "serving_operation_attempt_id",
                "serving_operation_attempt_semantic_digest",
            )
        }

    def resource_allocation_matches_current_serving(
            self, allocation: GovernedLocalModelResourceAllocation) -> bool:
        """Bind each production inference debit to the serving admission's allocation."""
        if type(allocation) is not GovernedLocalModelResourceAllocation:
            return False
        session = self._serving.current_session()
        if session is None:
            return False
        binding = session.binding.get("governed_inference_entitlement_binding")
        expected = {
            "allocation_id": allocation.allocation_id,
            "allocation_digest": allocation.allocation_digest,
            "allocator_id": allocation.allocator_id,
            "resource_kind": allocation.resource_kind,
            "policy_digest": allocation.policy_digest,
            "policy_epoch": allocation.epoch,
            "principal_binding_digest": allocation.principal_binding_digest,
            "max_gpu_layers": allocation.resource_specific_bounds.max_gpu_layers,
        }
        return (isinstance(binding, Mapping)
            and binding.get("schema_version") ==
                "sentientos.governed_local_model_serving_entitlement_binding:v2"
            and binding.get("binding_scope") == "inference_call_entitlement"
            and all(binding.get(key) == value for key, value in expected.items()))

    @staticmethod
    def _authority(session: ServingSession) -> LocalModelAuthorityMap:
        binding = session.binding
        load = binding["load_configuration"]
        candidate_options: dict[str, Any] = {"gpu_layers": int(load["n_gpu_layers"])}
        profile = load.get("resource_profile")
        if profile is not None:
            try:
                profile = validate_llama_cpp_resource_profile(profile)
            except LocalModelResourceProfileError as exc:
                raise ProductionServingInferenceError("serving_resource_profile_invalid") from exc
            profile_digest = llama_cpp_resource_profile_digest(profile)
            if (load.get("resource_profile_digest") != profile_digest
                    or profile["n_ctx"] != int(load["n_ctx"])
                    or profile["n_gpu_layers"] != int(load["n_gpu_layers"])
                    or ("n_threads" in load and load["n_threads"] != profile["n_threads"])):
                raise ProductionServingInferenceError("serving_resource_profile_mismatch")
            candidate_options["resource_profile_digest"] = profile_digest
            for name in ("n_threads", "n_threads_batch", "n_batch", "n_ubatch"):
                if profile[name]:
                    candidate_options[name] = profile[name]
        config = ModelConfig(
            [ModelCandidate(Path(str(binding["artifact_path"])), "llama_cpp", str(binding["model_id"]),
                            candidate_options)],
            default_engine="llama_cpp",
            max_context_tokens=int(load["n_ctx"]),
            generation=GenerationConfig(max_new_tokens=8, temperature=0, top_p=1),
        )
        authority = build_local_model_authority_map(
            config, allowed_roots=[Path(str(binding["artifact_path"])).parent],
            observed_at="1970-01-01T00:00:00+00:00")
        if authority.map_digest != binding["authority_map_digest"]:
            raise ProductionServingInferenceError("serving_authority_map_digest_mismatch")
        return authority

    def _release_after_host_pressure(
            self, session: ServingSession, model: Any,
            receipt: LocalModelInvocationReceipt | None,
            *, resource_observation: Mapping[str, Any] | None = None,
            workload_evidence: Mapping[str, Any] | None = None,
            trigger_correlation_id: str | None = None,
            trigger_kind: str = "deferred_inference",
            preempt_active_generation: bool = False,
            serving_entitlement_binding: Mapping[str, Any] | None = None,
            resource_entitlement_observation: Mapping[str, Any] | None = None,
            preemption_cause: Mapping[str, Any] | None = None
            ) -> dict[str, Any] | None:
        """Release optional chat residency after exact game/profile and host evidence."""
        if receipt is not None:
            if (receipt.status != "deferred"
                    or not any(reason.endswith(
                        "deferred_local_model_inference_under_host_pressure_during_game")
                        for reason in receipt.reason_codes)):
                return None
            request_linkage = receipt.request.get("linkage")
            if not isinstance(request_linkage, Mapping):
                return None
            resource_observation = request_linkage.get("host_resource_observation")
            workload_evidence = request_linkage.get("workload_evidence")
            trigger_correlation_id = receipt.request.get("correlation_id")
            trigger_kind = "deferred_inference"
        if not isinstance(resource_observation, Mapping) or not isinstance(workload_evidence, Mapping):
            return None
        entitlement_release = trigger_kind in {
            "call_entitlement_exhausted", "resource_entitlement_invalidated"}
        if entitlement_release and (
                not isinstance(serving_entitlement_binding, Mapping)
                or not isinstance(resource_entitlement_observation, Mapping)
                or (trigger_kind == "call_entitlement_exhausted"
                    and (resource_entitlement_observation.get("entitlement_status") != "exhausted"
                        or resource_entitlement_observation.get(
                            "remaining_call_entitlement") != 0))
                or (trigger_kind == "resource_entitlement_invalidated"
                    and resource_entitlement_observation.get("entitlement_status") !=
                        "invalidated")):
            return None
        selected_gaming_profile = trigger_kind in {
            "gaming_profile_resource_reconciliation",
            "active_gaming_profile_resource_reconciliation",
        }
        general_gpu_pressure = trigger_kind == "idle_host_gpu_resource_reconciliation"
        general_memory_pressure = trigger_kind == "idle_host_memory_resource_reconciliation"
        conservative_automatic_profile = trigger_kind in {
            "conservative_automatic_gaming_resource_reconciliation",
            "active_conservative_automatic_gaming_resource_reconciliation",
        }
        if entitlement_release:
            game_message_id = None
        elif selected_gaming_profile:
            if (workload_evidence.get("configured_mode") != "gaming"
                    or workload_evidence.get("mode_source") != "operator_selected"
                    or workload_evidence.get("observation_status") != "not_requested"):
                return None
            game_message_id = None
        elif conservative_automatic_profile:
            if (workload_evidence.get("configured_mode") != "automatic"
                    or workload_evidence.get("mode_source") not in {
                        "foreground_observation_unavailable_conservative_gaming",
                        "game_process_observation_unavailable_conservative_gaming"}
                    or workload_evidence.get("observation_status") not in
                        CONSERVATIVE_RESOURCE_GOVERNANCE_FAILURE_STATUSES):
                return None
            game_message_id = None
        elif general_gpu_pressure or general_memory_pressure:
            if workload_evidence.get("configured_mode") != "normal":
                return None
            game_message_id = None
        else:
            provenance = workload_evidence.get("transport_provenance")
            if not isinstance(provenance, Mapping):
                return None
            game_message_id = provenance.get("message_id")
        labels = resource_observation.get("pressure_labels")
        if entitlement_release:
            labels = []
        if (not entitlement_release and (resource_observation.get("status") != "current"
                or resource_observation.get("no_effect_authority") is not True
                or not isinstance(labels, (tuple, list))
                or not all(isinstance(label, str) for label in labels)
                or not set(labels).intersection(
                    {"gpu_pressure"} if general_gpu_pressure else
                    {"memory_pressure"} if general_memory_pressure
                    else ACTIONABLE_RESOURCE_PRESSURE_LABELS)
                or (not selected_gaming_profile and not conservative_automatic_profile
                    and not general_gpu_pressure and not general_memory_pressure and (
                    workload_evidence.get("observation_status") != "available"
                    or (workload_evidence.get("game_foreground") is not True
                        and workload_evidence.get("game_process_running") is not True)
                    or not isinstance(game_message_id, str))))):
            return None
        if (trigger_kind == "deferred_inference"
                and not self._host_observation_is_current_for_release(
                    resource_observation)):
            return None
        if not isinstance(trigger_correlation_id, str) or not trigger_correlation_id:
            return None
        if preemption_cause is not None:
            cause_reference = preemption_cause.get(
                "cancellation_admission_decision_ref")
            cause_request = preemption_cause.get(
                "active_inference_request_reference")
            if (set(preemption_cause) != {
                    "schema_version", "cancellation_admission_decision_ref",
                    "active_inference_request_reference"}
                    or preemption_cause.get("schema_version") !=
                        "sentientos.host_resource_preemption_cause:v1"
                    or not isinstance(cause_reference, str)
                    or not cause_reference.startswith("kernel_decision:")
                    or not isinstance(cause_request, Mapping)
                    or set(cause_request) != {
                        "request_id", "request_digest", "correlation_id"}
                    or not isinstance(cause_request.get("request_id"), str)
                    or not 1 <= len(cause_request["request_id"]) <= 128
                    or not isinstance(cause_request.get("request_digest"), str)
                    or re.fullmatch(r"[0-9a-f]{64}",
                        cause_request["request_digest"]) is None
                    or not isinstance(cause_request.get("correlation_id"), str)
                    or not 1 <= len(cause_request["correlation_id"]) <= 256):
                return None
        source_correlation = trigger_correlation_id
        active_inference_request_reference = (
            self._active_inference_request_reference()
            if preempt_active_generation else None)
        release_correlation = _resource_release_correlation(trigger_kind,
            source_correlation, bind_active_invocation=preempt_active_generation,
            active_invocation_reference=active_inference_request_reference)
        loaded_identity = getattr(model, "active_identity", None)
        if loaded_identity is None or not callable(getattr(loaded_identity, "to_dict", None)):
            return None
        if (not entitlement_release and not self._release_workload_evidence_is_current(
                trigger_kind, str(workload_evidence.get("configured_mode")))):
            return None
        profile_release = selected_gaming_profile or conservative_automatic_profile
        host_release_evidence = {
            "schema_version": ("sentientos.production_local_model_resource_entitlement_release_evidence:v2"
                if entitlement_release else
                "sentientos.production_host_gpu_pressure_release_evidence:v1"
                if general_gpu_pressure else
                "sentientos.production_host_memory_pressure_release_evidence:v1"
                if general_memory_pressure else
                "sentientos.production_gaming_profile_host_resource_release_evidence:v1"
                if selected_gaming_profile else
                "sentientos.production_conservative_automatic_gaming_host_resource_release_evidence:v1"
                if conservative_automatic_profile else
                "sentientos.production_game_host_resource_release_evidence:v2"),
            "trigger_kind": trigger_kind,
            "trigger_correlation_id": source_correlation,
            "observation_correlation_id": resource_observation.get(
                "observation_correlation_id"),
            "host_report_id": resource_observation.get("report_id"),
            "host_report_digest": resource_observation.get("report_digest"),
            "observed_at": resource_observation.get("observed_at"),
            "pressure_labels": list(labels or []),
        }
        if entitlement_release:
            host_release_evidence.update({
                "resource_entitlement_observation": dict(
                    resource_entitlement_observation or {}),
                "serving_session_id": session.session_id,
                "active_inference_preemption_requested": False,
            })
        elif general_gpu_pressure:
            load_configuration = session.binding.get("load_configuration")
            gpu_layers = (load_configuration.get("n_gpu_layers")
                if isinstance(load_configuration, Mapping) else None)
            host_release_evidence.update({
                "serving_session_id": session.session_id,
                "model_gpu_layers": gpu_layers,
                "gpu_utilization_percent": resource_observation.get(
                    "gpu_utilization_percent"),
                "vram_utilization_percent": resource_observation.get(
                    "vram_utilization_percent"),
                "active_inference_preemption_requested": False,
            })
        elif general_memory_pressure:
            load_configuration = session.binding.get("load_configuration")
            gpu_layers = (load_configuration.get("n_gpu_layers")
                if isinstance(load_configuration, Mapping) else None)
            host_release_evidence.update({
                "serving_session_id": session.session_id,
                "model_gpu_layers": gpu_layers,
                "ram_utilization_percent": resource_observation.get(
                    "ram_utilization_percent"),
                "active_inference_preemption_requested": False,
            })
        elif selected_gaming_profile:
            host_release_evidence.update({
                "workload_mode": "gaming",
                "workload_mode_source": "operator_selected",
                "workload_observation_status": "not_requested",
            })
        elif conservative_automatic_profile:
            host_release_evidence.update({
                "configured_mode": "automatic",
                "workload_mode": "gaming",
                "workload_mode_source": workload_evidence.get("mode_source"),
                "workload_observation_status": workload_evidence.get(
                    "observation_status"),
            })
        else:
            host_release_evidence.update({
                "game_workload_message_id": game_message_id,
                "active_inference_preemption_requested": preempt_active_generation,
                "gpu_utilization_percent": resource_observation.get(
                    "gpu_utilization_percent"),
                "vram_utilization_percent": resource_observation.get(
                    "vram_utilization_percent"),
            })
        reason_code = ("governed_resource_entitlement_invalidated"
            if trigger_kind == "resource_entitlement_invalidated" else
            "governed_call_entitlement_exhausted" if entitlement_release else
            "host_gpu_pressure_observed" if general_gpu_pressure else
            "host_memory_pressure_observed" if general_memory_pressure else
            "selected_gaming_profile_host_pressure" if selected_gaming_profile
            else "conservative_automatic_profile_host_pressure"
            if conservative_automatic_profile
            else "verified_game_host_pressure")
        actor = ("production_chat_host_resource_governor"
            if general_gpu_pressure or general_memory_pressure else
            "production_chat_resource_entitlement_governor" if entitlement_release else
            "production_chat_workload_resource_governor" if profile_release
            else "production_chat_game_resource_governor")
        metadata: dict[str, Any] = {
            "correlation_id": release_correlation,
            "purpose": "local_model_resource_release",
            "reason_code": reason_code,
            "target_subsystem": "production_chat",
            "serving_session_id": session.session_id,
            "model_identity_digest": digest_payload(loaded_identity.to_dict()),
            "resource_observation": host_release_evidence,
        }
        if entitlement_release and serving_entitlement_binding is not None:
            metadata["serving_entitlement_binding"] = dict(
                serving_entitlement_binding)
        if preempt_active_generation:
            metadata["active_inference_preemption_requested"] = True
            metadata["active_inference_request_reference"] = (
                dict(active_inference_request_reference)
                if isinstance(active_inference_request_reference, Mapping) else None)
        decision = self._serving._kernel.admit(ControlActionRequest(
            action_kind="local_model_resource_release",
            authority_class=AuthorityClass.LOCAL_MODEL_RESOURCE_RELEASE,
            actor=actor,
            target_subsystem="production_chat",
            requested_phase=LifecyclePhase.RUNTIME,
            metadata=metadata,
        ))
        admission_record = self._serving._kernel.recorded_decision_payload(
            decision)
        release_policy_binding = None
        admission_delegated = (admission_record.get("delegated_outcomes")
            if isinstance(admission_record, Mapping) else None)
        admission_governor = (admission_delegated.get("runtime_governor")
            if isinstance(admission_delegated, Mapping) else None)
        admission_evidence_refs = (admission_governor.get("evidence_refs")
            if isinstance(admission_governor, Mapping) else None)
        release_evidence = (admission_evidence_refs.get(
            "resource_observation_evidence")
            if isinstance(admission_evidence_refs, Mapping) else None)
        candidate_policy_binding = (release_evidence.get("host_policy_binding")
            if isinstance(release_evidence, Mapping) else None)
        if isinstance(candidate_policy_binding, Mapping):
            candidate_policy = candidate_policy_binding.get("policy_decision")
            parsed_policy = (host_resource_policy_decision_from_dict(candidate_policy)
                if isinstance(candidate_policy, Mapping) else None)
            if (parsed_policy is not None
                    and candidate_policy_binding.get("schema_version") ==
                        "sentientos.host_resource_policy_admission_binding:v1"
                    and candidate_policy_binding.get("policy_decision_id") ==
                        parsed_policy.decision_id
                    and candidate_policy_binding.get("policy_decision_status") ==
                        parsed_policy.status
                    and candidate_policy_binding.get("policy_decision_digest") ==
                        host_resource_policy_decision_digest(parsed_policy)
                    and candidate_policy_binding.get("policy_proposal_only") is True
                    and parsed_policy.report_id == host_release_evidence.get(
                        "host_report_id")
                    and parsed_policy.report_digest == host_release_evidence.get(
                        "host_report_digest")):
                release_policy_binding = dict(candidate_policy_binding)
        kernel_recorded_decision = admission_record is not None
        decision_valid = (
            decision.allowed
            and decision.outcome == AdmissionOutcome.ALLOW
            and decision.authority_class == AuthorityClass.LOCAL_MODEL_RESOURCE_RELEASE
            and decision.action_kind == "local_model_resource_release"
            and decision.actor == actor
            and decision.target_subsystem == "production_chat"
            and decision.correlation_id == release_correlation
            and kernel_recorded_decision
        )
        close_completed = False
        close_failure: str | None = None
        post_release_observation: dict[str, Any] | None = None
        resource_measurement_comparison: dict[str, Any] | None = None
        worker_exit_observed: bool | None = None
        active_inference_cancellation_confirmed: bool | None = None
        if decision_valid:
            try:
                if preempt_active_generation:
                    active_inference_cancellation_confirmed = (
                        self.cancel_pending_generation(reason="workload_transition",
                            cancellation_admission_decision=decision))
                    if not active_inference_cancellation_confirmed:
                        close_failure = "active_inference_cancellation_unconfirmed"
                if (not preempt_active_generation
                        or active_inference_cancellation_confirmed):
                    close_completed = self._serving.release_current_session_after_resource_admission(
                        session, reason=reason_code, admission_decision=decision)
                worker = getattr(model, "_process", None)
                poll = getattr(worker, "poll", None)
                worker_exit_observed = (poll() is not None if callable(poll) else None)
                if close_completed:
                    post_release_observation = self._observe_host_resources(
                        source_correlation + ":resource-release-postflight")
                    before_gpu = resource_observation.get("gpu_utilization_percent")
                    before_vram = resource_observation.get("vram_utilization_percent")
                    before_ram = resource_observation.get("ram_utilization_percent")
                    before_cpu = resource_observation.get("cpu_utilization_percent")
                    after_gpu = post_release_observation.get("gpu_utilization_percent")
                    after_vram = post_release_observation.get("vram_utilization_percent")
                    after_ram = post_release_observation.get("ram_utilization_percent")
                    after_cpu = post_release_observation.get("cpu_utilization_percent")

                    def finite_percent(value: object) -> float | None:
                        if (isinstance(value, (int, float)) and not isinstance(value, bool)
                                and math.isfinite(float(value)) and 0 <= float(value) <= 100):
                            return float(value)
                        return None

                    before_gpu_value = finite_percent(before_gpu)
                    before_vram_value = finite_percent(before_vram)
                    after_gpu_value = finite_percent(after_gpu)
                    after_vram_value = finite_percent(after_vram)
                    before_ram_value = finite_percent(before_ram)
                    after_ram_value = finite_percent(after_ram)
                    before_cpu_value = finite_percent(before_cpu)
                    after_cpu_value = finite_percent(after_cpu)
                    gpu_delta = (after_gpu_value - before_gpu_value
                        if before_gpu_value is not None and after_gpu_value is not None else None)
                    vram_delta = (after_vram_value - before_vram_value
                        if before_vram_value is not None and after_vram_value is not None else None)
                    cpu_delta = (after_cpu_value - before_cpu_value
                        if before_cpu_value is not None and after_cpu_value is not None else None)
                    resource_measurement_comparison = {
                        "schema_version": "sentientos.resource_measurement_comparison:v1",
                        "status": ("comparable" if gpu_delta is not None or vram_delta is not None
                            or (before_ram_value is not None and after_ram_value is not None)
                            or cpu_delta is not None
                            else "insufficient_gpu_measurements"),
                        "before": {
                            "host_report_id": host_release_evidence["host_report_id"],
                            "observed_at": host_release_evidence["observed_at"],
                            "gpu_utilization_percent": before_gpu_value,
                            "vram_utilization_percent": before_vram_value,
                            "ram_utilization_percent": before_ram_value,
                            "cpu_utilization_percent": before_cpu_value,
                            "gpu_telemetry_available": resource_observation.get(
                                "gpu_telemetry_available"),
                            "gpu_telemetry_complete": resource_observation.get(
                                "gpu_telemetry_complete"),
                            "gpu_telemetry_sources": resource_observation.get(
                                "gpu_telemetry_sources", []),
                        },
                        "after": {
                            "host_report_id": post_release_observation.get("report_id"),
                            "observed_at": post_release_observation.get("observed_at"),
                            "gpu_utilization_percent": after_gpu_value,
                            "vram_utilization_percent": after_vram_value,
                            "ram_utilization_percent": after_ram_value,
                            "cpu_utilization_percent": after_cpu_value,
                            "gpu_telemetry_available": post_release_observation.get(
                                "gpu_telemetry_available"),
                            "gpu_telemetry_complete": post_release_observation.get(
                                "gpu_telemetry_complete"),
                            "gpu_telemetry_sources": post_release_observation.get(
                                "gpu_telemetry_sources", []),
                        },
                        "gpu_utilization_delta_percentage_points": gpu_delta,
                        "vram_utilization_delta_percentage_points": vram_delta,
                        "ram_utilization_delta_percentage_points": (
                            after_ram_value - before_ram_value
                            if before_ram_value is not None and after_ram_value is not None
                            else None),
                        "cpu_utilization_delta_percentage_points": cpu_delta,
                        "interpretation": "sample_delta_only; telemetry_does_not_establish_causation",
                    }
            except Exception as exc:
                close_failure = type(exc).__name__
        outcome = {
            "schema_version": ("sentientos.production_chat_resource_release_receipt:v7"
                if preemption_cause is not None else
                "sentientos.production_chat_resource_release_receipt:v6"),
            "status": ("worker_closed" if close_completed else
                "release_effect_unconfirmed" if decision_valid else
                "admission_unrecorded" if decision.allowed
                    and not kernel_recorded_decision else "denied"),
            "trigger_kind": trigger_kind,
            "trigger_correlation_id": source_correlation,
            "source_inference_correlation_id": (source_correlation
                if trigger_kind == "deferred_inference" else None),
            "release_correlation_id": release_correlation,
            "serving_session_id": session.session_id,
            "serving_operation_id": session.binding.get("serving_operation_id"),
            "model_identity_digest": metadata["model_identity_digest"],
            "release_admission_decision_ref": decision.admission_decision_ref,
            "release_admission_outcome": decision.outcome.value,
            "release_admission_witness": _resource_release_admission_witness(decision),
            "release_admission_record": dict(admission_record)
                if admission_record is not None else None,
            "release_reason_codes": list(decision.reason_codes),
            "resource_observation": ({
                "observation_correlation_id": None,
                "host_report_id": None,
                "host_report_digest": None,
                "pressure_labels": [],
                "resource_entitlement_observation": dict(
                    resource_entitlement_observation or {}),
                "serving_entitlement_binding": dict(
                    serving_entitlement_binding or {}),
                "host_telemetry_used_for_admission": False,
            } if entitlement_release else {
                "observation_correlation_id": host_release_evidence[
                    "observation_correlation_id"],
                "host_report_id": host_release_evidence["host_report_id"],
                "host_report_digest": host_release_evidence["host_report_digest"],
                "pressure_labels": list(labels or []),
                "thermal_zone_temperatures_c": _bounded_thermal_zone_temperatures(
                    resource_observation),
                "cpu_utilization_percent": resource_observation.get(
                    "cpu_utilization_percent"),
                **({"host_policy_binding": release_policy_binding}
                    if release_policy_binding is not None else {}),
                **({"workload_mode": "gaming",
                    "workload_mode_source": "operator_selected"}
                    if selected_gaming_profile else
                    {"configured_mode": "automatic",
                     "workload_mode": "gaming",
                     "workload_mode_source": workload_evidence.get("mode_source"),
                     "workload_observation_status": workload_evidence.get(
                         "observation_status")}
                    if conservative_automatic_profile else
                    {"gpu_utilization_percent": host_release_evidence.get(
                        "gpu_utilization_percent"),
                     "vram_utilization_percent": host_release_evidence.get(
                        "vram_utilization_percent"),
                     "model_gpu_layers": host_release_evidence.get(
                        "model_gpu_layers"),
                     "active_inference_preemption_requested": False,
                     "host_telemetry_used_for_admission": True}
                    if general_gpu_pressure else
                    {"ram_utilization_percent": host_release_evidence.get(
                        "ram_utilization_percent"),
                     "model_gpu_layers": host_release_evidence.get(
                        "model_gpu_layers"),
                     "active_inference_preemption_requested": False,
                     "host_telemetry_used_for_admission": True}
                    if general_memory_pressure else
                    {"game_workload_message_id": game_message_id,
                     "gpu_utilization_percent": resource_observation.get(
                         "gpu_utilization_percent"),
                     "vram_utilization_percent": resource_observation.get(
                         "vram_utilization_percent"),
                     "host_telemetry_used_for_admission": True}),
            }),
            "worker_exit_observed": worker_exit_observed,
            "close_failure": close_failure,
            "active_inference_preemption_requested": preempt_active_generation,
            "active_inference_cancellation_confirmed":
                active_inference_cancellation_confirmed,
            "active_inference_request_reference": (
                dict(active_inference_request_reference)
                if active_inference_request_reference is not None else None),
            "post_release_observation": post_release_observation,
            "resource_measurement_comparison": resource_measurement_comparison,
            **({"preemption_cause": dict(preemption_cause)}
                if preemption_cause is not None else {}),
            "inference_performed": False,
            "host_mutation_performed": False,
        }
        encoded_body = json.dumps(outcome, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False).encode("utf-8")
        receipt_id = "serving-resource-release-" + hashlib.sha256(encoded_body).hexdigest()[:24]
        outcome["receipt_id"] = receipt_id
        outcome["receipt_semantic_digest"] = hashlib.sha256(json.dumps(
            outcome, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
            allow_nan=False).encode("utf-8")).hexdigest()
        handle = self._serving._handle
        directory = handle.fixed_object("local-model/serving/resource-release-receipts")
        handle.ensure_directory(directory)
        target = directory.child(receipt_id + ".json")
        encoded = (json.dumps(outcome, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
        try:
            handle.durable_create(target, encoded)
        except InstallationStateError as exc:
            if (exc.args != ("state_object_already_exists",)
                    or handle.read_regular_bounded(target, max_bytes=262_144) != encoded):
                raise ProductionServingInferenceError(
                    "resource_release_receipt_publication_failed") from exc
        return outcome

    def reconcile_idle_game_resource_state(
            self, *, resource_entitlement_owner: object | None = None) -> dict[str, Any]:
        """Release idle optional residency for game priority or host GPU pressure."""
        from .production_chat_resource_context import (
            ProductionChatResourceContextOwner,
        )
        from .governed_local_model_resource_allocation import (
            GovernedLocalModelResourceError,
        )
        # A bounded client timeout can finish while the backend worker ignores
        # cancellation. The request then releases the receipt-capacity lock,
        # but the invocation owner still holds the exact worker handle. Route
        # that case through governed active-inference preemption before taking
        # the ordinary idle-residency path.
        with self._active_invoker_lock:
            active_invoker = self._active_invoker
        pending_backend = (active_invoker is not None
            and active_invoker.backend_work_pending())
        if active_invoker is not None and pending_backend:
            pending_workload = self.current_workload_state()
            provenance = pending_workload.get("transport_provenance")
            verified_active_game = (
                pending_workload.get("configured_mode") == "automatic"
                and pending_workload.get("observation_status") == "available"
                and (pending_workload.get("game_foreground") is True
                    or pending_workload.get("game_process_running") is True)
                and isinstance(provenance, Mapping)
                and isinstance(provenance.get("message_id"), str)
                and bool(provenance.get("message_id")))
            if (pending_workload.get("configured_mode") == "gaming"
                    or verified_active_game):
                return self._preempt_for_verified_game_workload()
            automatic_no_game = (
                pending_workload.get("configured_mode") == "automatic"
                and pending_workload.get("effective_mode") == "normal"
                and pending_workload.get("observation_status") == "available"
                and pending_workload.get("game_foreground") is False
                and pending_workload.get("game_process_running") is False)
            if (pending_workload.get("configured_mode") == "normal"
                    or automatic_no_game):
                if pending_workload.get("configured_mode") == "normal":
                    session = self._serving.current_session()
                    if session is not None:
                        try:
                            model = self._serving._current_inference_model(session)
                        except ProductionServingError:
                            model = None
                        if model is not None:
                            if not self._preemption_lock.acquire(blocking=False):
                                return {"status": "skipped",
                                    "reason": "game_resource_preemption_in_progress"}
                            try:
                                cpu_preemption = self._preempt_for_game_process_cpu_pressure(
                                    session, model, pending_workload, active_invoker)
                                if cpu_preemption is not None:
                                    return cpu_preemption
                                frame_release = self._release_after_game_frame_pressure(
                                    session, model, pending_workload,
                                    preempt_active_generation=True)
                                if frame_release is not None:
                                    return {"status": frame_release["status"],
                                        "release_receipt_id": frame_release["receipt_id"],
                                        "trigger_kind": (
                                            "idle_game_frame_pressure_reconciliation"),
                                        "serving_session_id": session.session_id,
                                        "active_inference_cancellation_confirmed": (
                                            frame_release[
                                                "active_inference_cancellation_confirmed"])}
                                residency_release = self._release_after_gpu_model_residency(
                                    session, model, pending_workload,
                                    preempt_active_generation=True)
                                if residency_release is not None:
                                    return {"status": residency_release["status"],
                                        "release_receipt_id": residency_release["receipt_id"],
                                        "trigger_kind": residency_release["trigger_kind"],
                                        "serving_session_id": session.session_id,
                                        "active_inference_cancellation_confirmed": (
                                            residency_release[
                                                "active_inference_cancellation_confirmed"])}
                            finally:
                                self._preemption_lock.release()
                if resource_entitlement_owner is not None:
                    entitlement_preemption = (
                        self._preempt_active_inference_for_invalidated_entitlement(
                            resource_entitlement_owner, active_invoker))
                    if entitlement_preemption is not None:
                        return entitlement_preemption
                if pending_workload.get("configured_mode") == "normal":
                    return self._preempt_active_inference_for_host_pressure(
                        active_invoker)
        if not self._receipt_capacity_lock.acquire(blocking=False):
            return self._preempt_for_verified_game_workload()
        try:
            workload = self.current_workload_state()
            if resource_entitlement_owner is not None:
                if type(resource_entitlement_owner) is not ProductionChatResourceContextOwner:
                    return {"status": "skipped", "reason": "exact_resource_entitlement_owner_required"}
                session = self._serving.current_session()
                if session is not None:
                    binding = session.binding.get("governed_inference_entitlement_binding")
                    try:
                        entitlement = resource_entitlement_owner.current_entitlement_observation()
                    except (GovernedLocalModelResourceError, TypeError, ValueError):
                        entitlement = None
                    if (entitlement is not None
                            and self._serving._kernel.observe_governed_local_model_resource_entitlement(
                                resource_entitlement_owner, entitlement)
                            and entitlement.entitlement_status in {"exhausted", "invalidated"}):
                        if not isinstance(binding, Mapping):
                            return {"status": "skipped", "reason": "serving_entitlement_binding_required"}
                        try:
                            model = self._serving._current_inference_model(session)
                        except ProductionServingError:
                            return {"status": "skipped", "reason": "current_serving_session_required"}
                        binding_fields = (
                            "allocation_id", "allocation_digest", "allocator_id", "resource_kind",
                            "policy_digest", "policy_epoch", "principal_binding_digest")
                        if (binding.get("binding_scope") != "inference_call_entitlement"
                                or any(binding.get(key) != getattr(entitlement, key)
                                    for key in binding_fields)):
                            return {"status": "skipped", "reason": "serving_entitlement_binding_mismatch"}
                        trigger_kind = ("call_entitlement_exhausted"
                            if entitlement.entitlement_status == "exhausted" else
                            "resource_entitlement_invalidated")
                        correlation_id = trigger_kind + "-" + entitlement.observation_id
                        released = self._release_after_host_pressure(
                            session, model, None, resource_observation={}, workload_evidence={},
                            trigger_correlation_id=correlation_id,
                            trigger_kind=trigger_kind,
                            serving_entitlement_binding=binding,
                            resource_entitlement_observation=entitlement.to_dict())
                        if released is None:
                            return {"status": "skipped", "reason": "release_evidence_invalid"}
                        return {"status": released["status"],
                            "release_receipt_id": released["receipt_id"],
                            "trigger_kind": trigger_kind,
                            "serving_session_id": session.session_id}
            if workload.get("configured_mode") == "normal":
                return self._reconcile_idle_normal_resource_pressure()
            selected_gaming_profile = workload.get("configured_mode") == "gaming"
            conservative_automatic_profile = (
                workload.get("configured_mode") == "automatic"
                and workload.get("mode_source") in {
                    "foreground_observation_unavailable_conservative_gaming",
                    "game_process_observation_unavailable_conservative_gaming"}
                and workload.get("observation_status") in
                    CONSERVATIVE_RESOURCE_GOVERNANCE_FAILURE_STATUSES)
            if workload.get("configured_mode") != "automatic" and not selected_gaming_profile:
                return {"status": "skipped", "reason": "gaming_workload_profile_required"}
            if not selected_gaming_profile and not conservative_automatic_profile:
                provenance = workload.get("transport_provenance")
                if (workload.get("observation_status") != "available"
                        or (workload.get("game_foreground") is not True
                            and workload.get("game_process_running") is not True)
                        or not isinstance(provenance, Mapping)
                        or not isinstance(provenance.get("message_id"), str)):
                    return {"status": "skipped", "reason": "fresh_verified_game_evidence_required"}
            session = self._serving.current_session()
            if session is None:
                return {"status": "skipped", "reason": "no_resident_serving_session"}
            try:
                model = self._serving._current_inference_model(session)
            except ProductionServingError:
                return {"status": "skipped", "reason": "current_serving_session_required"}
            frame_release = self._release_after_game_frame_pressure(
                session, model, workload)
            if frame_release is not None:
                return {"status": frame_release["status"],
                    "release_receipt_id": frame_release["receipt_id"],
                    "trigger_kind": "idle_game_frame_pressure_reconciliation",
                    "serving_session_id": session.session_id}
            load_configuration = session.binding.get("load_configuration")
            gpu_layers = (load_configuration.get("n_gpu_layers")
                if isinstance(load_configuration, Mapping) else None)
            if type(gpu_layers) is int and 1 <= gpu_layers <= 256:
                residency_release = self._release_after_gpu_model_residency(
                    session, model, workload,
                    selected_gaming_profile=selected_gaming_profile)
                if residency_release is not None:
                    return {"status": residency_release["status"],
                        "release_receipt_id": residency_release["receipt_id"],
                        "trigger_kind": residency_release["trigger_kind"],
                        "serving_session_id": session.session_id}
            correlation_prefix = ("automatic-game-resource-reconcile-"
                if conservative_automatic_profile else "idle-game-resource-reconcile-")
            correlation_id = correlation_prefix + str(time.time_ns())
            observation = self._observe_host_resources(
                correlation_id, observation_namespace="local-chat-reconciliation")
            labels = observation.get("pressure_labels")
            if (observation.get("status") != "current"
                    or observation.get("no_effect_authority") is not True
                    or not isinstance(labels, (tuple, list))
                    or not all(isinstance(label, str) for label in labels)
                    or not set(labels).intersection(ACTIONABLE_RESOURCE_PRESSURE_LABELS)):
                return {"status": "skipped", "reason": "current_host_pressure_evidence_required",
                    "observation_correlation_id": observation.get("observation_correlation_id")}
            if not selected_gaming_profile and not conservative_automatic_profile:
                # Collection can outlast the game-presence observation that
                # authorized automatic-mode reconciliation. Revalidate after
                # collection so an ended/unverified game cannot trigger release.
                workload = self.current_workload_state()
                provenance = workload.get("transport_provenance")
                if (workload.get("configured_mode") != "automatic"
                        or workload.get("observation_status") != "available"
                        or (workload.get("game_foreground") is not True
                            and workload.get("game_process_running") is not True)
                        or not isinstance(provenance, Mapping)
                        or not isinstance(provenance.get("message_id"), str)):
                    return {"status": "skipped",
                        "reason": "fresh_verified_game_evidence_required",
                        "observation_correlation_id": observation.get(
                            "observation_correlation_id")}
            elif conservative_automatic_profile:
                workload = self.current_workload_state()
                if (workload.get("configured_mode") != "automatic"
                        or workload.get("observation_status") not in
                            CONSERVATIVE_RESOURCE_GOVERNANCE_FAILURE_STATUSES
                        or workload.get("mode_source") not in {
                            "foreground_observation_unavailable_conservative_gaming",
                            "game_process_observation_unavailable_conservative_gaming"}):
                    return {"status": "skipped",
                        "reason": "conservative_automatic_gaming_profile_not_current",
                        "observation_correlation_id": observation.get(
                            "observation_correlation_id")}
            evidence = {key: workload.get(key) for key in (
                "configured_mode", "mode_source", "observation_status", "game_foreground",
                "process_name_digest", "game_process_running", "running_process_name_digests",
                "observed_at", "transport_provenance")}
            trigger_kind = ("gaming_profile_resource_reconciliation"
                if selected_gaming_profile else
                "conservative_automatic_gaming_resource_reconciliation"
                if conservative_automatic_profile else "idle_game_reconciliation")
            release_outcome = self._release_after_host_pressure(
                session, model, None, resource_observation=observation,
                workload_evidence=evidence, trigger_correlation_id=correlation_id,
                trigger_kind=trigger_kind)
            if release_outcome is None:
                return {"status": "skipped", "reason": "release_evidence_invalid"}
            return {"status": release_outcome["status"],
                "release_receipt_id": release_outcome["receipt_id"],
                "trigger_kind": trigger_kind,
                "observation_correlation_id": observation.get("observation_correlation_id"),
                "serving_session_id": session.session_id}
        finally:
            self._receipt_capacity_lock.release()

    def _reconcile_idle_normal_resource_pressure(
            self, *, preemption_cause: Mapping[str, Any] | None = None
            ) -> dict[str, Any]:
        """Release idle optional residency under fresh host GPU or RAM pressure."""
        with self._active_invoker_lock:
            active_invoker = self._active_invoker
        if active_invoker is not None and active_invoker.backend_work_pending():
            return {"status": "skipped", "reason": "active_inference_requires_quiescence"}
        session = self._serving.current_session()
        if session is None:
            return {"status": "skipped", "reason": "no_resident_serving_session"}
        try:
            model = self._serving._current_inference_model(session)
        except ProductionServingError:
            return {"status": "skipped", "reason": "current_serving_session_required"}
        frame_release = self._release_after_game_frame_pressure(
            session, model, self.current_workload_state())
        if frame_release is not None:
            return {"status": frame_release["status"],
                "release_receipt_id": frame_release["receipt_id"],
                "trigger_kind": "idle_game_frame_pressure_reconciliation",
                "serving_session_id": session.session_id}
        load_configuration = session.binding.get("load_configuration")
        gpu_layers = (load_configuration.get("n_gpu_layers")
            if isinstance(load_configuration, Mapping) else None)
        if type(gpu_layers) is int and 1 <= gpu_layers <= 256:
            residency_release = self._release_after_gpu_model_residency(
                session, model, self.current_workload_state())
            if residency_release is not None:
                return {"status": residency_release["status"],
                    "release_receipt_id": residency_release["receipt_id"],
                    "trigger_kind": residency_release["trigger_kind"],
                    "serving_session_id": session.session_id}
        correlation_prefix = ("idle-host-gpu-resource-reconcile-"
            if type(gpu_layers) is int and 1 <= gpu_layers <= 256
            else "idle-host-memory-resource-reconcile-")
        correlation_id = correlation_prefix + str(time.time_ns())
        observation = self._observe_host_resources(
            correlation_id, observation_namespace="local-chat-reconciliation")
        labels = observation.get("pressure_labels")
        if (observation.get("status") != "current"
                or observation.get("no_effect_authority") is not True
                or not isinstance(labels, (tuple, list))
                or not all(isinstance(label, str) for label in labels)):
            return {"status": "skipped", "reason": "current_host_pressure_required",
                "observation_correlation_id": observation.get(
                    "observation_correlation_id")}
        current_workload = self.current_workload_state()
        if current_workload.get("configured_mode") != "normal":
            return {"status": "skipped", "reason": "normal_workload_mode_not_current",
                "observation_correlation_id": observation.get(
                    "observation_correlation_id")}
        gpu_pressure = ("gpu_pressure" in labels
            and type(gpu_layers) is int and 1 <= gpu_layers <= 256
            and observation.get("gpu_telemetry_available") is True)
        memory_pressure = ("memory_pressure" in labels
            and isinstance(observation.get("ram_utilization_percent"), (int, float))
            and not isinstance(observation.get("ram_utilization_percent"), bool))
        if not gpu_pressure and not memory_pressure:
            return {"status": "skipped",
                "reason": ("current_host_gpu_pressure_required"
                    if type(gpu_layers) is int and 1 <= gpu_layers <= 256
                    else "current_host_memory_pressure_required"),
                "observation_correlation_id": observation.get(
                    "observation_correlation_id")}
        evidence = {"configured_mode": "normal"}
        trigger_kind = ("idle_host_gpu_resource_reconciliation" if gpu_pressure
            else "idle_host_memory_resource_reconciliation")
        release = self._release_after_host_pressure(
            session, model, None, resource_observation=observation,
            workload_evidence=evidence, trigger_correlation_id=correlation_id,
            trigger_kind=trigger_kind,
            preemption_cause=(preemption_cause if gpu_pressure else None))
        if release is None:
            return {"status": "skipped", "reason": "release_evidence_invalid",
                "observation_correlation_id": observation.get(
                    "observation_correlation_id")}
        return {"status": release["status"],
            "release_receipt_id": release["receipt_id"],
            "trigger_kind": trigger_kind,
            "observation_correlation_id": observation.get(
                "observation_correlation_id"),
            "serving_session_id": session.session_id}

    def _preempt_active_inference_for_host_pressure(
            self, active_invoker: GovernedLocalModelInvoker) -> dict[str, Any]:
        """Govern cancellation of an in-flight optional request on fresh host pressure."""
        if not self._preemption_lock.acquire(blocking=False):
            return {"status": "skipped", "reason": "host_pressure_preemption_in_progress"}
        try:
            with self._active_invoker_lock:
                if self._active_invoker is not active_invoker:
                    return {"status": "skipped", "reason": "active_inference_changed"}
            if not active_invoker.backend_work_pending():
                return {"status": "skipped", "reason": "active_backend_work_required"}
            active_request_reference = (
                active_invoker.active_invocation_request_reference())
            if not isinstance(active_request_reference, Mapping):
                return {"status": "skipped",
                    "reason": "active_invocation_identity_required"}
            workload = self.current_workload_state()
            if workload.get("configured_mode") != "normal":
                return {"status": "skipped", "reason": "normal_workload_mode_not_current"}
            sample_started_at = time.monotonic()
            previous_sample_at = self._last_active_host_resource_sample_at
            if (previous_sample_at is not None
                    and sample_started_at - previous_sample_at < 2.0):
                return {"status": "skipped",
                    "reason": "active_host_pressure_observation_throttled"}
            self._last_active_host_resource_sample_at = sample_started_at
            correlation_id = ("active-inference-preemption:"
                + digest_payload(dict(active_request_reference)) + ":"
                + str(time.time_ns()))
            observation = self._observe_host_resources(
                correlation_id, observation_namespace="local-chat-reconciliation")
            labels = observation.get("pressure_labels")
            if (observation.get("status") != "current"
                    or observation.get("no_effect_authority") is not True
                    or not isinstance(labels, (tuple, list))
                    or not all(isinstance(label, str) for label in labels)
                    or not set(labels).intersection(ACTIONABLE_RESOURCE_PRESSURE_LABELS)):
                return {"status": "skipped",
                    "reason": "current_actionable_host_pressure_required",
                    "observation_correlation_id": observation.get(
                        "observation_correlation_id")}
            # A game or profile transition may take ownership while collectors run.
            workload = self.current_workload_state()
            if workload.get("configured_mode") != "normal":
                return {"status": "skipped", "reason": "normal_workload_mode_not_current",
                    "observation_correlation_id": observation.get(
                        "observation_correlation_id")}
            session = self._serving.current_session()
            if session is None:
                return {"status": "skipped", "reason": "no_resident_serving_session"}
            try:
                model = self._serving._current_inference_model(session)
            except ProductionServingError:
                return {"status": "skipped", "reason": "current_serving_session_required"}
            identity = getattr(model, "active_identity", None)
            if identity is None or not callable(getattr(identity, "to_dict", None)):
                return {"status": "skipped", "reason": "exact_loaded_model_identity_required"}
            observation_id = observation.get("observation_correlation_id")
            report_id = observation.get("report_id")
            report_digest = observation.get("report_digest")
            observed_at = observation.get("observed_at")
            if any(not isinstance(value, str) or not value for value in (
                    observation_id, report_id, report_digest, observed_at)):
                return {"status": "skipped", "reason": "host_pressure_binding_incomplete"}
            pressure_labels = sorted(set(labels).intersection(
                ACTIONABLE_RESOURCE_PRESSURE_LABELS))
            admission = self._serving._kernel.admit(ControlActionRequest(
                action_kind="local_model_inference_preemption",
                authority_class=AuthorityClass.LOCAL_MODEL_INFERENCE,
                actor="production_chat_host_resource_governor",
                target_subsystem="governed_local_model_invocation",
                requested_phase=LifecyclePhase.RUNTIME,
                metadata={
                    "correlation_id": correlation_id,
                    "purpose": "local_user_chat",
                    "resource_governance_required": True,
                    "host_resource_observation_namespace": "local-chat-reconciliation",
                    "host_resource_observation_id": observation_id,
                    "active_inference_preemption": {
                        "schema_version": "sentientos.active_inference_preemption:v3",
                        "preemption_kind": "host_resource_pressure",
                        "workload_mode": "normal",
                        "serving_session_id": session.session_id,
                        "model_identity_digest": digest_payload(identity.to_dict()),
                        "observation_correlation_id": observation_id,
                        "host_report_id": report_id,
                        "host_report_digest": report_digest,
                        "pressure_labels": pressure_labels,
                        "observed_at": observed_at,
                        "active_inference_request_reference": dict(
                            active_request_reference),
                    },
                    "active_inference_request_reference": dict(
                        active_request_reference),
                }))
            delegated = admission.delegated_outcomes.get("runtime_governor")
            allowed = (admission.allowed
                and admission.outcome == AdmissionOutcome.ALLOW
                and admission.authority_class == AuthorityClass.LOCAL_MODEL_INFERENCE
                and admission.action_kind == "local_model_inference_preemption"
                and admission.actor == "production_chat_host_resource_governor"
                and admission.target_subsystem == "governed_local_model_invocation"
                and admission.correlation_id == correlation_id
                and isinstance(delegated, Mapping)
                and delegated.get("allowed") is True
                and delegated.get("reason") ==
                    "allowed_host_resource_pressure_inference_preemption")
            if not allowed:
                return {"status": "denied",
                    "reason": "host_pressure_preemption_admission_required",
                    "cancellation_admission_decision_ref": admission.admission_decision_ref,
                    "observation_correlation_id": observation_id}
            cancelled = active_invoker.cancel_pending_generation(
                reason="workload_transition",
                cancellation_admission_decision=admission)
            residency_release = None
            if cancelled and "gpu_pressure" in pressure_labels:
                # Cancellation yields accelerator execution. Then run the
                # ordinary independently admitted idle host pressure release
                # path so persistent GPU residency can yield VRAM as well.
                residency_release = self._reconcile_idle_normal_resource_pressure(
                    preemption_cause={
                        "schema_version": "sentientos.host_resource_preemption_cause:v1",
                        "cancellation_admission_decision_ref": (
                            admission.admission_decision_ref),
                        "active_inference_request_reference": dict(
                            active_request_reference),
                    })
            residency_released = (isinstance(residency_release, Mapping)
                and residency_release.get("status") == "worker_closed")
            return {"status": "preempted" if cancelled else "preemption_unconfirmed",
                "reason": ("host_resource_pressure_optional_inference_priority"
                    if cancelled else "active_inference_cancellation_unconfirmed"),
                "trigger_kind": "host_resource_pressure_active_inference_preemption",
                "serving_session_id": session.session_id,
                "cancellation_admission_decision_ref": admission.admission_decision_ref,
                "observation_correlation_id": observation_id,
                "host_report_id": report_id,
                "pressure_labels": pressure_labels,
                "active_inference_cancellation_confirmed": cancelled,
                "model_residency_released": bool(residency_released),
                "resource_release_receipt_id": (
                    residency_release.get("release_receipt_id")
                    if isinstance(residency_release, Mapping) else None),
                "resource_release_status": (
                    residency_release.get("status")
                    if isinstance(residency_release, Mapping) else None),
            }
        finally:
            self._preemption_lock.release()

    def _preempt_active_inference_for_invalidated_entitlement(
            self, resource_entitlement_owner: object,
            active_invoker: GovernedLocalModelInvoker) -> dict[str, Any] | None:
        """Cancel an in-flight invocation after its exact allocation is invalidated."""
        from .production_chat_resource_context import (
            ProductionChatResourceContextOwner,
        )
        from .governed_local_model_resource_allocation import (
            GovernedLocalModelResourceError,
        )
        if type(resource_entitlement_owner) is not ProductionChatResourceContextOwner:
            return {"status": "skipped", "reason": "exact_resource_entitlement_owner_required"}
        try:
            observation = resource_entitlement_owner.current_entitlement_observation()
        except (GovernedLocalModelResourceError, TypeError, ValueError):
            return None
        if (observation.entitlement_status != "invalidated"
                or not self._serving._kernel.observe_governed_local_model_resource_entitlement(
                    resource_entitlement_owner, observation)):
            return None
        session = self._serving.current_session()
        active_reference = active_invoker.active_invocation_request_reference()
        if session is None or not isinstance(active_reference, Mapping):
            return None
        binding = session.binding.get("governed_inference_entitlement_binding")
        fields = ("allocation_id", "allocation_digest", "allocator_id", "resource_kind",
            "policy_digest", "policy_epoch", "principal_binding_digest")
        if (not isinstance(binding, Mapping)
                or binding.get("binding_scope") != "inference_call_entitlement"
                or any(binding.get(key) != getattr(observation, key) for key in fields)):
            return {"status": "skipped", "reason": "serving_entitlement_binding_mismatch"}
        try:
            model = self._serving._current_inference_model(session)
        except ProductionServingError:
            return {"status": "skipped", "reason": "current_serving_session_required"}
        identity = getattr(model, "active_identity", None)
        if identity is None or not callable(getattr(identity, "to_dict", None)):
            return {"status": "skipped", "reason": "exact_loaded_model_identity_required"}
        correlation = "active-inference-preemption:" + hashlib.sha256(json.dumps(
            dict(active_reference), sort_keys=True, separators=(",", ":"),
            ensure_ascii=False).encode("utf-8")).hexdigest() + ":" + hashlib.sha256(
                (session.session_id + observation.observation_id + str(time.time_ns())
                    ).encode("utf-8")).hexdigest()[:24]
        preemption = {
            "schema_version": "sentientos.active_inference_preemption:v4",
            "preemption_kind": "resource_entitlement_invalidated",
            "serving_session_id": session.session_id,
            "model_identity_digest": digest_payload(identity.to_dict()),
            "resource_entitlement_observation_id": observation.observation_id,
            "resource_entitlement_observation_digest": observation.observation_digest,
            "allocation_digest": observation.allocation_digest,
            "active_inference_request_reference": dict(active_reference),
        }
        admission = self._serving._kernel.admit(ControlActionRequest(
            action_kind="local_model_inference_preemption",
            authority_class=AuthorityClass.LOCAL_MODEL_INFERENCE,
            actor="production_chat_resource_entitlement_governor",
            target_subsystem="governed_local_model_invocation",
            requested_phase=LifecyclePhase.RUNTIME,
            metadata={"correlation_id": correlation,
                "purpose": "local_user_chat",
                "resource_entitlement_observation_id": observation.observation_id,
                "active_inference_preemption": preemption,
                "active_inference_request_reference": dict(active_reference)}))
        delegated = admission.delegated_outcomes.get("runtime_governor")
        allowed = (admission.allowed
            and admission.outcome == AdmissionOutcome.ALLOW
            and admission.authority_class == AuthorityClass.LOCAL_MODEL_INFERENCE
            and admission.action_kind == "local_model_inference_preemption"
            and admission.actor == "production_chat_resource_entitlement_governor"
            and admission.target_subsystem == "governed_local_model_invocation"
            and admission.correlation_id == correlation
            and isinstance(delegated, Mapping)
            and delegated.get("allowed") is True
            and delegated.get("reason") ==
                "allowed_resource_entitlement_invalidation_inference_preemption")
        if not allowed:
            return {"status": "denied",
                "reason": "resource_entitlement_invalidation_preemption_admission_required",
                "cancellation_admission_decision_ref": admission.admission_decision_ref}
        cancelled = active_invoker.cancel_pending_generation(
            reason="workload_transition",
            cancellation_admission_decision=admission)
        return {"status": "preempted" if cancelled else "preemption_unconfirmed",
            "reason": ("resource_entitlement_invalidated"
                if cancelled else "active_inference_cancellation_unconfirmed"),
            "trigger_kind": "resource_entitlement_invalidated_active_inference_preemption",
            "serving_session_id": session.session_id,
            "resource_entitlement_observation_id": observation.observation_id,
            "active_inference_cancellation_confirmed": cancelled,
            "model_residency_released": False}

    def _preempt_for_verified_game_workload(self) -> dict[str, Any]:
        """Admit and cancel optional inference when a game workload takes priority."""
        if not self._preemption_lock.acquire(blocking=False):
            return {"status": "skipped", "reason": "game_priority_release_in_progress"}
        try:
            workload = self.current_workload_state()
            if workload.get("configured_mode") == "gaming":
                with self._active_invoker_lock:
                    active_invoker = self._active_invoker
                if active_invoker is None:
                    return {"status": "skipped", "reason": "active_inference_required"}
                session = self._serving.current_session()
                if session is None:
                    return {"status": "skipped", "reason": "no_resident_serving_session"}
                try:
                    model = self._serving._current_inference_model(session)
                except ProductionServingError:
                    return {"status": "skipped", "reason": "current_serving_session_required"}
                load_configuration = session.binding.get("load_configuration")
                gpu_layers = (load_configuration.get("n_gpu_layers")
                    if isinstance(load_configuration, Mapping) else None)
                attempt_key = self._active_invocation_attempt_key(
                    session.session_id, "gaming-profile", active_invoker)
                if attempt_key is None:
                    return {"status": "skipped",
                        "reason": "active_invocation_identity_required"}
                if attempt_key == self._last_active_game_preemption_attempt:
                    return {"status": "skipped",
                        "reason": "gaming_profile_release_already_attempted_for_invocation"}
                if type(gpu_layers) is int and 1 <= gpu_layers <= 256:
                    release = self._release_after_gpu_model_residency(
                        session, model, workload, selected_gaming_profile=True,
                        preempt_active_generation=True)
                    if release is not None:
                        self._last_active_game_preemption_attempt = attempt_key
                        return {"status": release["status"],
                            "release_receipt_id": release["receipt_id"],
                            "trigger_kind": release["trigger_kind"],
                            "serving_session_id": session.session_id,
                            "active_inference_cancellation_confirmed": release[
                                "active_inference_cancellation_confirmed"]}
                # CPU-backed serving has no GPU residency to release. Collect
                # a fresh, release-correlated host sample at a bounded cadence;
                # a prior cached sample cannot authorize this distinct effect.
                sample_started_at = time.monotonic()
                previous_sample_at = self._last_active_host_resource_sample_at
                if (previous_sample_at is not None
                        and sample_started_at - previous_sample_at < 2.0):
                    return {"status": "skipped",
                        "reason": "active_gaming_profile_host_pressure_observation_throttled"}
                self._last_active_host_resource_sample_at = sample_started_at
                observation_correlation = (
                    "active-gaming-profile-resource-reconcile-" + str(time.time_ns()))
                observation = self._observe_host_resources(
                    observation_correlation,
                    observation_namespace="local-chat-reconciliation")
                labels = observation.get("pressure_labels")
                if (observation.get("status") != "current"
                        or observation.get("no_effect_authority") is not True
                        or not isinstance(labels, (tuple, list))
                        or not all(isinstance(label, str) for label in labels)
                        or not set(labels).intersection(ACTIONABLE_RESOURCE_PRESSURE_LABELS)):
                    return {"status": "skipped",
                        "reason": "current_host_pressure_evidence_required",
                        "observation_correlation_id": observation.get(
                            "observation_correlation_id")}
                workload_evidence = {key: workload.get(key) for key in (
                    "configured_mode", "mode_source", "observation_status",
                    "game_foreground", "process_name_digest", "game_process_running",
                    "running_process_name_digests", "observed_at", "transport_provenance")}
                release = self._release_after_host_pressure(
                    session, model, None, resource_observation=observation,
                    workload_evidence=workload_evidence,
                    trigger_correlation_id=observation_correlation,
                    trigger_kind="active_gaming_profile_resource_reconciliation",
                    preempt_active_generation=True)
                if release is None:
                    return {"status": "skipped", "reason":
                        "gaming_profile_host_pressure_release_unavailable",
                        "observation_correlation_id": observation.get(
                            "observation_correlation_id")}
                self._last_active_game_preemption_attempt = attempt_key
                return {"status": release["status"],
                    "release_receipt_id": release["receipt_id"],
                    "trigger_kind": release["trigger_kind"],
                    "serving_session_id": session.session_id,
                    "active_inference_cancellation_confirmed": release[
                        "active_inference_cancellation_confirmed"]}
            conservative_automatic_profile = (
                workload.get("configured_mode") == "automatic"
                and workload.get("mode_source") in {
                    "foreground_observation_unavailable_conservative_gaming",
                    "game_process_observation_unavailable_conservative_gaming"}
                and workload.get("observation_status") in
                    CONSERVATIVE_RESOURCE_GOVERNANCE_FAILURE_STATUSES)
            if conservative_automatic_profile:
                with self._active_invoker_lock:
                    active_invoker = self._active_invoker
                if active_invoker is None:
                    return {"status": "skipped", "reason": "active_inference_required"}
                session = self._serving.current_session()
                if session is None:
                    return {"status": "skipped", "reason": "no_resident_serving_session"}
                try:
                    model = self._serving._current_inference_model(session)
                except ProductionServingError:
                    return {"status": "skipped", "reason": "current_serving_session_required"}
                attempt_key = self._active_invocation_attempt_key(
                    session.session_id, "conservative-automatic", active_invoker)
                if attempt_key is None:
                    return {"status": "skipped",
                        "reason": "active_invocation_identity_required"}
                if attempt_key == self._last_active_game_preemption_attempt:
                    return {"status": "skipped",
                        "reason": "conservative_automatic_release_already_attempted_for_invocation"}
                sample_started_at = time.monotonic()
                previous_sample_at = self._last_active_host_resource_sample_at
                if (previous_sample_at is not None
                        and sample_started_at - previous_sample_at < 2.0):
                    return {"status": "skipped",
                        "reason": "active_conservative_automatic_host_pressure_observation_throttled"}
                self._last_active_host_resource_sample_at = sample_started_at
                observation_correlation = (
                    "active-automatic-game-resource-reconcile-" + str(time.time_ns()))
                observation = self._observe_host_resources(
                    observation_correlation,
                    observation_namespace="local-chat-reconciliation")
                labels = observation.get("pressure_labels")
                if (observation.get("status") != "current"
                        or observation.get("no_effect_authority") is not True
                        or not isinstance(labels, (tuple, list))
                        or not all(isinstance(label, str) for label in labels)
                        or not set(labels).intersection(ACTIONABLE_RESOURCE_PRESSURE_LABELS)):
                    return {"status": "skipped",
                        "reason": "current_host_pressure_evidence_required",
                        "observation_correlation_id": observation.get(
                            "observation_correlation_id")}
                workload = self.current_workload_state()
                if (workload.get("configured_mode") != "automatic"
                        or workload.get("mode_source") not in {
                            "foreground_observation_unavailable_conservative_gaming",
                            "game_process_observation_unavailable_conservative_gaming"}):
                    return {"status": "skipped",
                        "reason": "conservative_automatic_gaming_profile_not_current",
                        "observation_correlation_id": observation.get(
                            "observation_correlation_id")}
                workload_evidence = {key: workload.get(key) for key in (
                    "configured_mode", "mode_source", "observation_status",
                    "game_foreground", "process_name_digest", "game_process_running",
                    "running_process_name_digests", "observed_at", "transport_provenance")}
                release = self._release_after_host_pressure(
                    session, model, None, resource_observation=observation,
                    workload_evidence=workload_evidence,
                    trigger_correlation_id=observation_correlation,
                    trigger_kind="active_conservative_automatic_gaming_resource_reconciliation",
                    preempt_active_generation=True)
                if release is None:
                    return {"status": "skipped",
                        "reason": "conservative_automatic_host_pressure_release_unavailable",
                        "observation_correlation_id": observation.get(
                            "observation_correlation_id")}
                self._last_active_game_preemption_attempt = attempt_key
                return {"status": release["status"],
                    "release_receipt_id": release["receipt_id"],
                    "trigger_kind": release["trigger_kind"],
                    "serving_session_id": session.session_id,
                    "active_inference_cancellation_confirmed": release[
                        "active_inference_cancellation_confirmed"]}
            provenance = workload.get("transport_provenance")
            workload_message_id = (provenance.get("message_id")
                if isinstance(provenance, Mapping) else None)
            if (workload.get("configured_mode") != "automatic"
                    or workload.get("observation_status") != "available"
                    or (workload.get("game_foreground") is not True
                        and workload.get("game_process_running") is not True)
                    or not isinstance(workload_message_id, str)):
                return {"status": "skipped",
                    "reason": "fresh_verified_game_evidence_required"}
            session = self._serving.current_session()
            if session is None:
                return {"status": "skipped", "reason": "no_resident_serving_session"}
            try:
                model = self._serving._current_inference_model(session)
            except ProductionServingError:
                return {"status": "skipped", "reason": "current_serving_session_required"}
            performance_getter = getattr(self._serving._kernel,
                "current_verified_game_performance_evidence", None)
            try:
                performance = performance_getter() if callable(performance_getter) else None
            except Exception:
                performance = None
            message_id = (performance.get("message_id")
                if isinstance(performance, Mapping) else None)
            release_attempt_key = ((session.session_id, message_id)
                if isinstance(message_id, str) and message_id else None)
            if (release_attempt_key is not None
                    and release_attempt_key == self._last_active_game_preemption_attempt):
                return {"status": "skipped",
                    "reason": "game_pressure_release_already_attempted_for_observation"}
            release = self._release_after_game_frame_pressure(
                session, model, workload, preempt_active_generation=True)
            if release is None:
                with self._active_invoker_lock:
                    active_invoker = self._active_invoker
                if active_invoker is None:
                    return {"status": "skipped",
                        "reason": "current_game_frame_pressure_required"}
                workload_attempt_key = (session.session_id, workload_message_id)
                if workload_attempt_key == self._last_active_game_preemption_attempt:
                    return {"status": "skipped",
                        "reason": "game_residency_release_already_attempted_for_observation"}
                invocation_attempt_key = self._active_invocation_attempt_key(
                    session.session_id, "automatic-game:" + workload_message_id,
                    active_invoker)
                if invocation_attempt_key is None:
                    return {"status": "skipped",
                        "reason": "active_invocation_identity_required"}
                if invocation_attempt_key == self._last_active_game_preemption_attempt:
                    return {"status": "skipped",
                        "reason": "game_preemption_already_attempted_for_invocation"}
                residency_release = self._release_after_gpu_model_residency(
                    session, model, workload, preempt_active_generation=True)
                if residency_release is None:
                    # The busy cadence must not start a host-collector cycle
                    # on every tick. Reuse a very fresh sample when possible;
                    # otherwise refresh at most once per bounded interval.
                    cached_observation = self._latest_cached_host_resources(
                        max_age_seconds=2.0)
                    if cached_observation is None:
                        sample_started_at = time.monotonic()
                        previous_sample_at = self._last_active_host_resource_sample_at
                        if (previous_sample_at is not None
                                and sample_started_at - previous_sample_at < 2.0):
                            return {"status": "skipped",
                                "reason": "active_game_host_pressure_observation_throttled"}
                        self._last_active_host_resource_sample_at = sample_started_at
                        observation_correlation = (
                            "active-game-resource-reconcile-" + str(time.time_ns()))
                        active_observation = self._observe_host_resources(
                            observation_correlation,
                            observation_namespace="local-chat-reconciliation")
                    else:
                        observation_correlation = (
                            "active-game-resource-reconcile-cached-" + str(time.time_ns()))
                        active_observation = cached_observation
                    labels = active_observation.get("pressure_labels")
                    has_host_pressure = False
                    if (active_observation.get("status") == "current"
                            and active_observation.get("no_effect_authority") is True
                            and isinstance(labels, (tuple, list))
                            and all(isinstance(label, str) for label in labels)):
                        has_host_pressure = bool(set(labels).intersection(
                            ACTIONABLE_RESOURCE_PRESSURE_LABELS))
                    # Collection is bounded but can outlast a foreground-game
                    # observation. Re-read the authenticated source before
                    # binding that evidence to the pressure-triggered release.
                    workload = self.current_workload_state()
                    provenance = workload.get("transport_provenance")
                    workload_message_id = (provenance.get("message_id")
                        if isinstance(provenance, Mapping) else None)
                    if (workload.get("configured_mode") != "automatic"
                            or workload.get("observation_status") != "available"
                            or (workload.get("game_foreground") is not True
                                and workload.get("game_process_running") is not True)
                            or not isinstance(workload_message_id, str)):
                        return {"status": "skipped",
                            "reason": "fresh_verified_game_evidence_required",
                            "observation_correlation_id": active_observation.get(
                                "observation_correlation_id")}
                    workload_attempt_key = (session.session_id, workload_message_id)
                    if workload_attempt_key == self._last_active_game_preemption_attempt:
                        return {"status": "skipped",
                            "reason": "game_resource_release_already_attempted_for_observation"}
                    if not has_host_pressure:
                        preemption = self._admit_active_game_inference_preemption(
                            session, model, workload)
                        if preemption is not None:
                            # A transiently unconfirmed cancellation must be
                            # retried on the next reconciliation tick. Keep the
                            # observation dedupe only after the active invocation
                            # has actually confirmed cancellation (or admission
                            # was denied for this exact observation).
                            if (preemption.get("active_inference_cancellation_confirmed")
                                    is True or preemption.get("status") == "denied"):
                                self._last_active_game_preemption_attempt = (
                                    invocation_attempt_key)
                            return preemption
                        return {"status": "skipped",
                            "reason": "current_host_pressure_or_preemption_admission_required",
                            "observation_correlation_id": active_observation.get(
                                "observation_correlation_id")}
                    workload_evidence = {key: workload.get(key) for key in (
                        "configured_mode", "mode_source", "observation_status",
                        "game_foreground", "process_name_digest", "game_process_running",
                        "running_process_name_digests", "observed_at", "transport_provenance")}
                    host_release = self._release_after_host_pressure(
                        session, model, None, resource_observation=active_observation,
                        workload_evidence=workload_evidence,
                        trigger_correlation_id=observation_correlation,
                        trigger_kind="idle_game_reconciliation",
                        preempt_active_generation=True)
                    if host_release is None:
                        return {"status": "skipped",
                            "reason": "verified_game_host_pressure_release_unavailable"}
                    self._last_active_game_preemption_attempt = workload_attempt_key
                    return {"status": host_release["status"],
                        "release_receipt_id": host_release["receipt_id"],
                        "trigger_kind": "idle_game_reconciliation",
                        "observation_correlation_id": active_observation.get(
                            "observation_correlation_id"),
                        "serving_session_id": session.session_id,
                        "active_inference_cancellation_confirmed": host_release[
                            "active_inference_cancellation_confirmed"]}
                self._last_active_game_preemption_attempt = workload_attempt_key
                return {"status": residency_release["status"],
                    "release_receipt_id": residency_release["receipt_id"],
                    "trigger_kind": residency_release["trigger_kind"],
                    "serving_session_id": session.session_id,
                    "active_inference_cancellation_confirmed": residency_release[
                        "active_inference_cancellation_confirmed"]}
            if release_attempt_key is not None:
                self._last_active_game_preemption_attempt = release_attempt_key
            return {"status": release["status"],
                "release_receipt_id": release["receipt_id"],
                "trigger_kind": "idle_game_frame_pressure_reconciliation",
                "serving_session_id": session.session_id,
                "active_inference_cancellation_confirmed": release[
                    "active_inference_cancellation_confirmed"]}
        finally:
            self._preemption_lock.release()

    def _admit_active_game_inference_preemption(
            self, session: ServingSession, model: Any,
            workload: Mapping[str, Any]) -> dict[str, Any] | None:
        """Govern cancellation of CPU-only optional inference on verified game presence."""
        provenance = workload.get("transport_provenance")
        message_id = provenance.get("message_id") if isinstance(provenance, Mapping) else None
        if (workload.get("configured_mode") != "automatic"
                or workload.get("observation_status") != "available"
                or (workload.get("game_foreground") is not True
                    and workload.get("game_process_running") is not True)
                or not isinstance(message_id, str) or not message_id):
            return None
        active_request_reference = self._active_inference_request_reference()
        if (not isinstance(active_request_reference, Mapping)
                or set(active_request_reference) != {
                    "request_id", "request_digest", "correlation_id"}
                or not all(isinstance(active_request_reference.get(key), str)
                    and active_request_reference.get(key)
                    for key in ("request_id", "request_digest", "correlation_id"))):
            return None
        identity = getattr(model, "active_identity", None)
        if identity is None or not callable(getattr(identity, "to_dict", None)):
            return None
        # Each retry needs a new admission context: the kernel deduplicates
        # correlation IDs, while an earlier cancellation attempt may have been
        # admitted but not confirmed by the invocation owner.
        attempt_nonce = str(time.time_ns())
        request_identity_digest = (digest_payload(dict(active_request_reference))
            if isinstance(active_request_reference, Mapping) else
            digest_payload({"active_invocation": "unavailable"}))
        correlation_id = ("active-inference-preemption:"
            + request_identity_digest + ":"
            + hashlib.sha256((session.session_id + ":" + message_id + ":"
                + attempt_nonce).encode("utf-8")).hexdigest()[:24])
        request = ControlActionRequest(
            action_kind="local_model_inference_preemption",
            authority_class=AuthorityClass.LOCAL_MODEL_INFERENCE,
            actor="production_chat_game_workload_governor",
            target_subsystem="governed_local_model_invocation",
            requested_phase=LifecyclePhase.RUNTIME,
            metadata={
                "correlation_id": correlation_id,
                "purpose": "local_user_chat",
                "active_inference_preemption": {
                    "schema_version": "sentientos.active_inference_preemption:v2",
                    "workload_mode": "automatic",
                    "serving_session_id": session.session_id,
                    "model_identity_digest": digest_payload(identity.to_dict()),
                    "game_workload_message_id": message_id,
                    "active_inference_request_reference": dict(
                        active_request_reference),
                },
                "active_inference_request_reference": dict(
                    active_request_reference),
            })
        decision = self._serving._kernel.admit(request)
        governor = decision.delegated_outcomes.get("runtime_governor")
        admitted = (decision.allowed
            and decision.outcome == AdmissionOutcome.ALLOW
            and decision.authority_class == AuthorityClass.LOCAL_MODEL_INFERENCE
            and decision.action_kind == "local_model_inference_preemption"
            and decision.actor == "production_chat_game_workload_governor"
            and decision.target_subsystem == "governed_local_model_invocation"
            and decision.correlation_id == correlation_id
            and isinstance(governor, Mapping)
            and governor.get("reason") ==
                "allowed_verified_game_workload_inference_preemption")
        if not admitted:
            return {"status": "denied", "reason": "verified_game_preemption_admission_required",
                "cancellation_admission_decision_ref": decision.admission_decision_ref,
                "trigger_kind": "verified_game_workload_active_inference_preemption",
                "serving_session_id": session.session_id}
        cancelled = self.cancel_pending_generation(reason="workload_transition",
            cancellation_admission_decision=decision)
        return {"status": "preempted" if cancelled else "preemption_unconfirmed",
            "reason": ("verified_game_workload_priority" if cancelled else
                "active_inference_cancellation_unconfirmed"),
            "cancellation_admission_decision_ref": decision.admission_decision_ref,
            "game_workload_message_id": message_id,
            "trigger_kind": "verified_game_workload_active_inference_preemption",
            "serving_session_id": session.session_id,
            "active_inference_cancellation_confirmed": cancelled}

    def _preempt_for_game_process_cpu_pressure(
            self, session: ServingSession, model: Any,
            workload: Mapping[str, Any],
            active_invoker: GovernedLocalModelInvoker) -> dict[str, Any] | None:
        """Yield the exact active optional call when authenticated game CPU is saturated."""
        if workload.get("configured_mode") != "normal":
            return None
        with self._active_invoker_lock:
            if self._active_invoker is not active_invoker:
                return {"status": "skipped", "reason": "active_inference_changed"}
        if not active_invoker.backend_work_pending():
            return {"status": "skipped", "reason": "active_backend_work_required"}
        if self._serving.current_session() is not session:
            return {"status": "skipped", "reason": "current_serving_session_required"}
        getter = getattr(self._serving._kernel,
            "current_verified_game_performance_evidence", None)
        if not callable(getter):
            return None
        try:
            performance = getter()
        except Exception:
            return None
        if not isinstance(performance, Mapping):
            return None
        process_cpu = performance.get("process_cpu_percent")
        if (isinstance(process_cpu, bool)
                or not isinstance(process_cpu, (int, float))
                or not math.isfinite(float(process_cpu))
                or float(process_cpu) < GAME_PROCESS_CPU_PRESSURE_PERCENT):
            return None
        required = ("message_id", "payload_digest", "process_id_digest",
            "process_name_digest", "source_id", "generation_id", "sequence",
            "observed_at", "source_observed_at")
        if any(not performance.get(key) for key in required):
            return None
        process_name_digest = performance.get("process_name_digest")
        if (not isinstance(process_name_digest, str)
                or re.fullmatch(r"[0-9a-f]{64}", process_name_digest) is None):
            return None
        active_reference = active_invoker.active_invocation_request_reference()
        if (not isinstance(active_reference, Mapping)
                or set(active_reference) != {
                    "request_id", "request_digest", "correlation_id"}
                or not all(isinstance(active_reference.get(key), str)
                    and active_reference.get(key)
                    for key in ("request_id", "request_digest", "correlation_id"))):
            return {"status": "skipped", "reason": "active_invocation_identity_required"}
        attempt_key = self._active_invocation_attempt_key(session.session_id,
            "game-process-cpu-pressure:" + str(performance["message_id"]),
            active_invoker)
        if attempt_key is None:
            return {"status": "skipped", "reason": "active_invocation_identity_required"}
        if attempt_key == self._last_active_game_preemption_attempt:
            return {"status": "skipped",
                "reason": "game_cpu_preemption_already_attempted_for_invocation"}
        identity = getattr(model, "active_identity", None)
        if identity is None or not callable(getattr(identity, "to_dict", None)):
            return {"status": "skipped", "reason": "exact_loaded_model_identity_required"}
        attempt_nonce = str(time.time_ns())
        correlation_id = ("active-inference-preemption:"
            + digest_payload(dict(active_reference)) + ":"
            + hashlib.sha256((session.session_id + ":"
                + str(performance["message_id"]) + ":" + attempt_nonce
                ).encode("utf-8")).hexdigest()[:24])
        preemption = {
            "schema_version": "sentientos.active_inference_preemption:v5",
            "preemption_kind": "game_process_cpu_pressure",
            "workload_mode": "normal",
            "serving_session_id": session.session_id,
            "model_identity_digest": digest_payload(identity.to_dict()),
            "game_performance_message_id": performance["message_id"],
            "game_performance_payload_digest": performance["payload_digest"],
            "game_performance_process_id_digest": performance["process_id_digest"],
            "game_performance_process_name_digest": process_name_digest,
            "game_performance_source_id": performance["source_id"],
            "game_performance_generation_id": performance["generation_id"],
            "game_performance_sequence": performance["sequence"],
            "game_performance_observed_at": performance["source_observed_at"],
            "process_cpu_percent": float(process_cpu),
            "active_inference_request_reference": dict(active_reference),
        }
        decision = self._serving._kernel.admit(ControlActionRequest(
            action_kind="local_model_inference_preemption",
            authority_class=AuthorityClass.LOCAL_MODEL_INFERENCE,
            actor="production_chat_game_performance_governor",
            target_subsystem="governed_local_model_invocation",
            requested_phase=LifecyclePhase.RUNTIME,
            metadata={"correlation_id": correlation_id,
                "purpose": "local_user_chat",
                "active_inference_preemption": preemption,
                "active_inference_request_reference": dict(active_reference)}))
        governor = decision.delegated_outcomes.get("runtime_governor")
        admitted = (decision.allowed
            and decision.outcome == AdmissionOutcome.ALLOW
            and decision.authority_class == AuthorityClass.LOCAL_MODEL_INFERENCE
            and decision.action_kind == "local_model_inference_preemption"
            and decision.actor == "production_chat_game_performance_governor"
            and decision.target_subsystem == "governed_local_model_invocation"
            and decision.correlation_id == correlation_id
            and isinstance(governor, Mapping)
            and governor.get("reason") ==
                "allowed_game_process_cpu_pressure_inference_preemption")
        if not admitted:
            self._last_active_game_preemption_attempt = attempt_key
            return {"status": "denied",
                "reason": "game_process_cpu_pressure_preemption_admission_required",
                "cancellation_admission_decision_ref": decision.admission_decision_ref}
        cancelled = active_invoker.cancel_pending_generation(
            reason="workload_transition", cancellation_admission_decision=decision)
        if cancelled:
            self._last_active_game_preemption_attempt = attempt_key
        residency_release = None
        load_configuration = session.binding.get("load_configuration")
        gpu_layers = (load_configuration.get("n_gpu_layers")
            if isinstance(load_configuration, Mapping) else None)
        if cancelled and type(gpu_layers) is int and 1 <= gpu_layers <= 256:
            # The CPU-pressure admission stops optional inference. Once the
            # exact worker is confirmed quiescent, separately admit release of
            # its GPU-backed model residency so the game can use that headroom.
            residency_release = self._release_after_gpu_model_residency(
                session, model, workload,
                require_verified_game_clearance_for_recovery=True)
        return {"status": "preempted" if cancelled else "preemption_unconfirmed",
            "reason": ("authenticated_game_process_cpu_priority" if cancelled else
                "active_inference_cancellation_unconfirmed"),
            "trigger_kind": "verified_game_process_cpu_pressure_active_inference_preemption",
            "serving_session_id": session.session_id,
            "game_performance_message_id": performance["message_id"],
            "process_cpu_percent": float(process_cpu),
            "cancellation_admission_decision_ref": decision.admission_decision_ref,
            "active_inference_cancellation_confirmed": cancelled,
            "model_residency_released": (isinstance(residency_release, Mapping)
                and residency_release.get("status") == "worker_closed"),
            "resource_release_receipt_id": (residency_release.get("receipt_id")
                if isinstance(residency_release, Mapping) else None),
            "resource_release_status": (residency_release.get("status")
                if isinstance(residency_release, Mapping) else None)}

    def _release_after_game_frame_pressure(
            self, session: ServingSession, model: Any,
            workload: Mapping[str, Any], *,
            preempt_active_generation: bool = False) -> dict[str, Any] | None:
        """Release the exact optional model when a fresh authenticated game sample shows hitches."""
        getter = getattr(self._serving._kernel,
            "current_verified_game_performance_evidence", None)
        if not callable(getter):
            return None
        try:
            performance = getter()
        except Exception:
            return None
        if not isinstance(performance, Mapping):
            return None
        p95 = performance.get("frame_time_p95_ms")
        hitches = performance.get("hitch_count_over_50ms")
        frame_pressure = (
            isinstance(p95, (int, float)) and not isinstance(p95, bool)
            and math.isfinite(float(p95)) and 50.0 <= float(p95) <= 10_000
        ) or (type(hitches) is int and hitches > 0)
        required = (
            "message_id", "payload_digest", "process_id_digest", "source_id",
            "generation_id", "sequence", "observed_at")
        if not frame_pressure or any(not performance.get(key) for key in required):
            return None
        process_name_digest = performance.get("process_name_digest")
        if (not isinstance(process_name_digest, str)
                or re.fullmatch(r"[0-9a-f]{64}", process_name_digest) is None):
            return None
        configured_mode = workload.get("configured_mode")
        workload_message_id = None
        if configured_mode == "automatic":
            provenance = workload.get("transport_provenance")
            workload_message_id = (provenance.get("message_id")
                if isinstance(provenance, Mapping) else None)
            if not isinstance(workload_message_id, str):
                return None
        elif configured_mode not in {"gaming", "normal"}:
            return None
        loaded_identity = getattr(model, "active_identity", None)
        if loaded_identity is None or not callable(getattr(loaded_identity, "to_dict", None)):
            return None
        trigger_correlation = "idle-game-frame-pressure-reconcile-" + str(time.time_ns())
        evidence = {
            "schema_version": "sentientos.production_game_frame_pressure_release_evidence:v3",
            "trigger_kind": "idle_game_frame_pressure_reconciliation",
            "trigger_correlation_id": trigger_correlation,
            "serving_session_id": session.session_id,
            "game_performance_message_id": performance["message_id"],
            "game_performance_payload_digest": performance["payload_digest"],
            "game_performance_process_id_digest": performance["process_id_digest"],
            "game_performance_process_name_digest": process_name_digest,
            "game_performance_source_id": performance["source_id"],
            "game_performance_generation_id": performance["generation_id"],
            "game_performance_sequence": performance["sequence"],
            "workload_mode": configured_mode,
            "game_workload_message_id": workload_message_id,
            "observed_at": performance["observed_at"],
            "frame_time_p95_ms": p95,
            "hitch_count_over_50ms": hitches,
        }
        if not self._release_workload_evidence_is_current(
                "idle_game_frame_pressure_reconciliation", str(configured_mode)):
            return None
        active_inference_request_reference = (
            self._active_inference_request_reference()
            if preempt_active_generation else None)
        release_correlation = _resource_release_correlation(
            "idle_game_frame_pressure_reconciliation", trigger_correlation,
            bind_active_invocation=preempt_active_generation,
            active_invocation_reference=active_inference_request_reference)
        decision = self._serving._kernel.admit(ControlActionRequest(
            action_kind="local_model_resource_release",
            authority_class=AuthorityClass.LOCAL_MODEL_RESOURCE_RELEASE,
            actor="production_chat_game_resource_governor",
            target_subsystem="production_chat", requested_phase=LifecyclePhase.RUNTIME,
            metadata={"correlation_id": release_correlation,
                "purpose": "local_model_resource_release",
                "reason_code": "verified_game_frame_pressure",
                "target_subsystem": "production_chat",
                "serving_session_id": session.session_id,
                "model_identity_digest": digest_payload(loaded_identity.to_dict()),
                **({"active_inference_preemption_requested": True,
                    "active_inference_request_reference": (
                        dict(active_inference_request_reference)
                        if isinstance(active_inference_request_reference, Mapping) else None)}
                    if preempt_active_generation else {}),
                "resource_observation": evidence},
        ))
        admission_record = self._serving._kernel.recorded_decision_payload(
            decision)
        kernel_recorded_decision = admission_record is not None
        decision_valid = (decision.allowed
            and decision.outcome == AdmissionOutcome.ALLOW
            and decision.authority_class == AuthorityClass.LOCAL_MODEL_RESOURCE_RELEASE
            and decision.action_kind == "local_model_resource_release"
            and decision.actor == "production_chat_game_resource_governor"
            and decision.target_subsystem == "production_chat"
            and decision.correlation_id == release_correlation
            and kernel_recorded_decision)
        closed = False
        close_failure: str | None = None
        active_inference_cancellation_confirmed: bool | None = None
        worker_exit_observed: bool | None = None
        before_release_observation: dict[str, Any] | None = None
        post_release_observation: dict[str, Any] | None = None
        resource_measurement_comparison: dict[str, Any] | None = None
        if decision_valid:
            try:
                # Use only an already completed, fresh cache entry. This lookup
                # never waits for a collector and never affects release admission.
                before_release_observation = self._latest_cached_host_resources()
                if preempt_active_generation:
                    active_inference_cancellation_confirmed = (
                        self.cancel_pending_generation(reason="workload_transition",
                            cancellation_admission_decision=decision))
                    if not active_inference_cancellation_confirmed:
                        close_failure = "active_inference_cancellation_unconfirmed"
                if not preempt_active_generation or active_inference_cancellation_confirmed:
                    closed = self._serving.release_current_session_after_resource_admission(
                        session, reason="verified_game_frame_pressure",
                        admission_decision=decision)
                worker = getattr(model, "_process", None)
                poll = getattr(worker, "poll", None)
                worker_exit_observed = poll() is not None if callable(poll) else None
                if closed:
                    # Frame pressure is the fast path: collect telemetry only after
                    # the release so a bounded host observation cannot delay relief.
                    post_release_observation = self._observe_host_resources(
                        trigger_correlation + ":resource-release-postflight",
                        observation_namespace="local-chat-reconciliation")
                    def sample_fields(sample: Mapping[str, Any] | None) -> dict[str, Any] | None:
                        if sample is None:
                            return None
                        return {
                            "status": sample.get("status"),
                            "host_report_id": sample.get("report_id"),
                            "host_report_digest": sample.get("report_digest"),
                            **{key: sample.get(key) for key in (
                                "observed_at", "cpu_utilization_percent",
                                "gpu_utilization_percent", "ram_utilization_percent",
                                "vram_utilization_percent", "gpu_telemetry_available",
                                "gpu_telemetry_complete", "gpu_telemetry_sources")},
                        }

                    def finite_percent(value: object) -> float | None:
                        if (isinstance(value, (int, float)) and not isinstance(value, bool)
                                and math.isfinite(float(value)) and 0 <= float(value) <= 100):
                            return float(value)
                        return None

                    before_sample = sample_fields(before_release_observation)
                    after_sample = sample_fields(post_release_observation)
                    before_gpu = finite_percent(before_sample.get(
                        "gpu_utilization_percent") if before_sample else None)
                    after_gpu = finite_percent(after_sample.get(
                        "gpu_utilization_percent") if after_sample else None)
                    before_vram = finite_percent(before_sample.get(
                        "vram_utilization_percent") if before_sample else None)
                    after_vram = finite_percent(after_sample.get(
                        "vram_utilization_percent") if after_sample else None)
                    before_cpu = finite_percent(before_sample.get(
                        "cpu_utilization_percent") if before_sample else None)
                    after_cpu = finite_percent(after_sample.get(
                        "cpu_utilization_percent") if after_sample else None)
                    before_ram = finite_percent(before_sample.get(
                        "ram_utilization_percent") if before_sample else None)
                    after_ram = finite_percent(after_sample.get(
                        "ram_utilization_percent") if after_sample else None)
                    gpu_delta = (after_gpu - before_gpu
                        if before_gpu is not None and after_gpu is not None else None)
                    vram_delta = (after_vram - before_vram
                        if before_vram is not None and after_vram is not None else None)
                    cpu_delta = (after_cpu - before_cpu
                        if before_cpu is not None and after_cpu is not None else None)
                    ram_delta = (after_ram - before_ram
                        if before_ram is not None and after_ram is not None else None)
                    resource_measurement_comparison = {
                        "schema_version": "sentientos.resource_measurement_comparison:v1",
                        "status": ("comparable" if gpu_delta is not None or vram_delta is not None
                            or cpu_delta is not None or ram_delta is not None
                            else "insufficient_gpu_measurements"),
                        "before": before_sample,
                        "before_sample_kind": ("recent_cached_observation"
                            if before_sample is not None else "unavailable"),
                        "after": after_sample,
                        "gpu_utilization_delta_percentage_points": gpu_delta,
                        "vram_utilization_delta_percentage_points": vram_delta,
                        "ram_utilization_delta_percentage_points": ram_delta,
                        "cpu_utilization_delta_percentage_points": cpu_delta,
                        "interpretation": (
                            "sample_delta_only; telemetry_does_not_establish_causation"),
                    }
            except Exception as exc:
                close_failure = type(exc).__name__
        outcome = {
            "schema_version": "sentientos.production_chat_resource_release_receipt:v6",
            "status": "worker_closed" if closed else
                "release_effect_unconfirmed" if decision_valid else
                "admission_unrecorded" if decision.allowed
                    and not kernel_recorded_decision else "denied",
            "trigger_kind": "idle_game_frame_pressure_reconciliation",
            "trigger_correlation_id": trigger_correlation,
            "release_correlation_id": release_correlation,
            "serving_session_id": session.session_id,
            "serving_operation_id": session.binding.get("serving_operation_id"),
            "model_identity_digest": digest_payload(loaded_identity.to_dict()),
            "release_admission_decision_ref": decision.admission_decision_ref,
            "release_admission_outcome": decision.outcome.value,
            "release_admission_witness": _resource_release_admission_witness(decision),
            "release_admission_record": dict(admission_record)
                if admission_record is not None else None,
            "release_reason_codes": list(decision.reason_codes),
            "resource_observation": evidence,
            "before_release_observation": before_release_observation,
            "post_release_observation": post_release_observation,
            "resource_measurement_comparison": resource_measurement_comparison,
            "post_release_measurement_interpretation": (
                "read_only_sample_after_worker_close; pre-release sample is a "
                "recent cache entry when available; "
                "telemetry_does_not_establish_causation"
                if post_release_observation is not None else None),
            "worker_exit_observed": worker_exit_observed,
            "active_inference_preemption_requested": preempt_active_generation,
            "active_inference_cancellation_confirmed": active_inference_cancellation_confirmed,
            "active_inference_request_reference": (
                dict(active_inference_request_reference)
                if active_inference_request_reference is not None else None),
            "close_failure": close_failure,
            "inference_performed": False,
            "host_mutation_performed": False,
        }
        encoded_body = json.dumps(outcome, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False).encode("utf-8")
        receipt_id = "serving-resource-release-" + hashlib.sha256(encoded_body).hexdigest()[:24]
        outcome["receipt_id"] = receipt_id
        outcome["receipt_semantic_digest"] = hashlib.sha256(json.dumps(
            outcome, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
            allow_nan=False).encode("utf-8")).hexdigest()
        handle = self._serving._handle
        directory = handle.fixed_object("local-model/serving/resource-release-receipts")
        handle.ensure_directory(directory)
        target = directory.child(receipt_id + ".json")
        encoded = (json.dumps(outcome, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
        try:
            handle.durable_create(target, encoded)
        except InstallationStateError as exc:
            if (exc.args != ("state_object_already_exists",)
                    or handle.read_regular_bounded(target, max_bytes=262_144) != encoded):
                raise ProductionServingInferenceError(
                    "resource_release_receipt_publication_failed") from exc
        return outcome

    def _release_after_gpu_model_residency(
            self, session: ServingSession, model: Any,
            workload: Mapping[str, Any], *,
            selected_gaming_profile: bool = False,
            preempt_active_generation: bool = False,
            require_verified_game_clearance_for_recovery: bool = False
            ) -> dict[str, Any] | None:
        """Release GPU-backed optional chat residency for a game or explicit profile."""
        provenance = workload.get("transport_provenance")
        message_id = provenance.get("message_id") if isinstance(provenance, Mapping) else None
        observed_at = workload.get("observed_at")
        performance_getter = getattr(self._serving._kernel,
            "current_verified_game_performance_evidence", None)
        try:
            performance = (performance_getter()
                if workload.get("configured_mode") == "normal"
                and callable(performance_getter) else None)
        except Exception:
            performance = None
        load_configuration = session.binding.get("load_configuration")
        gpu_layers = (load_configuration.get("n_gpu_layers")
            if isinstance(load_configuration, Mapping) else None)
        profile_evidence = (
            workload.get("configured_mode") == "gaming"
            and workload.get("mode_source") == "operator_selected"
            and workload.get("observation_status") == "not_requested")
        game_evidence = (
            workload.get("configured_mode") == "automatic"
            and workload.get("observation_status") == "available"
            and (workload.get("game_foreground") is True
                 or workload.get("game_process_running") is True)
            and isinstance(message_id, str) and isinstance(observed_at, str))
        performance_game_evidence = (
            workload.get("configured_mode") == "normal"
            and isinstance(performance, Mapping)
            and all(isinstance(performance.get(key), str) and performance.get(key)
                for key in ("message_id", "payload_digest", "process_id_digest",
                    "process_name_digest", "source_id", "generation_id", "observed_at"))
            and type(performance.get("sequence")) is int)
        if ((selected_gaming_profile and not profile_evidence)
                or (not selected_gaming_profile and not game_evidence
                    and not performance_game_evidence)
                or type(gpu_layers) is not int or not 1 <= gpu_layers <= 256):
            return None
        trigger_kind = ("idle_gaming_profile_gpu_residency" if selected_gaming_profile
            else "idle_game_performance_gpu_residency" if performance_game_evidence
            else "idle_game_gpu_residency")
        if not self._release_workload_evidence_is_current(
                trigger_kind,
                "gaming" if selected_gaming_profile else
                "normal" if performance_game_evidence else "automatic"):
            return None
        loaded_identity = getattr(model, "active_identity", None)
        if loaded_identity is None or not callable(getattr(loaded_identity, "to_dict", None)):
            return None
        trigger_prefix = ("idle-gaming-profile-gpu-residency-"
            if selected_gaming_profile else
            "idle-game-performance-gpu-residency-" if performance_game_evidence else
            "idle-game-gpu-residency-")
        trigger_correlation = trigger_prefix + str(time.time_ns())
        evidence_time = (datetime.now(timezone.utc).isoformat()
            if selected_gaming_profile else performance.get("observed_at")
            if performance_game_evidence and isinstance(performance, Mapping)
            else observed_at)
        # Host telemetry is measurement-only for this release trigger. Never
        # wait for a fresh collector cycle before freeing GPU-backed model
        # residency for a verified game workload or explicitly selected profile.
        before_sample = self._latest_cached_host_resources()
        active_inference_request_reference = (
            self._active_inference_request_reference()
            if preempt_active_generation else None)
        release_correlation = _resource_release_correlation(trigger_kind,
            trigger_correlation, bind_active_invocation=preempt_active_generation,
            active_invocation_reference=active_inference_request_reference)
        if selected_gaming_profile:
            evidence = {
                "schema_version": "sentientos.production_gaming_profile_gpu_residency_release_evidence:v1",
                "trigger_kind": trigger_kind,
                "trigger_correlation_id": trigger_correlation,
                "model_gpu_layers": gpu_layers,
                "serving_session_id": session.session_id,
                "workload_mode": "gaming",
                "workload_mode_source": "operator_selected",
                "workload_observation_status": "not_requested",
                "active_inference_preemption_requested": preempt_active_generation,
                "observed_at": evidence_time,
            }
            actor = "production_chat_workload_resource_governor"
            reason_code = "selected_gaming_profile_gpu_model_residency"
        else:
            evidence = {
                "schema_version": "sentientos.production_game_gpu_residency_release_evidence:v1",
                "trigger_kind": trigger_kind,
                "trigger_correlation_id": trigger_correlation,
                "game_workload_message_id": message_id,
                "model_gpu_layers": gpu_layers,
                "serving_session_id": session.session_id,
                "active_inference_preemption_requested": preempt_active_generation,
                "observed_at": evidence_time,
            }
            actor = "production_chat_game_resource_governor"
            reason_code = "verified_game_gpu_model_residency"
        if performance_game_evidence and isinstance(performance, Mapping):
            evidence = {
                "schema_version": (
                    "sentientos.production_game_performance_gpu_residency_release_evidence:v1"),
                "trigger_kind": trigger_kind,
                "trigger_correlation_id": trigger_correlation,
                "workload_mode": "normal",
                "game_performance_message_id": performance["message_id"],
                "game_performance_payload_digest": performance["payload_digest"],
                "game_performance_process_id_digest": performance["process_id_digest"],
                "game_performance_process_name_digest": performance["process_name_digest"],
                "game_performance_source_id": performance["source_id"],
                "game_performance_generation_id": performance["generation_id"],
                "game_performance_sequence": performance["sequence"],
                "frame_time_p95_ms": performance.get("frame_time_p95_ms"),
                "hitch_count_over_50ms": performance.get("hitch_count_over_50ms"),
                "process_cpu_percent": performance.get("process_cpu_percent"),
                "process_rss_bytes": performance.get("process_rss_bytes"),
                "model_gpu_layers": gpu_layers,
                "serving_session_id": session.session_id,
                "active_inference_preemption_requested": preempt_active_generation,
                "observed_at": evidence_time,
            }
            reason_code = "verified_game_performance_gpu_model_residency"
        decision = self._serving._kernel.admit(ControlActionRequest(
            action_kind="local_model_resource_release",
            authority_class=AuthorityClass.LOCAL_MODEL_RESOURCE_RELEASE,
            actor=actor,
            target_subsystem="production_chat", requested_phase=LifecyclePhase.RUNTIME,
            metadata={"correlation_id": release_correlation,
                "purpose": "local_model_resource_release",
                "reason_code": reason_code,
                "target_subsystem": "production_chat",
                "serving_session_id": session.session_id,
                "model_identity_digest": digest_payload(loaded_identity.to_dict()),
                **({"active_inference_preemption_requested": True,
                    "active_inference_request_reference": (
                        dict(active_inference_request_reference)
                        if isinstance(active_inference_request_reference, Mapping) else None)}
                    if preempt_active_generation else {}),
                "resource_observation": evidence},
        ))
        admission_record = self._serving._kernel.recorded_decision_payload(
            decision)
        kernel_recorded_decision = admission_record is not None
        decision_valid = (decision.allowed and decision.outcome == AdmissionOutcome.ALLOW
            and decision.authority_class == AuthorityClass.LOCAL_MODEL_RESOURCE_RELEASE
            and decision.action_kind == "local_model_resource_release"
            and decision.actor == actor
            and decision.target_subsystem == "production_chat"
            and decision.correlation_id == release_correlation
            and kernel_recorded_decision)
        closed = False
        close_failure: str | None = None
        worker_exit_observed: bool | None = None
        active_inference_cancellation_confirmed: bool | None = None
        if decision_valid:
            try:
                if preempt_active_generation:
                    active_inference_cancellation_confirmed = (
                        self.cancel_pending_generation(reason="workload_transition",
                            cancellation_admission_decision=decision))
                    if not active_inference_cancellation_confirmed:
                        close_failure = "active_inference_cancellation_unconfirmed"
                if (not preempt_active_generation
                        or active_inference_cancellation_confirmed):
                    closed = self._serving.release_current_session_after_resource_admission(
                        session, reason=reason_code, admission_decision=decision,
                        require_verified_game_clearance_for_recovery=(
                            require_verified_game_clearance_for_recovery),
                        game_clearance_evidence=(
                            {key: performance.get(key) for key in (
                                "source_id", "generation_id", "observed_at")}
                            if require_verified_game_clearance_for_recovery
                                and isinstance(performance, Mapping) else None))
                worker = getattr(model, "_process", None)
                poll = getattr(worker, "poll", None)
                worker_exit_observed = poll() is not None if callable(poll) else None
            except Exception as exc:
                close_failure = type(exc).__name__
        after_sample = (self._observe_host_resources(trigger_correlation + ":post-release",
            observation_namespace="local-chat-reconciliation") if closed else None)

        def sample_fields(value: Mapping[str, Any] | None) -> dict[str, Any] | None:
            if value is None:
                return None
            return {key: value.get(key) for key in (
                "status", "report_id", "report_digest", "observed_at",
                "pressure_labels",
                "cpu_utilization_percent", "gpu_utilization_percent",
                "ram_utilization_percent", "vram_utilization_percent",
                "gpu_telemetry_available",
                "gpu_telemetry_complete", "gpu_telemetry_sources")}

        def release_sample(value: Mapping[str, Any] | None
                ) -> dict[str, Any] | None:
            if value is None:
                return None
            sample = dict(value)
            sample["host_report_id"] = sample.pop("report_id")
            sample["host_report_digest"] = sample.pop("report_digest")
            return sample

        before_values = release_sample(sample_fields(before_sample))
        after_values = release_sample(sample_fields(after_sample))
        gpu_delta = (after_values["gpu_utilization_percent"]
            - before_values["gpu_utilization_percent"]
            if before_values is not None and after_values is not None
            and isinstance(before_values["gpu_utilization_percent"], (int, float))
            and isinstance(after_values["gpu_utilization_percent"], (int, float)) else None)
        vram_delta = (after_values["vram_utilization_percent"]
            - before_values["vram_utilization_percent"]
            if before_values is not None and after_values is not None
            and isinstance(before_values["vram_utilization_percent"], (int, float))
            and isinstance(after_values["vram_utilization_percent"], (int, float)) else None)
        cpu_delta = (after_values["cpu_utilization_percent"]
            - before_values["cpu_utilization_percent"]
            if before_values is not None and after_values is not None
            and isinstance(before_values["cpu_utilization_percent"], (int, float))
            and isinstance(after_values["cpu_utilization_percent"], (int, float)) else None)
        ram_delta = (after_values["ram_utilization_percent"]
            - before_values["ram_utilization_percent"]
            if before_values is not None and after_values is not None
            and isinstance(before_values["ram_utilization_percent"], (int, float))
            and not isinstance(before_values["ram_utilization_percent"], bool)
            and isinstance(after_values["ram_utilization_percent"], (int, float))
            and not isinstance(after_values["ram_utilization_percent"], bool)
            and math.isfinite(float(before_values["ram_utilization_percent"]))
            and math.isfinite(float(after_values["ram_utilization_percent"]))
            and 0 <= float(before_values["ram_utilization_percent"]) <= 100
            and 0 <= float(after_values["ram_utilization_percent"]) <= 100
            else None)
        outcome = {"schema_version": "sentientos.production_chat_resource_release_receipt:v6",
            "status": "worker_closed" if closed else
                "release_effect_unconfirmed" if decision_valid else
                "admission_unrecorded" if decision.allowed
                    and not kernel_recorded_decision else "denied",
            "trigger_kind": trigger_kind,
            "trigger_correlation_id": trigger_correlation,
            "release_correlation_id": release_correlation,
            "serving_session_id": session.session_id,
            "serving_operation_id": session.binding.get("serving_operation_id"),
            "model_identity_digest": digest_payload(loaded_identity.to_dict()),
            "release_admission_decision_ref": decision.admission_decision_ref,
            "release_admission_outcome": decision.outcome.value,
            "release_admission_witness": _resource_release_admission_witness(decision),
            "release_admission_record": dict(admission_record)
                if admission_record is not None else None,
            "release_reason_codes": list(decision.reason_codes),
            "worker_exit_observed": worker_exit_observed,
            "close_failure": close_failure,
            "resource_observation": ({"workload_mode": "gaming",
                "workload_mode_source": "operator_selected",
                "workload_observation_status": "not_requested",
                "active_inference_preemption_requested": preempt_active_generation,
                "model_gpu_layers": gpu_layers, "host_telemetry_used_for_admission": False}
                if selected_gaming_profile else {
                    "workload_mode": "normal",
                    "game_performance_message_id": performance["message_id"],
                    "game_performance_payload_digest": performance["payload_digest"],
                    "game_performance_process_id_digest": performance[
                        "process_id_digest"],
                    "game_performance_process_name_digest": performance[
                        "process_name_digest"],
                    "game_performance_source_id": performance["source_id"],
                    "game_performance_generation_id": performance["generation_id"],
                    "game_performance_sequence": performance["sequence"],
                    "game_performance_observed_at": performance["observed_at"],
                    "active_inference_preemption_requested": preempt_active_generation,
                    "model_gpu_layers": gpu_layers,
                    "host_telemetry_used_for_admission": False}
                if performance_game_evidence and isinstance(performance, Mapping)
                else {"game_workload_message_id": message_id,
                    "model_gpu_layers": gpu_layers, "host_telemetry_used_for_admission": False}),
            "resource_measurement_comparison": {
                "status": ("comparable" if gpu_delta is not None or vram_delta is not None
                    or cpu_delta is not None or ram_delta is not None
                    else "insufficient_gpu_measurements"),
                "before": before_values, "after": after_values,
                "before_sample_kind": ("recent_cached_observation"
                    if before_values is not None else "unavailable"),
                "gpu_utilization_delta_percentage_points": gpu_delta,
                "vram_utilization_delta_percentage_points": vram_delta,
                "cpu_utilization_delta_percentage_points": cpu_delta,
                "ram_utilization_delta_percentage_points": ram_delta,
                "interpretation": "sample_delta_only; telemetry_does_not_establish_causation"},
            "active_inference_preemption_requested": preempt_active_generation,
            "active_inference_cancellation_confirmed":
                active_inference_cancellation_confirmed,
            "active_inference_request_reference": (
                dict(active_inference_request_reference)
                if active_inference_request_reference is not None else None),
            "inference_performed": False, "host_mutation_performed": False}
        if selected_gaming_profile:
            outcome.update({
                "active_inference_preemption_requested": preempt_active_generation,
                "active_inference_cancellation_confirmed":
                    active_inference_cancellation_confirmed,
            })
        body = json.dumps(outcome, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False).encode("utf-8")
        receipt_id = "serving-resource-release-" + hashlib.sha256(body).hexdigest()[:24]
        outcome["receipt_id"] = receipt_id
        outcome["receipt_semantic_digest"] = hashlib.sha256(json.dumps(
            outcome, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
            allow_nan=False).encode("utf-8")).hexdigest()
        handle = self._serving._handle
        directory = handle.fixed_object("local-model/serving/resource-release-receipts")
        handle.ensure_directory(directory)
        target = directory.child(receipt_id + ".json")
        encoded = (json.dumps(outcome, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
        try:
            handle.durable_create(target, encoded)
        except InstallationStateError as exc:
            if (exc.args != ("state_object_already_exists",)
                    or handle.read_regular_bounded(target, max_bytes=262_144) != encoded):
                raise ProductionServingInferenceError(
                    "resource_release_receipt_publication_failed") from exc
        return outcome

    def reconcile_workload_state(self) -> dict[str, Any]:
        return self.reconcile_idle_game_resource_state()

    def generate(self, *, prompt: str, caller: str, correlation_id: str,
                 budget: LocalModelInvocationBudget | None = None,
                 caller_linkage: Mapping[str, Any] | None = None,
                 resource_context: GovernedLocalModelResourceInvocationContext | None = None,
                 pre_effect_guard: Callable[[], Mapping[str, Any] | None] | None = None,
                 ) -> LocalModelInvocationReceipt:
        session = self._serving.current_session()
        if session is None:
            raise ProductionServingInferenceError("current_serving_session_required")
        try:
            model = self._serving._current_inference_model(session)
        except ProductionServingError as exc:
            raise ProductionServingInferenceError(exc.code) from exc
        authority = self._authority(session)
        binding = session.binding
        identity = dict(binding["observed_loaded_model_identity"])
        record = authority.record_for_active_identity(model.active_identity, "local_user_chat")
        if record is None or model.active_identity.to_dict() != identity:
            raise ProductionServingInferenceError("exact_loaded_model_authority_record_required")
        software_generation_attribution = self._software_generation_attribution()
        configured_operation = software_generation_attribution.get("configured_serving_operation_id")
        if (configured_operation is not None
                and configured_operation != binding.get("serving_operation_id")):
            raise ProductionServingInferenceError("serving_operation_chat_handoff_mismatch")
        host_resource_observation = self._observe_host_resources(correlation_id)
        workload_state = self.current_workload_state()
        workload_mode = workload_state["effective_mode"]
        try:
            response_style = (caller_linkage.get("chat_response_style")
                if isinstance(caller_linkage, Mapping) else None)
            effective_prompt = GamingWorkloadPolicy.apply_chat_response_style(
                prompt, workload_mode,
                social_checkin=response_style == "social_checkin",
                screen_observation=response_style == "screen_observation")
        except ValueError as exc:
            raise ProductionServingInferenceError(str(exc)) from exc
        effective_budget, linkage = GamingWorkloadPolicy.apply_to_chat_invocation(
            workload_mode, budget or LocalModelInvocationBudget(), {
            "serving_session_id": session.session_id,
            "serving_receipt_id": binding.get("serving_receipt_id"),
            "serving_receipt_semantic_digest": binding.get("serving_receipt_semantic_digest"),
            "serving_operation_attempt_id": binding.get("serving_operation_attempt_id"),
            "serving_operation_attempt_semantic_digest": binding.get(
                "serving_operation_attempt_semantic_digest"),
            "serving_operation_id": binding["serving_operation_id"],
            "installation_identity": binding["installation_identity"],
            "activation_state_semantic_digest": binding["activation_state_semantic_digest"],
            "activation_generation": binding["activation_generation"],
            "activation_predecessor_state_digest": binding["activation_predecessor_state_digest"],
            "activation_receipt_id": binding["activation_receipt_id"],
            "activation_receipt_semantic_digest": binding["activation_receipt_semantic_digest"],
            "model_serving_admission_ref": binding["model_serving_admission_ref"],
            "authority_map_digest": binding["authority_map_digest"],
            "model_id": binding["model_id"],
            "observed_loaded_model_identity": identity,
            "host_resource_observation": host_resource_observation,
            "artifact_id": binding["artifact_id"],
            "artifact_sha256": binding["artifact_sha256"],
            "runtime_id": binding["runtime_id"],
            "caller_context": dict(caller_linkage or {}),
            "software_generation_attribution": software_generation_attribution,
        }, workload_evidence={key: workload_state.get(key) for key in (
            "configured_mode", "mode_source", "observation_status", "game_foreground",
            "process_name_digest", "game_process_running", "running_process_name_digests",
            "observed_at", "transport_provenance")})
        if pre_effect_guard is not None:
            if not callable(pre_effect_guard):
                raise ProductionServingInferenceError(
                    "pre_effect_guard_callback_invalid")
            gate_id = (caller_linkage.get("durable_learning_probe_gate_id")
                if isinstance(caller_linkage, Mapping) else None)
            guard_gate_id = getattr(pre_effect_guard, "gate_id", None)
            if guard_gate_id is not None:
                if (not isinstance(gate_id, str)
                        or re.fullmatch(
                            r"devexp-durable-learning-probe-gate-[0-9a-f]{24}",
                            gate_id) is None):
                    raise ProductionServingInferenceError(
                        "durable_learning_probe_gate_linkage_required")
                if guard_gate_id != gate_id:
                    raise ProductionServingInferenceError(
                        "durable_learning_probe_guard_linkage_mismatch")
                linkage["durable_learning_probe_gate_id"] = gate_id
            elif gate_id is not None:
                raise ProductionServingInferenceError(
                    "durable_learning_probe_gate_guard_required")
            guard_prompt_digest = getattr(pre_effect_guard, "prompt_digest", None)
            if (not isinstance(guard_prompt_digest, str)
                    or guard_prompt_digest != digest_payload({
                        "prompt": effective_prompt})):
                raise ProductionServingInferenceError(
                    "durable_learning_probe_guard_prompt_mismatch")
        invoker = GovernedLocalModelInvoker(
            model=model, authority_map=authority, kernel=self._serving._kernel,
            runtime_root=self._serving._handle.root / "local-model" / "inference")
        handle = self._serving._handle
        receipt_directory = handle.fixed_object("local-model/inference/receipts")
        handle.ensure_directory(receipt_directory)

        def publish_receipt(value: Mapping[str, Any]) -> None:
            receipt_id = value.get("receipt_id")
            if (not isinstance(receipt_id, str) or len(receipt_id) != 30
                    or not receipt_id.startswith("lmrec-")
                    or any(character not in "0123456789abcdef" for character in receipt_id[6:])):
                raise ProductionServingInferenceError("invocation_receipt_identity_invalid")
            valid, findings = validate_receipt(value)
            if not valid:
                raise ProductionServingInferenceError("invocation_receipt_validation_failed:" + findings[0])
            target = receipt_directory.child(receipt_id + ".json")
            payload = (json.dumps(dict(value), sort_keys=True, separators=(",", ":"),
                                 ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
            if len(payload) > MAX_INVOCATION_RECEIPT_BYTES:
                raise ProductionServingInferenceError("invocation_receipt_size_bound_exceeded")
            handle.durable_replace(target, payload)

        invoker.register_evidence_sink(publish_receipt)
        request = invoker.build_request(
            purpose="local_user_chat", prompt=effective_prompt, caller=caller,
            correlation_id=correlation_id, budget=effective_budget,
            upstream_evidence={"current_serving_lifetime": linkage}, linkage=linkage)
        request_receipt_bytes = json.dumps(request.to_receipt_request_dict(),
            sort_keys=True, separators=(",", ":"), ensure_ascii=False,
            allow_nan=False).encode("utf-8")
        # Leave bounded room for the receipt envelope and resource linkage,
        # which are added after backend entry.
        if len(request_receipt_bytes) + 8192 > MAX_INVOCATION_RECEIPT_BYTES:
            raise ProductionServingInferenceError(
                "invocation_request_receipt_size_bound_exceeded")

        def current() -> None:
            # Both guards use the chat child’s own launcher handoff, never the
            # maintenance daemon’s independently running software identity.
            # The post-effect guard ensures a completed receipt cannot span a
            # detected source-generation change during inference.
            try:
                self._serving._current_inference_model(session)
            except ProductionServingError as exc:
                raise ProductionServingInferenceError("serving_lifetime_not_current") from exc
            current_generation = self._software_generation_attribution()
            if current_generation != software_generation_attribution:
                raise ProductionServingInferenceError("chat_process_generation_changed_during_inference")

        def pre_effect_current() -> Mapping[str, Any] | None:
            current()
            # A selected or conservative gaming profile may arrive after the
            # admission snapshot but before backend entry. Do not let a request
            # whose budgets were derived in normal mode cross that boundary.
            if workload_state.get("effective_mode") != "gaming":
                latest_workload = self.current_workload_state()
                if latest_workload.get("effective_mode") == "gaming":
                    latest_game_active = (
                        latest_workload.get("configured_mode") == "automatic"
                        and latest_workload.get("observation_status") == "available"
                        and (latest_workload.get("game_foreground") is True
                            or latest_workload.get("game_process_running") is True))
                    if latest_game_active:
                        provenance = latest_workload.get("transport_provenance")
                        message_id = (provenance.get("message_id")
                            if isinstance(provenance, Mapping) else None)
                        if not isinstance(message_id, str) or re.fullmatch(
                                r"[0-9a-f]{64}", message_id) is None:
                            raise LocalModelInvocationDeferred(
                                "game_workload_provenance_unavailable_before_backend_entry")
                        raise LocalModelInvocationDeferred(
                            "verified_game_workload_arrived_before_backend_entry:"
                            + message_id)
                    if (latest_workload.get("configured_mode") == "gaming"
                            and latest_workload.get("mode_source") == "operator_selected"):
                        raise LocalModelInvocationDeferred(
                            "operator_selected_gaming_profile_arrived_before_backend_entry")
                    raise LocalModelInvocationDeferred(
                        "conservative_gaming_profile_arrived_before_backend_entry")
            return pre_effect_guard() if pre_effect_guard is not None else None

        def current_after() -> None:
            try:
                current()
            except ProductionServingInferenceError:
                self._serving._invalidate_inference_session(session, "currentness_changed_during_inference")
                raise

        # The read-only observer refuses more than this many receipts. Hold
        # one process-local slot across backend execution and durable receipt
        # publication so concurrent requests cannot exceed that source bound.
        with self._receipt_capacity_lock:
            try:
                receipt_names = handle.list_regular_names(
                    receipt_directory, max_entries=MAX_INVOCATION_RECEIPTS)
            except Exception as exc:
                raise ProductionServingInferenceError(
                    "invocation_receipt_capacity_observation_unavailable") from exc
            if len(receipt_names) >= MAX_INVOCATION_RECEIPTS:
                raise ProductionServingInferenceError(
                    "invocation_receipt_capacity_exhausted")
            with self._active_invoker_lock:
                previous_invoker = self._active_invoker
                if (previous_invoker is not None
                        and previous_invoker.backend_work_pending()):
                    if previous_invoker.model is not model:
                        raise ProductionServingInferenceError(
                            "prior_serving_backend_worker_not_quiescent")
                    # Reuse the owner that still holds the exact worker lock.
                    # A new invoker would have a fresh lock and could overlap
                    # a backend worker left running after a bounded timeout.
                    invoker = previous_invoker
                self._active_invoker = invoker
            self._notify_resource_reconciliation_wakeup()
            try:
                receipt = invoker.invoke(
                    request,
                    pre_effect_guard=pre_effect_current,
                    post_effect_guard=current_after,
                    resource_context=resource_context,
                )
            finally:
                def clear_after_backend_quiescence() -> None:
                    with self._active_invoker_lock:
                        if self._active_invoker is invoker:
                            self._active_invoker = None
                    self._notify_resource_reconciliation_wakeup()
                invoker.on_backend_quiescence(clear_after_backend_quiescence)
            if receipt.admission_decision_ref != binding["model_serving_admission_ref"]:
                self._release_after_host_pressure(session, model, receipt)
        if receipt.admission_decision_ref == binding["model_serving_admission_ref"]:
            raise ProductionServingInferenceError("inference_admission_not_independent")
        return receipt

    def verify_stored_chat_invocation(self, *, receipt_id: str, receipt_digest: str,
                                     session_id: str, user_turn_id: str,
                                     assistant_text: str | None = None,
                                     client_request_id_digest: str | None = None) -> Mapping[str, Any]:
        """Reconstruct one prior chat model identity from installation custody."""
        if (not isinstance(receipt_id, str) or len(receipt_id) != 30 or not receipt_id.startswith("lmrec-")
                or any(character not in "0123456789abcdef" for character in receipt_id[6:])):
            raise ProductionServingInferenceError("stored_invocation_identity_invalid")
        try:
            raw = self._serving._handle.read_regular_bounded(
                self._serving._handle.fixed_object(f"local-model/inference/receipts/{receipt_id}.json"),
                max_bytes=1_048_576)
            value = json.loads(raw.decode("utf-8"))
        except (OSError, UnicodeError, ValueError, TypeError) as exc:
            raise ProductionServingInferenceError("stored_invocation_unavailable_or_invalid") from exc
        if (not isinstance(value, Mapping)
                or json.dumps(dict(value), sort_keys=True, separators=(",", ":"),
                    ensure_ascii=False, allow_nan=False).encode("utf-8") + b"\n" != raw
                or value.get("receipt_id") != receipt_id or value.get("receipt_digest") != receipt_digest):
            raise ProductionServingInferenceError("stored_invocation_identity_mismatch")
        valid, findings = validate_receipt(value)
        request = value.get("request")
        if not isinstance(request, Mapping):
            raise ProductionServingInferenceError("stored_invocation_request_invalid")
        request_semantic = {key: item for key, item in request.items()
            if key not in {"request_id", "request_digest", "raw_prompt_stored", "ephemeral_prompt_handling"}}
        request_digest = digest_payload(request_semantic)
        if (not valid or value.get("status") != "admitted_completed"
                or not isinstance(value.get("effects"), Mapping)
                or value["effects"].get("local_model_inference") is not True
                or not isinstance(value.get("output_digest"), str)
                or request.get("request_digest") != request_digest
                or request.get("request_id") != "lmreq-" + request_digest[:24]
                or request.get("caller") != "chat_service" or request.get("purpose") != "local_user_chat"):
            raise ProductionServingInferenceError("stored_invocation_not_completed_chat")
        upstream = request.get("upstream_evidence")
        linkage = request.get("linkage")
        lifetime = upstream.get("current_serving_lifetime") if isinstance(upstream, Mapping) else None
        if (not isinstance(lifetime, Mapping) or not isinstance(linkage, Mapping)
                or linkage != dict(lifetime)
                or dict(request.get("active_model_identity", {})) != dict(lifetime.get("observed_loaded_model_identity", {}))):
            raise ProductionServingInferenceError("stored_invocation_serving_binding_invalid")
        caller_context = lifetime.get("caller_context")
        if (not isinstance(caller_context, Mapping) or caller_context.get("session_id") != session_id
                or caller_context.get("user_turn_id") != user_turn_id):
            raise ProductionServingInferenceError("stored_invocation_conversation_binding_invalid")
        if client_request_id_digest is not None:
            if (not isinstance(client_request_id_digest, str) or len(client_request_id_digest) != 64
                    or any(character not in "0123456789abcdef" for character in client_request_id_digest)
                    or caller_context.get("client_request_id_digest") != client_request_id_digest):
                raise ProductionServingInferenceError("stored_invocation_client_request_binding_invalid")
        serving_reference_keys = ("serving_receipt_id", "serving_receipt_semantic_digest",
            "serving_operation_attempt_id", "serving_operation_attempt_semantic_digest")
        serving_reference_values = [lifetime.get(key) for key in serving_reference_keys]
        serving_receipt_lineage: dict[str, Any] = {"status": "historically_unbound"}
        if any(item is not None for item in serving_reference_values):
            if any(not isinstance(item, str) or not item for item in serving_reference_values):
                raise ProductionServingInferenceError("stored_invocation_serving_receipt_identity_incomplete")
            serving_receipt_id, serving_receipt_digest, serving_attempt_id, serving_attempt_digest = (
                serving_reference_values)
            try:
                serving_history = read_serving_operation_history(self._serving._handle)
            except ProductionServingError as exc:
                raise ProductionServingInferenceError("stored_invocation_serving_history_invalid") from exc
            matching_history = [item for item in serving_history
                if item.get("receipt_semantic_digest") == serving_receipt_digest
                and isinstance(item.get("receipt"), Mapping)
                and item["receipt"].get("receipt_id") == serving_receipt_id]
            if len(matching_history) != 1:
                raise ProductionServingInferenceError("stored_invocation_serving_receipt_unavailable")
            serving_history_item = matching_history[0]
            serving_receipt = serving_history_item["receipt"]
            serving_binding = serving_receipt.get("binding")
            serving_binding_fields = (
                "installation_identity", "serving_operation_id", "activation_state_semantic_digest",
                "activation_generation", "activation_predecessor_state_digest",
                "activation_receipt_id", "activation_receipt_semantic_digest",
                "model_serving_admission_ref", "authority_map_digest", "model_id",
                "artifact_id", "artifact_sha256", "runtime_id", "observed_loaded_model_identity",
            )
            if (serving_history_item.get("status") != "serving_receipt_verified"
                    or serving_receipt.get("session_id") != lifetime.get("serving_session_id")
                    or serving_history_item.get("attempt_semantic_digest") != serving_attempt_digest
                    or not isinstance(serving_history_item.get("attempt"), Mapping)
                    or serving_history_item["attempt"].get("attempt_id") != serving_attempt_id
                    or not isinstance(serving_binding, Mapping)
                    or any(lifetime.get(key) != serving_binding.get(key)
                        for key in serving_binding_fields)):
                raise ProductionServingInferenceError("stored_invocation_serving_receipt_lineage_mismatch")
            serving_receipt_lineage = {
                "status": "reservation_and_serving_receipt_verified",
                "serving_receipt_id": serving_receipt_id,
                "serving_receipt_semantic_digest": serving_receipt_digest,
                "serving_operation_attempt_id": serving_attempt_id,
                "serving_operation_attempt_semantic_digest": serving_attempt_digest,
            }
        software_generation = linkage.get("software_generation_attribution")
        if software_generation == unavailable_chat_process_software_generation():
            pass
        elif (isinstance(software_generation, Mapping)
                and software_generation.get("status") == "runtime_launcher_process_and_source_bound"):
            handoff_id = software_generation.get("handoff_id")
            handoff_digest = software_generation.get("handoff_digest")
            if not isinstance(handoff_id, str) or not isinstance(handoff_digest, str):
                raise ProductionServingInferenceError("stored_invocation_software_generation_posture_invalid")
            try:
                historical = verify_stored_chat_process_handoff(
                    handle=self._serving._handle, handoff_id=handoff_id,
                    expected_digest=handoff_digest)
            except ChatProcessGenerationError as exc:
                raise ProductionServingInferenceError("stored_invocation_software_generation_handoff_invalid") from exc
            if dict(historical) != dict(software_generation):
                raise ProductionServingInferenceError("stored_invocation_software_generation_handoff_mismatch")
            handoff_operation = historical.get("configured_serving_operation_id")
            serving_operation = lifetime.get("serving_operation_id")
            if (handoff_operation is not None and handoff_operation != serving_operation):
                raise ProductionServingInferenceError("stored_invocation_serving_operation_handoff_mismatch")
        else:
            raise ProductionServingInferenceError("stored_invocation_software_generation_posture_invalid")
        assistant_output_lineage = None
        if assistant_text is not None:
            if not isinstance(assistant_text, str) or not assistant_text:
                raise ProductionServingInferenceError("stored_invocation_transcript_text_invalid")
            transcript_text_digest = digest_payload({"text": assistant_text})
            if not value.get("output_truncated"):
                if digest_payload({"output": assistant_text}) == value.get("output_digest"):
                    output_posture = "exact_invocation_output_match"
                else:
                    original_output = value.get("output_text")
                    request_linkage = request.get("linkage")
                    serving_mode = lifetime.get("workload_mode")
                    expected_output, correction = corrected_gaming_output(
                        original_output if isinstance(original_output, str) else "",
                        workload_mode=str(serving_mode or "normal"),
                        screen_observation_provenance=(request_linkage.get("screen_observation_provenance")
                            if isinstance(request_linkage, Mapping) else None),
                        social_checkin=(isinstance(request_linkage, Mapping)
                            and request_linkage.get("chat_response_style") == "social_checkin"))
                    if (correction is None or expected_output != assistant_text
                            or digest_payload({"output": original_output}) != value.get("output_digest")):
                        raise ProductionServingInferenceError("stored_invocation_transcript_output_mismatch")
                    output_posture = "grounding_policy_fallback"
            else:
                output_posture = "truncated_transcript_original_output_relation_unknown"
            assistant_output_lineage = {
                "status": output_posture,
                "invocation_output_digest": value.get("output_digest"),
                "transcript_text_digest": transcript_text_digest,
                "invocation_output_text_sha256": hashlib.sha256(
                    str(value.get("output_text", "")).encode("utf-8")).hexdigest(),
                "transcript_text_sha256": hashlib.sha256(
                    assistant_text.encode("utf-8")).hexdigest(),
                "output_truncated": value.get("output_truncated"),
            }
            if output_posture == "grounding_policy_fallback":
                if correction is None:
                    raise ProductionServingInferenceError(
                        "stored_invocation_grounding_lineage_missing")
                assistant_output_lineage.update({
                    "policy_id": correction["policy_id"],
                    "reason_code": correction["reason_code"],
                })
        identity_keys: tuple[str, ...] = ("installation_identity", "activation_state_semantic_digest", "activation_generation",
            "activation_predecessor_state_digest", "activation_receipt_id", "activation_receipt_semantic_digest",
            "model_id", "observed_loaded_model_identity", "artifact_id", "artifact_sha256", "runtime_id",
            "authority_map_digest")
        identity_keys = identity_keys + tuple(key for key in serving_reference_keys if key in lifetime)
        if any(key not in lifetime for key in identity_keys):
            raise ProductionServingInferenceError("stored_invocation_serving_identity_incomplete")
        generation_config = value.get("generation_config")
        if not isinstance(generation_config, Mapping):
            raise ProductionServingInferenceError("stored_invocation_generation_config_invalid")
        guard_evidence = self._verify_stored_pre_effect_guard_evidence(
            receipt_id=receipt_id, receipt_digest=receipt_digest,
            request_id=request["request_id"], request_digest=request_digest)
        result = {"serving_identity": {key: lifetime[key] for key in identity_keys},
                "loaded_model_identity": dict(request["active_model_identity"]),
                "request_id": request["request_id"], "receipt_id": receipt_id,
                "receipt_digest": receipt_digest, "status": value["status"],
                "prompt_digest": request.get("prompt_digest"),
                "output_digest": value.get("output_digest"),
                "observed_at": value.get("observed_at"),
                "event_time_posture": "invocation_receipt_observed_at_digest_bound",
                "request_linkage": dict(request.get("linkage", {})),
                "generation_config_digest": digest_payload(dict(generation_config)),
                "output_truncated": value.get("output_truncated"),
                "fallback_occurred": value.get("fallback_occurred"),
                "software_generation_attribution": dict(software_generation),
                "caller_linkage": dict(caller_context),
                "serving_receipt_lineage": serving_receipt_lineage,
                "assistant_output_lineage": assistant_output_lineage}
        if guard_evidence is not None:
            result["pre_effect_guard_evidence"] = guard_evidence
        return result

    def _verify_stored_pre_effect_guard_evidence(self, *, receipt_id: str,
            receipt_digest: str, request_id: str,
            request_digest: str) -> dict[str, Any] | None:
        handle = self._serving._handle
        directory = handle.fixed_object(
            "local-model/inference/pre_effect_guard_evidence")
        try:
            names = handle.list_regular_names(directory, max_entries=MAX_INVOCATION_RECEIPTS)
        except InstallationStateError as exc:
            if exc.code in {"state_directory_missing", "state_parent_missing"}:
                return None
            raise ProductionServingInferenceError(
                "stored_pre_effect_guard_directory_invalid") from exc
        name = receipt_id + ".json"
        if name not in names:
            return None
        try:
            raw = handle.read_regular_bounded(directory.child(name),
                max_bytes=65_536)
            value = json.loads(raw.decode("utf-8"))
        except (InstallationStateError, UnicodeError, ValueError, TypeError) as exc:
            raise ProductionServingInferenceError(
                "stored_pre_effect_guard_evidence_invalid") from exc
        if (not isinstance(value, Mapping)
                or json.dumps(dict(value), sort_keys=True, indent=2,
                    ensure_ascii=False, allow_nan=False).encode("utf-8") + b"\n" != raw):
            raise ProductionServingInferenceError(
                "stored_pre_effect_guard_evidence_noncanonical")
        semantic = {key: item for key, item in value.items()
            if key != "evidence_digest"}
        evidence = value.get("guard_evidence")
        if (set(value) != {"schema_version", "receipt_id", "receipt_digest",
                "request_id", "request_digest", "guard_evidence", "evidence_digest"}
                or value.get("schema_version") !=
                    "sentientos.local_model_pre_effect_guard_evidence:v1"
                or value.get("receipt_id") != receipt_id
                or value.get("receipt_digest") != receipt_digest
                or value.get("request_id") != request_id
                or value.get("request_digest") != request_digest
                or not isinstance(evidence, Mapping)
                or value.get("evidence_digest") != digest_payload(semantic)):
            raise ProductionServingInferenceError(
                "stored_pre_effect_guard_evidence_binding_invalid")
        return dict(value)


    def inspect_interrupted_chat_invocation(self, *, session_id: str, user_turn_id: str,
                                             client_request_id_digest: str | None = None
                                             ) -> Mapping[str, Any]:
        """Classify matching receipt custody without recovering output or replaying inference."""
        if (not isinstance(session_id, str) or not session_id
                or not isinstance(user_turn_id, str)
                or re.fullmatch(r"turn-[0-9a-f]{24}", user_turn_id) is None):
            raise ProductionServingInferenceError("interrupted_chat_identity_invalid")
        if client_request_id_digest is not None and (
                not isinstance(client_request_id_digest, str)
                or re.fullmatch(r"[0-9a-f]{64}", client_request_id_digest) is None):
            raise ProductionServingInferenceError("interrupted_chat_request_digest_invalid")
        handle = self._serving._handle
        try:
            names = handle.list_regular_names(
                handle.fixed_object("local-model/inference/receipts"), max_entries=MAX_INVOCATION_RECEIPTS)
        except InstallationStateError as exc:
            if exc.code in {"state_directory_missing", "state_parent_missing"}:
                names = ()
            else:
                raise ProductionServingInferenceError(
                    "interrupted_chat_receipt_directory_invalid") from exc
        matches: list[Mapping[str, Any]] = []
        total_bytes = 0
        for name in names:
            if re.fullmatch(r"\.lmrec-[0-9a-f]{24}\.json\.[A-Za-z0-9_-]{1,64}\.tmp", name) is not None:
                continue
            if re.fullmatch(r"lmrec-[0-9a-f]{24}\.json", name) is None:
                raise ProductionServingInferenceError("interrupted_chat_receipt_name_invalid")
            receipt_id = name[:-5]
            try:
                raw = handle.read_regular_bounded(
                    handle.fixed_object(f"local-model/inference/receipts/{name}"),
                    max_bytes=MAX_INVOCATION_RECEIPT_BYTES)
                total_bytes += len(raw)
                if total_bytes > 16 * 1024 * 1024:
                    raise ProductionServingInferenceError(
                        "interrupted_chat_receipt_scan_retention_limit")
                value = json.loads(raw.decode("utf-8"))
            except (OSError, UnicodeError, ValueError, TypeError) as exc:
                raise ProductionServingInferenceError(
                    "interrupted_chat_receipt_unavailable_or_invalid") from exc
            if (not isinstance(value, Mapping)
                    or json.dumps(dict(value), sort_keys=True, separators=(",", ":"),
                        ensure_ascii=False, allow_nan=False).encode("utf-8") + b"\n" != raw
                    or value.get("receipt_id") != receipt_id):
                raise ProductionServingInferenceError("interrupted_chat_receipt_canonicality_invalid")
            valid, findings = validate_receipt(value)
            if not valid:
                raise ProductionServingInferenceError(
                    "interrupted_chat_receipt_invalid:" + findings[0])
            request = value.get("request")
            request_linkage = request.get("linkage") if isinstance(request, Mapping) else None
            caller_context = (request_linkage.get("caller_context")
                if isinstance(request_linkage, Mapping) else None)
            if (not isinstance(request, Mapping)
                    or request.get("caller") != "chat_service"
                    or request.get("purpose") != "local_user_chat"
                    or not isinstance(caller_context, Mapping)
                    or caller_context.get("session_id") != session_id
                    or caller_context.get("user_turn_id") != user_turn_id):
                continue
            if (client_request_id_digest is not None
                    and caller_context.get("client_request_id_digest")
                        != client_request_id_digest):
                continue
            matches.append(value)
        if len(matches) > 1:
            raise ProductionServingInferenceError(
                "interrupted_chat_multiple_matching_invocation_receipts")
        if not matches:
            return {"status": "no_matching_verified_invocation_receipt"}
        value = matches[0]
        complete = (value.get("status") == "admitted_completed"
            and isinstance(value.get("effects"), Mapping)
            and value["effects"].get("local_model_inference") is True
            and isinstance(value.get("output_digest"), str))
        return {
            "status": ("completed_response_body_not_retained" if complete
                else "matching_invocation_receipt_incomplete"),
            "receipt_id": value.get("receipt_id"),
            "receipt_digest": value.get("receipt_digest"),
            "request_id": (value.get("request", {}).get("request_id")
                if isinstance(value.get("request"), Mapping) else None),
            "invocation_status": value.get("status"),
            "output_digest": value.get("output_digest") if complete else None,
        }
