from __future__ import annotations

import json, math, os, time, concurrent.futures, threading, uuid
from copy import deepcopy
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Protocol, cast

from .control_plane_kernel import (AdmissionOutcome, AuthorityClass,
    ControlActionDecision, ControlActionRequest, ControlPlaneKernel,
    LifecyclePhase, get_control_plane_kernel)
from .local_model_authority import (LocalModelAuthorityMap, LocalModelAuthorityRecord,
    ROOTLESS_EXPERIMENTAL_EPISTEMIC_PURPOSE, ROOTLESS_EXPERIMENTAL_PURPOSE,
    ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES,
    atomic_write_json, digest_payload, validate_authority_map)
from .causal_resource_principal import CausalResourcePrincipal
from .causal_resource_principal_authentication import AuthenticatedRootPrincipalEvidence
from .causal_resource_principal_currentness import CurrentAuthenticatedRootPrincipalEvidence
from .governed_local_model_resource_allocation import (
    GovernedLocalModelResourceAllocation,
    GovernedLocalModelResourceAllocator,
    GovernedLocalModelResourceError,
    GovernedLocalModelResourcePolicy,
)

class LocalModelInvoker(Protocol):
    def build_request(self, **kwargs: Any) -> Any: ...
    def invoke(self, request: Any, **kwargs: Any) -> Any: ...


INTERVENTION_PURPOSE = "resident_developmental_history_intervention_experiment"
MODEL_REPLACEMENT_PURPOSE = "resident_developmental_model_replacement_experiment"
SUPPORTED_PURPOSES = {"local_user_chat", "local_model_commissioning_smoke", "genesis_proposal_advice", "discernment_judgment", "maintenance_implementation", "resident_developmental_interpretation", "resident_developmental_retrieval_cognition", INTERVENTION_PURPOSE, "resident_developmental_model_replacement_experiment", ROOTLESS_EXPERIMENTAL_PURPOSE, ROOTLESS_EXPERIMENTAL_EPISTEMIC_PURPOSE}
FORBIDDEN_EFFECTS = {"provider_network": False, "tool": False, "memory": False, "action": False, "adoption": False, "repository_mutation": False}
INVOCATION_RECEIPT_SCHEMA = "sentientos.local_model_invocation_receipt:v2"
INVOCATION_RECEIPT_SCHEMA_V3 = "sentientos.local_model_invocation_receipt:v3"
INVOCATION_RECEIPT_SCHEMA_V4 = "sentientos.local_model_invocation_receipt:v4"
INVOCATION_RECEIPT_SCHEMA_V5 = "sentientos.local_model_invocation_receipt:v5"
INVOCATION_RECEIPT_SCHEMA_V6 = "sentientos.local_model_invocation_receipt:v6"
INVOCATION_RECEIPT_SCHEMA_V7 = "sentientos.local_model_invocation_receipt:v7"
INVOCATION_RECEIPT_SCHEMA_V8 = "sentientos.local_model_invocation_receipt:v8"
INVOCATION_RECEIPT_SCHEMA_V9 = "sentientos.local_model_invocation_receipt:v9"
INVOCATION_RECEIPT_SCHEMA_V10 = "sentientos.local_model_invocation_receipt:v10"
CANCELLATION_ADMISSION_DECISION_WITNESS_SCHEMA = (
    "sentientos.cancellation_admission_decision_witness:v1")
CANCELLATION_ADMISSION_DECISION_WITNESS_SCHEMA_V2 = (
    "sentientos.cancellation_admission_decision_witness:v2")
LLAMA_COMPLETION_OBSERVATION_SCHEMA_V1 = "sentientos.llama_cpp_completion_observation:v1"
LLAMA_COMPLETION_OBSERVATION_SCHEMA = "sentientos.llama_cpp_completion_observation:v2"
LLAMA_COMPLETION_OBSERVATION_SCHEMA_V3 = "sentientos.llama_cpp_completion_observation:v3"
LLAMA_INVOCATION_RESOURCE_OBSERVATION_SCHEMA = (
    "sentientos.llama_cpp_invocation_resource_observation:v1")
LLAMA_BACKEND_THREAD_LIMIT_CONTROL_SCHEMA = (
    "sentientos.llama_cpp_backend_thread_limit_control:v1")
MAX_INVOCATION_RECEIPT_BYTES = 256 * 1024
MAX_INVOCATION_RECEIPTS = 256
OLLAMA_BACKEND_DIAGNOSTICS = frozenset({
    "ollama_server_memory_pressure",
    "ollama_server_context_limit",
    "ollama_server_model_unavailable",
    "ollama_server_worker_failure",
    "ollama_server_request_rejected",
    "ollama_server_other",
    "ollama_transport_timeout",
    "ollama_transport_connection_failure",
    "ollama_transport_protocol_failure",
    "ollama_transport_other",
})


def validate_llama_completion_observation(value: object) -> bool:
    """Validate bounded backend facts and optional exact-worker resource measurements."""
    if not isinstance(value, Mapping):
        return False
    common = {"schema_version", "backend", "finish_reason", "completion_tokens",
              "prompt_tokens", "token_limit_reached"}
    schema = value.get("schema_version")
    if schema == LLAMA_COMPLETION_OBSERVATION_SCHEMA_V1:
        if set(value) != common:
            return False
    elif schema in {LLAMA_COMPLETION_OBSERVATION_SCHEMA,
                    LLAMA_COMPLETION_OBSERVATION_SCHEMA_V3}:
        expected = common | {"invocation_resources"}
        if schema == LLAMA_COMPLETION_OBSERVATION_SCHEMA_V3:
            expected.add("backend_thread_limit_control")
        if set(value) != expected:
            return False
        metrics = value.get("invocation_resources")
        if (not isinstance(metrics, Mapping)
                or set(metrics) != {"schema_version", "user_cpu_seconds",
                    "system_cpu_seconds", "wall_seconds", "process_peak_rss_bytes"}
                or metrics.get("schema_version") != LLAMA_INVOCATION_RESOURCE_OBSERVATION_SCHEMA):
            return False
        for name in ("user_cpu_seconds", "system_cpu_seconds", "wall_seconds"):
            metric = metrics.get(name)
            if metric is not None:
                try:
                    valid_metric = (not isinstance(metric, bool)
                        and isinstance(metric, (int, float))
                        and math.isfinite(float(metric)) and 0 <= float(metric) <= 3600)
                except (OverflowError, TypeError, ValueError):
                    valid_metric = False
                if not valid_metric:
                    return False
        rss = metrics.get("process_peak_rss_bytes")
        if rss is not None and (type(rss) is not int or not 0 <= rss <= 1_099_511_627_776):
            return False
        if schema == LLAMA_COMPLETION_OBSERVATION_SCHEMA_V3:
            control = value.get("backend_thread_limit_control")
            if (not isinstance(control, Mapping)
                    or set(control) != {"schema_version", "requested_ceiling",
                        "setter_function", "n_threads_argument", "n_threads_batch_argument"}
                    or control.get("schema_version") != LLAMA_BACKEND_THREAD_LIMIT_CONTROL_SCHEMA):
                return False
            requested = control.get("requested_ceiling")
            setter = control.get("setter_function")
            n_threads = control.get("n_threads_argument")
            n_threads_batch = control.get("n_threads_batch_argument")
            if requested is None:
                if setter is not None or n_threads is not None or n_threads_batch is not None:
                    return False
            elif (type(requested) is not int or not 1 <= requested <= 256
                    or setter != "llama_set_n_threads"
                    or type(n_threads) is not int or not 1 <= n_threads <= requested
                    or type(n_threads_batch) is not int
                    or not 1 <= n_threads_batch <= requested):
                return False
    else:
        return False
    if (value.get("backend") != "llama_cpp"
            or value.get("finish_reason") not in {"stop", "length", "unknown"}
            or any(value.get(name) is not None and (type(value.get(name)) is not int
                or not 0 <= value[name] <= 131072)
                for name in ("completion_tokens", "prompt_tokens"))
            or value.get("token_limit_reached") is not (
                True if value.get("finish_reason") == "length" else
                False if value.get("finish_reason") == "stop" else None)):
        return False
    return True


def _valid_backend_resource_observation(value: object, *,
        expected_source: str | None = None) -> bool:
    fields = {"schema_version", "backend", "observation_source",
        "user_cpu_seconds", "system_cpu_seconds", "wall_seconds",
        "process_peak_rss_bytes"}
    if (not isinstance(value, Mapping) or set(value) != fields
            or value.get("schema_version") !=
                "sentientos.governed_local_model_backend_resource_observation:v1"
            or value.get("backend") != "llama_cpp"
            or (expected_source is not None
                and value.get("observation_source") != expected_source)
            or value.get("observation_source") not in {
                "exact_runtime_worker_process",
                "parent_sampled_exact_runtime_worker"}):
        return False
    for name in ("user_cpu_seconds", "system_cpu_seconds", "wall_seconds"):
        metric = value.get(name)
        if metric is None:
            continue
        try:
            if (isinstance(metric, bool) or not isinstance(metric, (int, float))
                    or not math.isfinite(float(metric)) or not 0 <= float(metric) <= 3600):
                return False
        except (OverflowError, TypeError, ValueError):
            return False
    rss = value.get("process_peak_rss_bytes")
    return rss is None or (type(rss) is int and 0 <= rss <= 1_099_511_627_776)


def validate_backend_completion_observation(value: object) -> bool:
    """Validate bounded completion facts from supported local inference backends."""
    if validate_llama_completion_observation(value):
        return True
    keys = {"schema_version", "backend", "finish_reason", "completion_tokens",
        "prompt_tokens", "token_limit_reached", "total_duration_ns",
        "load_duration_ns", "prompt_eval_duration_ns", "eval_duration_ns"}
    if not isinstance(value, Mapping):
        return False
    schema = value.get("schema_version")
    if schema == "sentientos.ollama_completion_observation:v1":
        if set(value) != keys:
            return False
    elif schema == "sentientos.ollama_completion_observation:v2":
        if set(value) != keys | {"first_token_duration_ns"}:
            return False
        first_token = value.get("first_token_duration_ns")
        if (first_token is not None and (type(first_token) is not int
                or not 0 <= first_token <= 3_600_000_000_000)):
            return False
    elif schema == "sentientos.ollama_completion_observation:v3":
        if set(value) != keys | {"first_token_duration_ns",
                "backend_request_options"}:
            return False
        first_token = value.get("first_token_duration_ns")
        if (first_token is not None and (type(first_token) is not int
                or not 0 <= first_token <= 3_600_000_000_000)):
            return False
        options = value.get("backend_request_options")
        required_options = {"num_ctx", "num_predict", "num_gpu",
            "temperature", "top_p", "repeat_penalty"}
        allowed_options = required_options | {"num_thread", "seed", "top_k"}
        def valid_numeric_option(item: object, lower: float,
                upper: float) -> bool:
            if isinstance(item, bool) or not isinstance(item, (int, float)):
                return False
            try:
                normalized = float(item)
            except (OverflowError, TypeError, ValueError):
                return False
            return math.isfinite(normalized) and lower <= normalized <= upper

        if (not isinstance(options, Mapping)
                or not required_options.issubset(options)
                or set(options) - allowed_options
                or any(type(options.get(key)) is not int
                    or not lower <= options[key] <= upper
                    for key, lower, upper in (
                        ("num_ctx", 1, 8192),
                        ("num_predict", 1, 4096),
                        ("num_gpu", 0, 128)))
                or any(not valid_numeric_option(options.get(key), lower, upper)
                    for key, lower, upper in (
                        ("temperature", 0.0, 1.2),
                        ("top_p", 0.1, 1.0),
                        ("repeat_penalty", 0.8, 1.5)))
                or ("num_thread" in options and (type(options["num_thread"])
                    is not int or not 1 <= options["num_thread"] <= 16))
                or ("seed" in options and (type(options["seed"]) is not int
                    or not 0 <= options["seed"] <= 2**31 - 1))
                or ("top_k" in options and (type(options["top_k"]) is not int
                    or not 0 <= options["top_k"] <= 4096))):
            return False
    elif schema == "sentientos.ollama_completion_observation:v4":
        expected = keys | {"first_token_duration_ns",
            "backend_request_options", "loaded_model_manifest_digest"}
        if set(value) != expected:
            return False
        digest = value.get("loaded_model_manifest_digest")
        if (not isinstance(digest, str) or len(digest) != 64
                or any(character not in "0123456789abcdef" for character in digest)):
            return False
        # Reuse v3's option and latency checks with the version-specific field
        # removed; legacy v3 receipts retain their original exact schema.
        legacy = dict(value)
        legacy["schema_version"] = "sentientos.ollama_completion_observation:v3"
        legacy.pop("loaded_model_manifest_digest")
        if not validate_backend_completion_observation(legacy):
            return False
    else:
        return False
    if (value.get("backend") != "ollama"
            or value.get("finish_reason") not in {"stop", "length", "unknown"}
            or value.get("token_limit_reached") is not (
                True if value.get("finish_reason") == "length" else
                False if value.get("finish_reason") == "stop" else None)):
        return False
    for key, maximum in (("completion_tokens", 131072), ("prompt_tokens", 131072),
            ("total_duration_ns", 3_600_000_000_000), ("load_duration_ns", 3_600_000_000_000),
            ("prompt_eval_duration_ns", 3_600_000_000_000), ("eval_duration_ns", 3_600_000_000_000)):
        item = value.get(key)
        if item is not None and (type(item) is not int or not 0 <= item <= maximum):
            return False
    return True


def _valid_cancellation_admission_request_binding(value: object,
        request: object) -> bool:
    if not isinstance(value, str) or not value.startswith("kernel_decision:"):
        return False
    if not isinstance(request, Mapping):
        return False
    request_reference = {key: request.get(key) for key in (
        "request_id", "request_digest", "correlation_id")}
    if not all(isinstance(item, str) and item for item in request_reference.values()):
        return False
    reference_digest = digest_payload(request_reference)
    correlation = value[len("kernel_decision:"):]
    for kind in ("inference-preemption", "resource-release"):
        prefix = f"active-{kind}:{reference_digest}:"
        if correlation.startswith(prefix) and correlation[len(prefix):]:
            return True
    return False


def _active_preemption_matches_invocation(preemption: object,
        request: Mapping[str, Any]) -> bool:
    if not isinstance(preemption, Mapping):
        return False
    linkage = request.get("linkage")
    identity = request.get("active_model_identity")
    return (isinstance(linkage, Mapping)
        and isinstance(linkage.get("serving_session_id"), str)
        and preemption.get("serving_session_id") == linkage.get("serving_session_id")
        and isinstance(identity, Mapping)
        and isinstance(linkage.get("observed_loaded_model_identity"), Mapping)
        and dict(identity) == dict(linkage["observed_loaded_model_identity"])
        and preemption.get("model_identity_digest") == digest_payload(dict(identity)))


def _valid_cancellation_admission_decision(value: object, *, reference: object,
        request: object, require_runtime_evidence: bool = False) -> bool:
    fields = {
        "schema_version", "event_type", "final_disposition", "outcome",
        "reason_codes", "delegate_checks_consulted", "lifecycle_phase",
        "current_phase", "requested_phase", "authority_class", "action_kind",
        "actor_source", "actor", "execution_owner", "target_subsystem",
        "delegated_outcomes", "federation_context", "proof_budget_context",
        "protected_mutation_intent", "correlation_id", "admission_decision_ref",
    }
    if (not isinstance(value, Mapping) or set(value) != fields
            or value.get("schema_version") not in {
                CANCELLATION_ADMISSION_DECISION_WITNESS_SCHEMA,
                CANCELLATION_ADMISSION_DECISION_WITNESS_SCHEMA_V2}
            or value.get("event_type") != "control_plane_decision"
            or value.get("final_disposition") != AdmissionOutcome.ALLOW.value
            or value.get("outcome") != AdmissionOutcome.ALLOW.value
            or value.get("admission_decision_ref") != reference
            or not _valid_cancellation_admission_request_binding(reference, request)
            or not isinstance(value.get("correlation_id"), str)
            or reference != "kernel_decision:" + value["correlation_id"]
            or not isinstance(value.get("reason_codes"), list)
            or not value.get("reason_codes")
            or not all(isinstance(reason, str) for reason in value["reason_codes"])
            or not isinstance(value.get("delegated_outcomes"), Mapping)
            or not isinstance(value.get("actor"), str)
            or value.get("actor_source") != value.get("actor")
            or value.get("execution_owner") != value.get("actor")
            or value.get("delegate_checks_consulted") != sorted(
                value["delegated_outcomes"])):
        return False
    governor = value["delegated_outcomes"].get("runtime_governor")
    if require_runtime_evidence:
        if (not isinstance(request, Mapping)
                or not isinstance(governor, Mapping) or governor.get("allowed") is not True
                or not isinstance(governor.get("evidence_refs"), Mapping)):
            return False
        evidence_refs = governor["evidence_refs"]
        actor = value.get("actor")
        if actor == "production_chat_game_workload_governor":
            game_evidence = evidence_refs.get("game_workload_evidence")
            request_reference = {key: request.get(key) for key in (
                "request_id", "request_digest", "correlation_id")}
            preemption = evidence_refs.get("active_inference_preemption")
            if (not isinstance(game_evidence, Mapping)
                    or game_evidence.get("status") != "current"
                    or game_evidence.get("game_active") is not True
                    or not isinstance(game_evidence.get("message_id"), str)
                    or not game_evidence.get("message_id")
                    or (value.get("schema_version") ==
                        CANCELLATION_ADMISSION_DECISION_WITNESS_SCHEMA_V2
                        and evidence_refs.get("active_inference_request_reference")
                            != request_reference)
                    or (value.get("schema_version") ==
                        CANCELLATION_ADMISSION_DECISION_WITNESS_SCHEMA_V2
                        and (not isinstance(preemption, Mapping)
                            or set(preemption) != {
                                "schema_version", "workload_mode", "serving_session_id",
                                "model_identity_digest", "game_workload_message_id",
                                "active_inference_request_reference"}
                            or preemption.get("schema_version") !=
                                "sentientos.active_inference_preemption:v2"
                            or preemption.get("active_inference_request_reference")
                                != request_reference
                            or preemption.get("game_workload_message_id")
                                != game_evidence.get("message_id")
                            or not _active_preemption_matches_invocation(
                                preemption, request)))):
                return False
        if (actor == "production_chat_host_resource_governor"
                and value.get("schema_version") ==
                    CANCELLATION_ADMISSION_DECISION_WITNESS_SCHEMA_V2):
            if evidence_refs.get("active_inference_request_reference") != {
                    key: request.get(key) for key in (
                        "request_id", "request_digest", "correlation_id")}:
                return False
            if value.get("action_kind") == "local_model_inference_preemption":
                preemption = evidence_refs.get("active_inference_preemption")
                host_evidence = evidence_refs.get("host_resource_evidence")
                if (not isinstance(preemption, Mapping)
                        or set(preemption) != {
                            "schema_version", "preemption_kind", "workload_mode",
                            "serving_session_id", "model_identity_digest",
                            "observation_correlation_id", "host_report_id",
                            "host_report_digest", "pressure_labels", "observed_at",
                            "active_inference_request_reference"}
                        or not isinstance(host_evidence, Mapping)
                        or preemption.get("schema_version") !=
                            "sentientos.active_inference_preemption:v3"
                        or preemption.get("active_inference_request_reference")
                            != evidence_refs.get("active_inference_request_reference")
                        or not _active_preemption_matches_invocation(preemption, request)
                        or preemption.get("observation_correlation_id")
                            != host_evidence.get("observation_correlation_id")
                        or preemption.get("host_report_id") != host_evidence.get("report_id")
                        or preemption.get("host_report_digest")
                            != host_evidence.get("report_digest")
                        or preemption.get("observed_at") != host_evidence.get("observed_at")
                        or preemption.get("pressure_labels")
                            != host_evidence.get("pressure_labels")):
                    return False
        if (actor == "production_chat_resource_entitlement_governor"
                and value.get("schema_version") ==
                    CANCELLATION_ADMISSION_DECISION_WITNESS_SCHEMA_V2):
            preemption = evidence_refs.get("active_inference_preemption")
            entitlement = evidence_refs.get("resource_entitlement_evidence")
            if (not isinstance(preemption, Mapping)
                    or set(preemption) != {
                        "schema_version", "preemption_kind", "serving_session_id",
                        "model_identity_digest", "resource_entitlement_observation_id",
                        "resource_entitlement_observation_digest", "allocation_digest",
                        "active_inference_request_reference"}
                    or preemption.get("schema_version") !=
                        "sentientos.active_inference_preemption:v4"
                    or preemption.get("preemption_kind") !=
                        "resource_entitlement_invalidated"
                    or preemption.get("active_inference_request_reference") != {
                        key: request.get(key) for key in (
                            "request_id", "request_digest", "correlation_id")}
                    or not isinstance(entitlement, Mapping)
                    or entitlement.get("entitlement_status") != "invalidated"
                    or preemption.get("resource_entitlement_observation_id") !=
                        entitlement.get("observation_id")
                    or preemption.get("resource_entitlement_observation_digest") !=
                        entitlement.get("observation_digest")
                    or preemption.get("allocation_digest") !=
                        entitlement.get("allocation_digest")
                    or not _active_preemption_matches_invocation(preemption, request)):
                return False
        if (actor == "production_chat_game_performance_governor"
                and value.get("schema_version") ==
                    CANCELLATION_ADMISSION_DECISION_WITNESS_SCHEMA_V2):
            preemption = evidence_refs.get("active_inference_preemption")
            performance = evidence_refs.get("game_performance_evidence")
            if (not isinstance(preemption, Mapping)
                    or set(preemption) != {
                        "schema_version", "preemption_kind", "workload_mode",
                        "serving_session_id", "model_identity_digest",
                        "game_performance_message_id", "game_performance_payload_digest",
                        "game_performance_process_id_digest",
                        "game_performance_process_name_digest", "game_performance_source_id",
                        "game_performance_generation_id", "game_performance_sequence",
                        "game_performance_observed_at", "process_cpu_percent",
                        "active_inference_request_reference"}
                    or preemption.get("schema_version") !=
                        "sentientos.active_inference_preemption:v5"
                    or preemption.get("preemption_kind") != "game_process_cpu_pressure"
                    or preemption.get("workload_mode") != "normal"
                    or not isinstance(performance, Mapping)
                    or performance.get("status") != "current"
                    or any(preemption.get(field) != performance.get(source)
                        for field, source in (
                            ("game_performance_message_id", "message_id"),
                            ("game_performance_payload_digest", "payload_digest"),
                            ("game_performance_process_id_digest", "process_id_digest"),
                            ("game_performance_process_name_digest", "process_name_digest"),
                            ("game_performance_source_id", "source_id"),
                            ("game_performance_generation_id", "generation_id"),
                            ("game_performance_sequence", "sequence"),
                            ("game_performance_observed_at", "source_observed_at"),
                            ("process_cpu_percent", "process_cpu_percent")))
                    or not isinstance(preemption.get("process_cpu_percent"), (int, float))
                    or isinstance(preemption.get("process_cpu_percent"), bool)
                    or not math.isfinite(float(preemption["process_cpu_percent"]))
                    or float(preemption["process_cpu_percent"]) < 100.0
                    or preemption.get("active_inference_request_reference") != {
                        key: request.get(key) for key in (
                            "request_id", "request_digest", "correlation_id")}
                    or evidence_refs.get("active_inference_request_reference") != {
                        key: request.get(key) for key in (
                            "request_id", "request_digest", "correlation_id")}
                    or not _active_preemption_matches_invocation(preemption, request)):
                return False
        if (actor == "production_chat_game_resource_governor"
                and not any(isinstance(evidence_refs.get(key), Mapping)
                    and evidence_refs[key].get("status") == "current"
                    for key in ("game_workload_evidence", "game_performance_evidence",
                        "resource_observation_evidence"))):
            return False
        if (actor == "production_chat_workload_resource_governor"
                and not any(isinstance(evidence_refs.get(key), Mapping)
                    and evidence_refs[key].get("status") == "current"
                    for key in ("gaming_workload_profile_evidence",
                        "resource_observation_evidence"))):
            return False
        if actor == "production_chat_host_resource_governor":
            host_evidence = evidence_refs.get("host_resource_evidence")
            resource_evidence = evidence_refs.get("resource_observation_evidence")
            if not any(isinstance(item, Mapping)
                    and item.get("status") == "current"
                    for item in (host_evidence, resource_evidence)):
                return False
    if (value.get("authority_class") == AuthorityClass.LOCAL_MODEL_INFERENCE.value
            and value.get("action_kind") == "local_model_inference_preemption"
            and value.get("target_subsystem") == "governed_local_model_invocation"
            and value.get("actor") in {
                "production_chat_host_resource_governor",
                "production_chat_game_workload_governor",
                "production_chat_game_performance_governor",
                "production_chat_resource_entitlement_governor"}):
        if governor is None and not require_runtime_evidence:
            return True
        return (isinstance(governor, Mapping)
            and governor.get("allowed") is True
            and governor.get("reason") in {
                "allowed_host_resource_pressure_inference_preemption",
                "allowed_verified_game_workload_inference_preemption",
                "allowed_game_process_cpu_pressure_inference_preemption",
                "allowed_resource_entitlement_invalidation_inference_preemption"})
    release_scope_valid = (value.get("authority_class") ==
                AuthorityClass.LOCAL_MODEL_RESOURCE_RELEASE.value
            and value.get("action_kind") == "local_model_resource_release"
            and value.get("target_subsystem") == "production_chat"
            and value.get("actor") in {
                "production_chat_host_resource_governor",
                "production_chat_workload_resource_governor",
                "production_chat_game_resource_governor"})
    if not release_scope_valid:
        return False
    if require_runtime_evidence:
        return (isinstance(governor, Mapping)
            and governor.get("allowed") is True
            and governor.get("reason") == "model_resource_release_fail_safe")
    return True


def _cancellation_preemption_reference(decision: object, *,
        admission_reference: object, request: object) -> dict[str, Any] | None:
    if not isinstance(decision, Mapping):
        return None
    delegated = decision.get("delegated_outcomes")
    governor = delegated.get("runtime_governor") if isinstance(delegated, Mapping) else None
    evidence_refs = governor.get("evidence_refs") if isinstance(governor, Mapping) else None
    preemption = evidence_refs.get("active_inference_preemption") if isinstance(
        evidence_refs, Mapping) else None
    if (not isinstance(evidence_refs, Mapping) or not isinstance(request, Mapping)
            or not isinstance(admission_reference, str) or not admission_reference):
        return None
    request_reference = {key: request.get(key) for key in (
        "request_id", "request_digest", "correlation_id")}
    if not all(isinstance(value, str) and value for value in request_reference.values()):
        return None
    evidence_request_reference = evidence_refs.get(
        "active_inference_request_reference")
    if evidence_request_reference is not None and evidence_request_reference != request_reference:
        return None
    if isinstance(preemption, Mapping):
        if preemption.get("active_inference_request_reference") != request_reference:
            return None
        evidence_kind = "active_inference_preemption"
        evidence_digest = digest_payload(dict(preemption))
    else:
        # A v10 receipt claims that this admission's evidence caused this exact
        # invocation to be preempted. Generic current host/game evidence is not
        # enough to make that causal claim; require the governor's explicit
        # request binding before creating the stronger receipt reference.
        if evidence_refs.get("active_inference_request_reference") != request_reference:
            return None
        current_evidence = any(isinstance(evidence_refs.get(key), Mapping)
            and evidence_refs[key].get("status") == "current"
            for key in ("game_workload_evidence", "game_performance_evidence",
                "host_resource_evidence", "resource_observation_evidence"))
        if not current_evidence:
            return None
        evidence_kind = "runtime_governor_evidence_refs"
        evidence_digest = digest_payload(dict(evidence_refs))
    return {
        "schema_version": "sentientos.local_model_cancellation_preemption_ref:v1",
        "cancellation_admission_decision_ref": admission_reference,
        "active_inference_request_reference": request_reference,
        "preemption_evidence_kind": evidence_kind,
        "preemption_evidence_digest": evidence_digest,
    }


def _cancellation_admission_decision_witness(
        decision: ControlActionDecision) -> dict[str, Any]:
    # ControlActionDecision is the exact kernel-owned object, while its event
    # timestamp is minted by to_dict(). Keep the stable semantic decision facts
    # in the receipt and leave the event timestamp with the kernel's audit row.
    payload = decision.to_dict()
    delegated = decision.delegated_outcomes
    runtime_governor = (delegated.get("runtime_governor")
        if isinstance(delegated, Mapping) else None)
    evidence_refs = (runtime_governor.get("evidence_refs")
        if isinstance(runtime_governor, Mapping) else None)
    schema_version = (CANCELLATION_ADMISSION_DECISION_WITNESS_SCHEMA_V2
        if isinstance(evidence_refs, Mapping)
            and isinstance(evidence_refs.get("active_inference_request_reference"), Mapping)
        else CANCELLATION_ADMISSION_DECISION_WITNESS_SCHEMA)
    return {"schema_version": schema_version,
        **{key: value for key, value in payload.items() if key != "timestamp"}}
RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA_V1 = {
    "type": "object",
    "required": ["conclusion", "lesson_candidate"],
    "additionalProperties": False,
    "properties": {
        "conclusion": {"type": "string", "minLength": 1, "maxLength": 2500},
        "lesson_candidate": {
            "anyOf": [
                {"type": "null"},
                {"type": "object", "additionalProperties": False,
                 "required": ["statement", "scope", "applicability", "uncertainty",
                              "uncertainty_rationale", "evidence_dependencies",
                              "possible_contradiction_ids"],
                 "properties": {
                    "statement": {"type": "string", "minLength": 1, "maxLength": 1200},
                    "scope": {"type": "string", "minLength": 1, "maxLength": 400},
                    "applicability": {"type": "string", "minLength": 1, "maxLength": 500},
                    "uncertainty": {"type": "string", "enum": ["low", "medium", "high", "unknown"]},
                    "uncertainty_rationale": {"type": "string", "minLength": 1, "maxLength": 500},
                    "evidence_dependencies": {"type": "array", "minItems": 1, "maxItems": 8,
                        "uniqueItems": True, "items": {"type": "string", "minLength": 1, "maxLength": 256}},
                    "possible_contradiction_ids": {"type": "array", "maxItems": 8,
                        "uniqueItems": True, "items": {"type": "string", "minLength": 1, "maxLength": 256}},
                 }},
            ],
        },
    },
}
RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA_SPLIT_V1 = {
    "type": "object",
    "required": ["conclusion", "lesson_candidate"],
    "additionalProperties": False,
    "properties": {
        "conclusion": {"type": "string", "minLength": 1, "maxLength": 2500},
        "lesson_candidate": {
            "anyOf": [
                {"type": "null"},
                {"type": "object", "additionalProperties": False,
                 "required": ["descriptive_observation",
                              "prescriptive_candidate", "scope",
                              "applicability", "uncertainty",
                              "uncertainty_rationale",
                              "descriptive_evidence_dependencies",
                              "prescriptive_evidence_dependencies",
                              "possible_contradiction_ids"],
                 "properties": {
                    "descriptive_observation": {"type": "string",
                        "minLength": 1, "maxLength": 1200},
                    "prescriptive_candidate": {"type": "string",
                        "minLength": 1, "maxLength": 600},
                    "scope": {"type": "string", "minLength": 1, "maxLength": 400},
                    "applicability": {"type": "string", "minLength": 1, "maxLength": 500},
                    "uncertainty": {"type": "string", "enum": ["low", "medium", "high", "unknown"]},
                    "uncertainty_rationale": {"type": "string", "minLength": 1, "maxLength": 500},
                    "descriptive_evidence_dependencies": {"type": "array", "minItems": 1, "maxItems": 8,
                        "uniqueItems": True, "items": {"type": "string", "minLength": 1, "maxLength": 256}},
                    "prescriptive_evidence_dependencies": {"type": "array", "minItems": 1, "maxItems": 8,
                        "uniqueItems": True, "items": {"type": "string", "minLength": 1, "maxLength": 256}},
                    "possible_contradiction_ids": {"type": "array", "maxItems": 8,
                        "uniqueItems": True, "items": {"type": "string", "minLength": 1, "maxLength": 256}},
                 }},
            ],
        },
    },
}
RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA_SPLIT_V2 = deepcopy(
    RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA_SPLIT_V1)
_lesson_schema_properties = cast(dict[str, Any],
    RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA_SPLIT_V2["properties"])
_lesson_candidate_schema = cast(dict[str, Any],
    _lesson_schema_properties["lesson_candidate"])
_lesson_candidate_any_of = cast(list[dict[str, Any]],
    _lesson_candidate_schema["anyOf"])
_lesson_candidate_properties = cast(dict[str, Any],
    _lesson_candidate_any_of[1]["properties"])
_lesson_candidate_properties["prescriptive_candidate"] = {
    "anyOf": [
        {"type": "string", "minLength": 1, "maxLength": 600},
        {"type": "null"},
    ]}
cast(dict[str, Any], _lesson_candidate_properties[
    "prescriptive_evidence_dependencies"])["minItems"] = 0
RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA = RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA_SPLIT_V2
RESIDENT_COMPANION_INTERACTION_OUTPUT_SCHEMA = {
    "type": "object",
    "required": ["disposition", "response", "evidence_ids", "history_record_ids",
        "memory_record_ids", "self_model_claim_ids"],
    "additionalProperties": False,
    "properties": {
        "disposition": {"type": "string", "enum": ["answer", "ask", "abstain"]},
        "response": {"type": "string", "minLength": 1, "maxLength": 1600},
        "evidence_ids": {"type": "array", "maxItems": 32, "uniqueItems": True,
            "items": {"type": "string", "minLength": 1, "maxLength": 256}},
        "history_record_ids": {"type": "array", "maxItems": 16, "uniqueItems": True,
            "items": {"type": "string", "pattern": "^devrec-[0-9a-f]{24}$"}},
        "memory_record_ids": {"type": "array", "maxItems": 4, "uniqueItems": True,
            "items": {"type": "string", "pattern": "^memory-[0-9a-f]{24}$"}},
        "self_model_claim_ids": {"type": "array", "maxItems": 32, "uniqueItems": True,
            "items": {"type": "string", "minLength": 1, "maxLength": 256}},
    },
}
RESIDENT_COMPANION_SESSION_INTERACTION_OUTPUT_SCHEMA = {
    **RESIDENT_COMPANION_INTERACTION_OUTPUT_SCHEMA,
    "required": [*cast(list[str],
        RESIDENT_COMPANION_INTERACTION_OUTPUT_SCHEMA["required"]),
        "conversation_turn_ids"],
    "properties": {
        **cast(dict[str, dict[str, object]],
            RESIDENT_COMPANION_INTERACTION_OUTPUT_SCHEMA["properties"]),
        "conversation_turn_ids": {"type": "array", "maxItems": 16,
            "uniqueItems": True,
            "items": {"type": "string", "pattern": "^turn-[0-9a-f]{24}$"}},
    },
}
RESIDENT_COMPANION_HISTORICAL_INTERACTION_OUTPUT_SCHEMA = {
    **RESIDENT_COMPANION_INTERACTION_OUTPUT_SCHEMA,
    "required": [*cast(list[str], RESIDENT_COMPANION_INTERACTION_OUTPUT_SCHEMA["required"]),
        "historical_conversation_citations"],
    "properties": {
        **cast(dict[str, dict[str, object]], RESIDENT_COMPANION_INTERACTION_OUTPUT_SCHEMA["properties"]),
        "historical_conversation_citations": {"type": "array", "maxItems": 16,
            "uniqueItems": True, "items": {"type": "object", "required": ["turn_id", "text_digest"],
                "additionalProperties": False, "properties": {
                    "turn_id": {"type": "string", "pattern": "^turn-[0-9a-f]{24}$"},
                    "text_digest": {"type": "string", "pattern": "^[0-9a-f]{64}$"}}}},
    },
}
RESIDENT_COMPANION_SESSION_HISTORICAL_INTERACTION_OUTPUT_SCHEMA = {
    **RESIDENT_COMPANION_HISTORICAL_INTERACTION_OUTPUT_SCHEMA,
    "required": [*cast(list[str], RESIDENT_COMPANION_HISTORICAL_INTERACTION_OUTPUT_SCHEMA["required"]),
        "conversation_turn_ids"],
    "properties": {
        **cast(dict[str, dict[str, object]], RESIDENT_COMPANION_HISTORICAL_INTERACTION_OUTPUT_SCHEMA["properties"]),
        "conversation_turn_ids": cast(dict[str, dict[str, object]],
            RESIDENT_COMPANION_SESSION_INTERACTION_OUTPUT_SCHEMA["properties"])[
                "conversation_turn_ids"],
    },
}
# Keep decoding controls identical in all history-intervention conditions.
RESIDENT_COMPANION_HISTORY_INTERVENTION_OUTPUT_SCHEMA = (
    RESIDENT_COMPANION_INTERACTION_OUTPUT_SCHEMA)
# Keep decoding controls identical in all history-intervention conditions. Withheld
# citations are rejected after inference against the empty retrieved-record allowlist.
RESIDENT_COMPANION_HISTORY_WITHHELD_OUTPUT_SCHEMA = (
    RESIDENT_COMPANION_HISTORY_INTERVENTION_OUTPUT_SCHEMA)

# Objective history interventions use one closed JSON shape for both single
# probes and suites.  The deterministic scorer still binds the exact probe
# count and rejects non-canonical or incomplete answers; this schema only
# constrains generation to the appropriate answer container.
RESIDENT_OBJECTIVE_TASK_ANSWER_OUTPUT_SCHEMA = {
    "type": "object",
    "oneOf": [
        {"required": ["answer"]},
        {"required": ["answers"]},
    ],
    "additionalProperties": False,
    "properties": {
        "answer": {"type": "integer"},
        "answers": {"type": "array", "minItems": 2, "maxItems": 16,
            "items": {"type": "integer"}},
    },
}
RESIDENT_OBJECTIVE_TASK_SINGLE_ANSWER_OUTPUT_SCHEMA = {
    "type": "object",
    "required": ["answer"],
    "additionalProperties": False,
    "properties": {"answer": {"type": "integer"}},
}


def resident_objective_task_answer_output_schema(*, task_shape: str,
        probe_count: int | None = None, allow_abstention: bool = False,
        include_confidence: bool = False,
        include_inferred_relation: bool = False,
        response_contract_version: int | None = None) -> dict[str, Any] | None:
    """Return a closed JSON schema bound to one objective answer contract."""
    if (type(allow_abstention) is not bool or type(include_confidence) is not bool
            or type(include_inferred_relation) is not bool
            or (include_confidence and not allow_abstention)):
        return None
    if response_contract_version == 3:
        if (task_shape != "suite" or type(probe_count) is not int
                or not 2 <= probe_count <= 16 or not allow_abstention
                or not include_confidence or not include_inferred_relation):
            return None
        response_item = {"anyOf": [
            {"type": "object", "required": ["answer", "confidence_basis_points"],
                "additionalProperties": False, "properties": {
                    "answer": {"type": "integer"},
                    "confidence_basis_points": {"type": "integer",
                        "minimum": 0, "maximum": 10000}}},
            {"type": "object", "required": ["answer", "confidence_basis_points"],
                "additionalProperties": False, "properties": {
                    "answer": {"type": "null"},
                    "confidence_basis_points": {"type": "null"}}},
        ]}
        relation = {"anyOf": [
            {"type": "null"},
            {"type": "object", "required": ["multiplier", "offset"],
                "additionalProperties": False, "properties": {
                    "multiplier": {"type": "integer", "minimum": -1_000_000,
                        "maximum": 1_000_000},
                    "offset": {"type": "integer", "minimum": -1_000_000,
                        "maximum": 1_000_000}}},
        ]}
        return {"type": "object", "required": ["responses", "inferred_relation"],
            "additionalProperties": False, "properties": {
                "responses": {"type": "array", "minItems": probe_count,
                    "maxItems": probe_count, "items": response_item},
                "inferred_relation": relation}}
    if response_contract_version == 4:
        if (task_shape != "suite" or type(probe_count) is not int
                or not 2 <= probe_count <= 16 or not allow_abstention
                or not include_confidence or not include_inferred_relation):
            return None
        relation = {"anyOf": [
            {"type": "null"},
            {"type": "object", "required": ["multiplier", "offset"],
                "additionalProperties": False, "properties": {
                    "multiplier": {"type": "integer", "minimum": -1_000_000,
                        "maximum": 1_000_000},
                    "offset": {"type": "integer", "minimum": -1_000_000,
                        "maximum": 1_000_000}}},
        ]}
        vector = {"type": "array", "minItems": probe_count,
            "maxItems": probe_count, "items": {"anyOf": [
                {"type": "integer"}, {"type": "null"}]}}
        return {"type": "object", "required": [
                "candidate_applicability", "applicability_reason_code",
                "candidate_conditional_predictions", "final_answers",
                "confidence_basis_points", "inferred_relation"],
            "additionalProperties": False, "properties": {
                "candidate_applicability": {"type": "string", "enum": [
                    "apply", "reject", "uncertain", "none"]},
                "applicability_reason_code": {"type": "string", "enum": [
                    "matching_context", "context_conflict",
                    "insufficient_context", "candidate_absent", "other"]},
                "candidate_conditional_predictions": vector,
                "final_answers": vector,
                "confidence_basis_points": {"type": "array",
                    "minItems": probe_count, "maxItems": probe_count,
                    "items": {"anyOf": [
                        {"type": "integer", "minimum": 0, "maximum": 10000},
                        {"type": "null"}]}},
                "inferred_relation": relation}}
    if (response_contract_version is not None
            and (type(response_contract_version) is not int
                or response_contract_version not in (1, 2))):
        return None
    if task_shape == "single" and probe_count == 1:
        if allow_abstention or include_confidence or include_inferred_relation:
            return None
        return dict(RESIDENT_OBJECTIVE_TASK_SINGLE_ANSWER_OUTPUT_SCHEMA)
    if task_shape == "suite" and type(probe_count) is int and 2 <= probe_count <= 16:
        items: dict[str, Any] = ({"anyOf": [{"type": "integer"},
            {"type": "null"}]} if allow_abstention else {"type": "integer"})
        properties: dict[str, Any] = {"answers": {"type": "array",
            "minItems": probe_count, "maxItems": probe_count,
            "items": items}}
        required = ["answers"]
        if include_confidence:
            properties["confidence_basis_points"] = {"type": "array",
                "minItems": probe_count, "maxItems": probe_count,
                "items": {"anyOf": [
                    {"type": "integer", "minimum": 0, "maximum": 10000},
                    {"type": "null"}]}}
            required.append("confidence_basis_points")
        if include_inferred_relation:
            properties["inferred_relation"] = {"anyOf": [
                {"type": "null"},
                {"type": "object", "required": ["multiplier", "offset"],
                    "additionalProperties": False,
                    "properties": {
                        "multiplier": {"type": "integer",
                            "minimum": -1_000_000, "maximum": 1_000_000},
                        "offset": {"type": "integer",
                            "minimum": -1_000_000, "maximum": 1_000_000},
                    }},
            ]}
            required.append("inferred_relation")
        return {"type": "object", "required": required,
            "additionalProperties": False, "properties": properties}
    return None


def companion_schema_with_epistemic_citations(
        schema: Mapping[str, Any]) -> dict[str, Any]:
    """Require state citations only when a semantic epistemic projection is delivered."""
    result = dict(schema)
    result["properties"] = dict(schema.get("properties", {}))
    result["properties"]["epistemic_state_ids"] = {
        "type": "array", "maxItems": 16, "uniqueItems": True,
        "items": {"type": "string", "minLength": 1, "maxLength": 256}}
    required = list(schema.get("required", ()))
    if "epistemic_state_ids" not in required:
        required.append("epistemic_state_ids")
    result["required"] = required
    return result


def companion_intervention_citation_schema(context: Mapping[str, Any]) -> dict[str, Any]:
    """Constrain citations visible in the shared context of a companion trial.

    Keep history IDs pattern-only. An enum of protocol IDs would give the
    decoder those identities even in a trial where retrieval withheld them.
    """
    if (not isinstance(context, Mapping) or context.get("companion_response_contract")
            != "sentientos.companion_history_intervention_decision:v2"):
        raise ValueError("companion_intervention_contract_invalid")
    current = context.get("current_evidence")
    if not isinstance(current, Mapping):
        raise ValueError("companion_intervention_current_evidence_invalid")
    ids_by_field = {
        "evidence_ids": current.get("fact_ids"),
        "memory_record_ids": context.get("canonical_user_memory_citation_allowlist"),
        "self_model_claim_ids": context.get("self_model_citation_allowlist"),
    }
    schema = deepcopy(RESIDENT_COMPANION_HISTORY_INTERVENTION_OUTPUT_SCHEMA)
    prior = context.get("prior_epistemic_state")
    if prior is not None:
        packets = prior.get("semantic_packets") if isinstance(prior, Mapping) else None
        if not isinstance(packets, list):
            raise ValueError("companion_intervention_epistemic_packets_invalid")
        if packets:
            state_ids = []
            for packet in packets:
                state = packet.get("state") if isinstance(packet, Mapping) else None
                if not isinstance(state, Mapping):
                    raise ValueError("companion_intervention_epistemic_packets_invalid")
                state_ids.append(state.get("state_id"))
            schema = companion_schema_with_epistemic_citations(schema)
            ids_by_field["epistemic_state_ids"] = state_ids
    for field, ids in ids_by_field.items():
        if (not isinstance(ids, list)
                or any(not isinstance(item, str) or not item for item in ids)
                or len(set(ids)) != len(ids)):
            raise ValueError("companion_intervention_citation_ids_invalid")
        schema_properties = cast(dict[str, Any], schema["properties"])
        array = schema_properties[field]
        array["maxItems"] = min(array["maxItems"], len(ids))
        if ids:
            array["items"]["enum"] = sorted(ids)
    return schema


def _matches_companion_intervention_prompt(schema: Mapping[str, Any], prompt: str) -> bool:
    try:
        expected = companion_intervention_citation_schema(json.loads(prompt))
        return digest_payload(dict(schema)) == digest_payload(expected)
    except (TypeError, ValueError, RecursionError):
        return False


def companion_history_output_schema(condition_id: Any) -> Mapping[str, Any]:
    return RESIDENT_COMPANION_HISTORY_INTERVENTION_OUTPUT_SCHEMA
RESIDENT_EPISTEMIC_REVISION_OUTPUT_SCHEMA = {
    "type": "object", "required": ["conclusion", "reason_code", "evidence_ids"],
    "additionalProperties": False,
    "properties": {
        "conclusion": {"type": "string", "enum": ["unknown", "suspended",
            "provisionally_supported", "supported", "contested",
            "provisionally_contradicted", "contradicted", "superseded"]},
        "reason_code": {"type": "string", "minLength": 1, "maxLength": 128},
        "evidence_ids": {"type": "array", "maxItems": 256, "uniqueItems": True,
            "items": {"type": "string", "minLength": 1, "maxLength": 256}},
    },
}

def _digest_text(payload: Any) -> str:
    value: str = digest_payload(payload)
    return value


def _verified_model_execution_profile(
    model: Any, record: LocalModelAuthorityRecord | None,
) -> dict[str, Any] | None:
    """Describe accelerator use from a verified active local model identity."""
    if record is None or record.engine not in {"llama_cpp", "transformers"}:
        return None
    try:
        from .config import ModelConfig
        from .local_model import ActiveModelIdentity, LocalModel, candidate_configuration_digest

        if type(model) is not LocalModel:
            return None
        identity = getattr(model, "active_identity", None)
        if (type(identity) is not ActiveModelIdentity or identity.fallback
                or identity.engine != record.engine or identity.posture != "production"
                or identity.configuration_digest != record.configuration_digest):
            return None

        def profile(route: str, layers: int | None = None) -> dict[str, Any]:
            return {
                "schema_version": "sentientos.model_execution_profile:v1",
                "engine": identity.engine,
                "accelerator_route": route,
                "gpu_layers": layers,
                "configuration_digest": identity.configuration_digest,
            }

        config = getattr(model, "config", None)
        if (type(config) is not ModelConfig
                or type(identity.candidate_index) is not int
                or not isinstance(getattr(config, "candidates", None), list)
                or not 0 <= identity.candidate_index < len(config.candidates)):
            return profile("unknown")
        candidate = config.candidates[identity.candidate_index]
        engine = candidate.engine or config.default_engine
        if engine == "auto":
            engine = LocalModel._guess_engine(candidate)
        try:
            configuration_matches = (
                str(engine).lower() == identity.engine
                and candidate_configuration_digest(candidate, config, identity.engine)
                    == identity.configuration_digest)
        except (AttributeError, TypeError, ValueError):
            configuration_matches = False
        if not configuration_matches:
            return profile("unknown")
        layers: int | None = None
        accelerator_route = "unknown"
        if identity.engine == "llama_cpp":
            layers_value = candidate.options.get("gpu_layers", 0)
            if layers_value is None:
                layers_value = 0
            if type(layers_value) is int and 0 <= layers_value <= 256:
                layers = layers_value
                accelerator_route = "gpu" if layers > 0 else "cpu"
        elif identity.engine == "transformers":
            backend_model = getattr(getattr(model, "backend", None), "_model", None)
            try:
                device_map = getattr(backend_model, "hf_device_map", None)
            except Exception:
                device_map = None
            if isinstance(device_map, Mapping) and device_map:
                routes: list[str] = []
                for device in device_map.values():
                    if type(device) is int:
                        routes.append("gpu")
                    elif isinstance(device, str) and device.casefold().startswith(("cuda", "gpu")):
                        routes.append("gpu")
                    elif isinstance(device, str) and device.casefold() in {"cpu", "disk"}:
                        routes.append("cpu")
                    else:
                        try:
                            device_type = getattr(device, "type", None)
                        except Exception:
                            device_type = None
                        routes.append("gpu" if device_type == "cuda" else
                                      "cpu" if device_type == "cpu" else "unknown")
                accelerator_route = ("gpu" if "gpu" in routes else
                                     "unknown" if "unknown" in routes else "cpu")
            else:
                try:
                    device = getattr(backend_model, "device", None)
                    device_type = getattr(device, "type", None)
                except Exception:
                    device_type = None
                if device_type == "cuda":
                    accelerator_route = "gpu"
                elif device_type == "cpu":
                    accelerator_route = "cpu"
        return profile(accelerator_route, layers)
    except (AttributeError, IndexError, TypeError, ValueError):
        return None

@dataclass(frozen=True)
class LocalModelInvocationBudget:
    max_input_chars: int = 8000
    max_output_chars: int = 4000
    max_new_tokens: int = 512
    timeout_seconds: float = 30.0
    max_calls_per_correlation: int = 1

    def to_dict(self) -> dict[str, Any]: return dict(self.__dict__)

@dataclass(frozen=True)
class LocalModelInvocationRequest:
    purpose: str
    prompt: str
    model_id: str
    authority_map_digest: str
    model_artifact_digest: str | None
    caller: str
    lifecycle_phase: str
    correlation_id: str
    expected_output_format: str = "text"
    budget: LocalModelInvocationBudget = field(default_factory=LocalModelInvocationBudget)
    upstream_evidence: Mapping[str, Any] = field(default_factory=dict)
    linkage: Mapping[str, Any] = field(default_factory=dict)
    active_model_identity: Mapping[str, Any] = field(default_factory=dict)
    structured_output_schema: Mapping[str, Any] | None = None
    authority_map_policy_digest: str | None = None

    def semantic_payload(self) -> dict[str, Any]:
        payload = {"purpose": self.purpose, "prompt_digest": digest_payload({"prompt": self.prompt}), "prompt_size": len(self.prompt.encode("utf-8")), "model_id": self.model_id, "authority_map_digest": self.authority_map_digest, "model_artifact_digest": self.model_artifact_digest, "active_model_identity": dict(self.active_model_identity), "caller": self.caller, "lifecycle_phase": self.lifecycle_phase, "correlation_id": self.correlation_id, "expected_output_format": self.expected_output_format, "structured_output_schema": dict(self.structured_output_schema) if self.structured_output_schema is not None else None, "budget": self.budget.to_dict(), "upstream_evidence": dict(self.upstream_evidence), "linkage": dict(self.linkage), "allowed_effects": {"local_model_inference": True}, "forbidden_effects": dict(FORBIDDEN_EFFECTS)}
        if self.authority_map_policy_digest is not None:
            payload["authority_map_policy_digest"] = self.authority_map_policy_digest
        return payload

    @property
    def request_digest(self) -> str: return _digest_text(self.semantic_payload())
    @property
    def request_id(self) -> str: return "lmreq-" + self.request_digest[:24]

    def to_receipt_request_dict(self) -> dict[str, Any]:
        p = self.semantic_payload(); p.update({"request_id": self.request_id, "request_digest": self.request_digest, "raw_prompt_stored": False, "ephemeral_prompt_handling": "raw prompt used only for immediate local backend call"}); return p

@dataclass(frozen=True)
class LocalModelInvocationDecision:
    admitted: bool
    status: str
    reason_codes: tuple[str, ...]
    admission_decision_ref: str | None
    control_plane: Mapping[str, Any]


class GovernedLocalModelResourceCustodyLease:
    """Keep production resource custody live for complete governed calls."""

    __slots__ = ("_condition", "_active", "_closed")

    def __init__(self) -> None:
        self._condition = threading.Condition()
        self._active = 0
        self._closed = False

    def acquire(self) -> None:
        with self._condition:
            if self._closed:
                raise GovernedLocalModelResourceError(
                    "resource_context_owner_closed")
            self._active += 1

    def release(self) -> None:
        with self._condition:
            if self._active <= 0:
                raise RuntimeError("resource_custody_lease_not_acquired")
            self._active -= 1
            if self._active == 0:
                self._condition.notify_all()

    def close(self) -> None:
        self.stop_accepting()
        self.wait_for_drain()

    def stop_accepting(self) -> None:
        with self._condition:
            self._closed = True

    def wait_for_drain(self) -> None:
        with self._condition:
            while self._active:
                self._condition.wait()


@dataclass(frozen=True, slots=True)
class GovernedLocalModelResourceInvocationContext:
    """Trusted, process-local inputs for an explicitly resource-backed call.

    This type intentionally has no mapping/JSON constructor: request data cannot
    manufacture allocator custody or verified principal evidence.
    """

    allocator: GovernedLocalModelResourceAllocator
    allocation: GovernedLocalModelResourceAllocation
    principal: CausalResourcePrincipal
    authenticated: AuthenticatedRootPrincipalEvidence
    current: CurrentAuthenticatedRootPrincipalEvidence
    policy: GovernedLocalModelResourcePolicy
    durable_attempt_nonce: str
    clock: Callable[[], str]
    custody_lease: GovernedLocalModelResourceCustodyLease | None = None

@dataclass(frozen=True)
class LocalModelInvocationReceipt:
    request: Mapping[str, Any]
    status: str
    reason_codes: tuple[str, ...]
    output_text: str | None
    output_digest: str | None
    output_size_bytes: int
    generation_config: Mapping[str, Any]
    admission_decision_ref: str | None
    purpose: str
    latency_ms: int
    output_truncated: bool
    fallback_occurred: bool
    effects: Mapping[str, bool]
    observed_at: str
    resource_allocation_digest: str | None = None
    resource_attempt_id: str | None = None
    resource_consumption_receipt_digests: tuple[str, ...] = ()
    resource_linkage_digest: str | None = None
    schema_version: str = INVOCATION_RECEIPT_SCHEMA
    backend_completion: Mapping[str, Any] | None = None
    cancellation_admission_decision_ref: str | None = None
    cancellation_resource_observation: Mapping[str, Any] | None = None
    cancellation_admission_decision: Mapping[str, Any] | None = None
    cancellation_admission_record: Mapping[str, Any] | None = None
    admission_decision_record: Mapping[str, Any] | None = None
    cancellation_preemption_ref: Mapping[str, Any] | None = None

    def semantic_payload(self) -> dict[str, Any]:
        payload = {"schema_version": self.schema_version, "request": dict(self.request),
            "status": self.status, "reason_codes": list(self.reason_codes),
            "output_digest": self.output_digest, "output_size_bytes": self.output_size_bytes,
            "generation_config": dict(self.generation_config),
            "admission_decision_ref": self.admission_decision_ref, "purpose": self.purpose,
            "output_truncated": self.output_truncated, "fallback_occurred": self.fallback_occurred,
            "effects": dict(self.effects), "observed_at": self.observed_at}
        if self.schema_version == INVOCATION_RECEIPT_SCHEMA_V3:
            payload["backend_completion"] = (dict(self.backend_completion)
                if self.backend_completion is not None else None)
        if self.schema_version in {INVOCATION_RECEIPT_SCHEMA_V4,
                INVOCATION_RECEIPT_SCHEMA_V5, INVOCATION_RECEIPT_SCHEMA_V6,
                INVOCATION_RECEIPT_SCHEMA_V7, INVOCATION_RECEIPT_SCHEMA_V8,
                INVOCATION_RECEIPT_SCHEMA_V9, INVOCATION_RECEIPT_SCHEMA_V10}:
            payload["backend_completion"] = (dict(self.backend_completion)
                if self.backend_completion is not None else None)
            payload["cancellation_admission_decision_ref"] = self.cancellation_admission_decision_ref
        if self.schema_version in {INVOCATION_RECEIPT_SCHEMA_V5,
                INVOCATION_RECEIPT_SCHEMA_V6, INVOCATION_RECEIPT_SCHEMA_V7,
                INVOCATION_RECEIPT_SCHEMA_V8, INVOCATION_RECEIPT_SCHEMA_V9,
                INVOCATION_RECEIPT_SCHEMA_V10}:
            payload["cancellation_resource_observation"] = (
                dict(self.cancellation_resource_observation)
                if self.cancellation_resource_observation is not None else None)
        if self.schema_version in {INVOCATION_RECEIPT_SCHEMA_V6,
                INVOCATION_RECEIPT_SCHEMA_V7, INVOCATION_RECEIPT_SCHEMA_V8,
                INVOCATION_RECEIPT_SCHEMA_V9, INVOCATION_RECEIPT_SCHEMA_V10}:
            payload["cancellation_admission_decision"] = (
                dict(self.cancellation_admission_decision)
                if self.cancellation_admission_decision is not None else None)
        if self.schema_version in {INVOCATION_RECEIPT_SCHEMA_V7,
                INVOCATION_RECEIPT_SCHEMA_V8, INVOCATION_RECEIPT_SCHEMA_V9,
                INVOCATION_RECEIPT_SCHEMA_V10}:
            payload["cancellation_admission_record"] = (
                dict(self.cancellation_admission_record)
                if self.cancellation_admission_record is not None else None)
        if self.schema_version in {INVOCATION_RECEIPT_SCHEMA_V8,
                INVOCATION_RECEIPT_SCHEMA_V9, INVOCATION_RECEIPT_SCHEMA_V10}:
            payload["admission_decision_record"] = (
                dict(self.admission_decision_record)
                if self.admission_decision_record is not None else None)
        if self.schema_version == INVOCATION_RECEIPT_SCHEMA_V10:
            payload["cancellation_preemption_ref"] = (
                dict(self.cancellation_preemption_ref)
                if self.cancellation_preemption_ref is not None else None)
        return payload

    @property
    def receipt_digest(self) -> str: return _digest_text(self.semantic_payload())
    @property
    def receipt_id(self) -> str: return "lmrec-" + self.receipt_digest[:24]
    def to_dict(self, *, include_output: bool = False) -> dict[str, Any]:
        p = self.semantic_payload(); p.update({"receipt_id": self.receipt_id, "receipt_digest": self.receipt_digest, "latency_ms": self.latency_ms,
            "resource_allocation_digest": self.resource_allocation_digest,
            "resource_attempt_id": self.resource_attempt_id,
            "resource_consumption_receipt_digests": list(self.resource_consumption_receipt_digests)})
        if self.resource_linkage_digest is not None:
            p["resource_linkage_digest"] = self.resource_linkage_digest
        if include_output and self.output_text is not None: p["output_text"] = self.output_text
        return p


@dataclass(frozen=True)
class LocalModelResidencyReleaseReceipt:
    correlation_id: str
    model_identity_digest: str
    reason_code: str
    status: str
    reason_codes: tuple[str, ...]
    admission_decision_ref: str
    backend_result: Mapping[str, Any] | None
    observed_at: str

    def semantic_payload(self) -> dict[str, Any]:
        return {"schema_version": "sentientos.local_model_residency_release:v1",
            "correlation_id": self.correlation_id,
            "model_identity_digest": self.model_identity_digest,
            "reason_code": self.reason_code, "status": self.status,
            "reason_codes": list(self.reason_codes),
            "admission_decision_ref": self.admission_decision_ref,
            "backend_result": (dict(self.backend_result)
                if self.backend_result is not None else None),
            "observed_at": self.observed_at}

    @property
    def receipt_digest(self) -> str:
        return digest_payload(self.semantic_payload())

    def to_dict(self) -> dict[str, Any]:
        payload = self.semantic_payload()
        payload["receipt_digest"] = self.receipt_digest
        return payload


@dataclass(frozen=True)
class LocalModelResidencyPreloadReceipt:
    correlation_id: str
    model_identity_digest: str
    status: str
    reason_codes: tuple[str, ...]
    admission_decision_ref: str | None
    keep_alive: str
    workload_evidence: Mapping[str, Any]
    resource_evidence: Mapping[str, Any]
    backend_result: Mapping[str, Any] | None
    observed_at: str

    def semantic_payload(self) -> dict[str, Any]:
        return {"schema_version": "sentientos.local_model_residency_preload:v1",
            "correlation_id": self.correlation_id,
            "model_identity_digest": self.model_identity_digest,
            "status": self.status, "reason_codes": list(self.reason_codes),
            "admission_decision_ref": self.admission_decision_ref,
            "keep_alive": self.keep_alive,
            "workload_evidence": dict(self.workload_evidence),
            "resource_evidence": dict(self.resource_evidence),
            "backend_result": (dict(self.backend_result)
                if self.backend_result is not None else None),
            "observed_at": self.observed_at}

    @property
    def receipt_digest(self) -> str:
        return digest_payload(self.semantic_payload())

    def to_dict(self) -> dict[str, Any]:
        payload = self.semantic_payload()
        payload["receipt_digest"] = self.receipt_digest
        return payload


def _known_aware_timestamp(value: object) -> datetime | None:
    """Parse only bounded ISO timestamps that identify a definite instant."""
    if (not isinstance(value, str) or not value or len(value) > 128
            or value.endswith("-00:00")):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (OverflowError, OSError, TypeError, ValueError):
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed


def validate_receipt(payload: Mapping[str, Any]) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    request_payload = payload.get("request")
    if (isinstance(request_payload, Mapping)
            and "authority_map_policy_digest" in request_payload
            and (not isinstance(request_payload.get(
                    "authority_map_policy_digest"), str)
                or len(request_payload["authority_map_policy_digest"]) != 64
                or any(character not in "0123456789abcdef"
                    for character in request_payload[
                        "authority_map_policy_digest"]))):
        reasons.append("authority_map_policy_digest_invalid")
    schema = payload.get("schema_version")
    legacy_semantic_keys = ["request", "status", "reason_codes", "output_digest",
        "output_size_bytes", "generation_config", "admission_decision_ref", "purpose",
        "output_truncated", "fallback_occurred", "effects"]
    if "schema_version" not in payload:
        # Historical v1 receipts intentionally omit schema_version and bind
        # exactly the pre-v2 field set. An explicit null is not legacy.
        semantic = {key: payload.get(key) for key in legacy_semantic_keys}
    elif schema in {INVOCATION_RECEIPT_SCHEMA, INVOCATION_RECEIPT_SCHEMA_V3,
                    INVOCATION_RECEIPT_SCHEMA_V4, INVOCATION_RECEIPT_SCHEMA_V5,
                    INVOCATION_RECEIPT_SCHEMA_V6, INVOCATION_RECEIPT_SCHEMA_V7,
                    INVOCATION_RECEIPT_SCHEMA_V8, INVOCATION_RECEIPT_SCHEMA_V9,
                    INVOCATION_RECEIPT_SCHEMA_V10}:
        semantic = {key: payload.get(key) for key in (
            "schema_version", *legacy_semantic_keys, "observed_at")}
        if schema in {INVOCATION_RECEIPT_SCHEMA_V3, INVOCATION_RECEIPT_SCHEMA_V4,
                INVOCATION_RECEIPT_SCHEMA_V5, INVOCATION_RECEIPT_SCHEMA_V6,
                INVOCATION_RECEIPT_SCHEMA_V7, INVOCATION_RECEIPT_SCHEMA_V8,
                INVOCATION_RECEIPT_SCHEMA_V9, INVOCATION_RECEIPT_SCHEMA_V10}:
            semantic["backend_completion"] = payload.get("backend_completion")
            completion = payload.get("backend_completion")
            if (completion is None and schema in {INVOCATION_RECEIPT_SCHEMA_V4,
                    INVOCATION_RECEIPT_SCHEMA_V5, INVOCATION_RECEIPT_SCHEMA_V6,
                    INVOCATION_RECEIPT_SCHEMA_V7, INVOCATION_RECEIPT_SCHEMA_V8,
                    INVOCATION_RECEIPT_SCHEMA_V9, INVOCATION_RECEIPT_SCHEMA_V10}):
                pass
            elif not validate_backend_completion_observation(completion):
                reasons.append("backend_completion_observation_invalid")
            elif (isinstance(completion, Mapping)
                    and completion.get("schema_version") ==
                        LLAMA_COMPLETION_OBSERVATION_SCHEMA_V3):
                thread_control = completion.get("backend_thread_limit_control")
                request_value = payload.get("request")
                request_linkage = (request_value.get("linkage")
                    if isinstance(request_value, Mapping) else None)
                expected_thread_limit = (request_linkage.get("max_backend_threads")
                    if isinstance(request_linkage, Mapping) else None)
                generation_config = payload.get("generation_config")
                actual_parameters = (generation_config.get("actual_generation_parameters")
                    if isinstance(generation_config, Mapping) else None)
                actual_thread_limit = (actual_parameters.get("max_backend_threads")
                    if isinstance(actual_parameters, Mapping) else None)
                if (not isinstance(thread_control, Mapping)
                        or thread_control.get("requested_ceiling") != expected_thread_limit
                        or actual_thread_limit != expected_thread_limit):
                    reasons.append("backend_thread_limit_control_unbound")
            if (isinstance(completion, Mapping)
                    and completion.get("finish_reason") == "length"
                    and payload.get("output_truncated") is not True):
                reasons.append("backend_completion_truncation_mismatch")
        if schema == INVOCATION_RECEIPT_SCHEMA_V4:
            semantic["cancellation_admission_decision_ref"] = payload.get(
                "cancellation_admission_decision_ref")
            if (not isinstance(semantic["cancellation_admission_decision_ref"], str)
                    or not semantic["cancellation_admission_decision_ref"]):
                reasons.append("cancellation_admission_decision_ref_invalid")
            if ("cancelled_for_workload_transition" in payload.get("reason_codes", ())
                    and not _valid_cancellation_admission_request_binding(
                        semantic["cancellation_admission_decision_ref"],
                        payload.get("request"))):
                reasons.append("cancellation_admission_request_binding_invalid")
        if schema in {INVOCATION_RECEIPT_SCHEMA_V5, INVOCATION_RECEIPT_SCHEMA_V6,
                INVOCATION_RECEIPT_SCHEMA_V7, INVOCATION_RECEIPT_SCHEMA_V8,
                INVOCATION_RECEIPT_SCHEMA_V9, INVOCATION_RECEIPT_SCHEMA_V10}:
            observation = payload.get("cancellation_resource_observation")
            effects = payload.get("effects")
            if ((schema != INVOCATION_RECEIPT_SCHEMA_V8
                    or observation is not None)
                    and (payload.get("status") not in {"cancelled", "timeout"}
                        or not isinstance(effects, Mapping)
                        or effects.get("local_model_inference") is not True)):
                reasons.append("cancellation_resource_observation_status_invalid")
            semantic["cancellation_admission_decision_ref"] = payload.get(
                "cancellation_admission_decision_ref")
            if (semantic["cancellation_admission_decision_ref"] is not None
                    and (not isinstance(semantic["cancellation_admission_decision_ref"], str)
                         or not semantic["cancellation_admission_decision_ref"])):
                reasons.append("cancellation_admission_decision_ref_invalid")
            if ("cancelled_for_workload_transition" in payload.get("reason_codes", ())
                    and not semantic["cancellation_admission_decision_ref"]):
                reasons.append("cancellation_admission_decision_ref_required")
            if ("cancelled_for_workload_transition" in payload.get("reason_codes", ())
                    and not _valid_cancellation_admission_request_binding(
                        semantic["cancellation_admission_decision_ref"],
                        payload.get("request"))):
                reasons.append("cancellation_admission_request_binding_invalid")
            semantic["cancellation_resource_observation"] = observation
            if ((schema == INVOCATION_RECEIPT_SCHEMA_V5 or observation is not None)
                    and not _valid_backend_resource_observation(observation,
                        expected_source="parent_sampled_exact_runtime_worker")):
                reasons.append("cancellation_resource_observation_invalid")
        if schema in {INVOCATION_RECEIPT_SCHEMA_V6, INVOCATION_RECEIPT_SCHEMA_V7,
                INVOCATION_RECEIPT_SCHEMA_V8, INVOCATION_RECEIPT_SCHEMA_V9,
                INVOCATION_RECEIPT_SCHEMA_V10}:
            cancellation_decision = payload.get("cancellation_admission_decision")
            semantic["cancellation_admission_decision"] = cancellation_decision
            if cancellation_ref := semantic.get("cancellation_admission_decision_ref"):
                if not _valid_cancellation_admission_decision(
                        cancellation_decision, reference=cancellation_ref,
                        request=payload.get("request"),
                        require_runtime_evidence=(
                            schema in {INVOCATION_RECEIPT_SCHEMA_V9,
                                INVOCATION_RECEIPT_SCHEMA_V10})):
                    reasons.append("cancellation_admission_decision_invalid")
            elif cancellation_decision is not None:
                reasons.append("cancellation_admission_decision_unreferenced")
        if schema == INVOCATION_RECEIPT_SCHEMA_V10:
            preemption_ref = payload.get("cancellation_preemption_ref")
            semantic["cancellation_preemption_ref"] = preemption_ref
            expected_preemption_ref = _cancellation_preemption_reference(
                semantic.get("cancellation_admission_decision"),
                admission_reference=semantic.get("cancellation_admission_decision_ref"),
                request=payload.get("request"))
            if (not isinstance(preemption_ref, Mapping)
                    or dict(preemption_ref) != expected_preemption_ref
                    or expected_preemption_ref is None):
                reasons.append("cancellation_preemption_reference_invalid")
        if schema in {INVOCATION_RECEIPT_SCHEMA_V7, INVOCATION_RECEIPT_SCHEMA_V8,
                INVOCATION_RECEIPT_SCHEMA_V9, INVOCATION_RECEIPT_SCHEMA_V10}:
            record = payload.get("cancellation_admission_record")
            semantic["cancellation_admission_record"] = record
            if cancellation_ref := semantic.get("cancellation_admission_decision_ref"):
                witness = semantic.get("cancellation_admission_decision")
                record_timestamp = (_known_aware_timestamp(record.get("timestamp"))
                    if isinstance(record, Mapping) else None)
                if (not isinstance(record, Mapping)
                        or record.get("event_type") != "control_plane_decision"
                        or record_timestamp is None
                        or record_timestamp.tzinfo is None
                        or record_timestamp.utcoffset() is None
                        or not isinstance(witness, Mapping)
                        or {key: value for key, value in record.items()
                            if key != "timestamp"} != {
                                key: value for key, value in witness.items()
                                if key != "schema_version"}
                        or record.get("admission_decision_ref") != cancellation_ref):
                    reasons.append("cancellation_admission_record_invalid")
            elif record is not None:
                reasons.append("cancellation_admission_record_unreferenced")
        if schema in {INVOCATION_RECEIPT_SCHEMA_V8, INVOCATION_RECEIPT_SCHEMA_V9, INVOCATION_RECEIPT_SCHEMA_V10}:
            admission_record = payload.get("admission_decision_record")
            semantic["admission_decision_record"] = admission_record
            if admission_record is None:
                if (payload.get("status") != "admission_unrecorded"
                        or not isinstance(payload.get("effects"), Mapping)
                        or payload["effects"].get("local_model_inference") is not False):
                    reasons.append("inference_admission_record_missing")
            else:
                request = payload.get("request")
                timestamp = (_known_aware_timestamp(
                    admission_record.get("timestamp"))
                    if isinstance(admission_record, Mapping) else None)
                expected_fields = {
                    "event_type", "timestamp", "final_disposition", "outcome",
                    "reason_codes", "delegate_checks_consulted", "lifecycle_phase",
                    "current_phase", "requested_phase", "authority_class", "action_kind",
                    "actor_source", "actor", "execution_owner", "target_subsystem",
                    "delegated_outcomes", "federation_context", "proof_budget_context",
                    "protected_mutation_intent", "correlation_id", "admission_decision_ref"}
                decision_ref = payload.get("admission_decision_ref")
                effects = payload.get("effects")
                if (not isinstance(admission_record, Mapping)
                        or set(admission_record) != expected_fields
                        or admission_record.get("event_type") != "control_plane_decision"
                        or timestamp is None
                        or admission_record.get("final_disposition")
                            != admission_record.get("outcome")
                        or admission_record.get("outcome") not in {
                            "allow", "deny", "defer", "quarantine"}
                        or admission_record.get("authority_class")
                            != AuthorityClass.LOCAL_MODEL_INFERENCE.value
                        or admission_record.get("action_kind") != "local_model_inference"
                        or admission_record.get("target_subsystem")
                            != "governed_local_model_invocation"
                        or not isinstance(request, Mapping)
                        or admission_record.get("actor") != request.get("caller")
                        or admission_record.get("actor_source")
                            != admission_record.get("actor")
                        or admission_record.get("execution_owner")
                            != admission_record.get("actor")
                        or admission_record.get("correlation_id")
                            != request.get("correlation_id")
                        or decision_ref != "kernel_decision:" + str(
                            admission_record.get("correlation_id"))
                        or admission_record.get("admission_decision_ref") != decision_ref
                        or not isinstance(effects, Mapping)
                        or effects.get("local_model_inference") is True
                            and admission_record.get("outcome") != "allow"
                        or payload.get("status") == "admission_unrecorded"):
                    reasons.append("inference_admission_record_invalid")
        observed_at = payload.get("observed_at")
        timestamp = _known_aware_timestamp(observed_at)
        if timestamp is None:
            reasons.append("receipt_event_time_invalid")
    else:
        semantic = {key: payload.get(key) for key in legacy_semantic_keys}
        reasons.append("receipt_schema_version_invalid")
    expected_digest = digest_payload(semantic)
    if payload.get("receipt_digest") != expected_digest:
        reasons.append("receipt_digest_mismatch")
    if payload.get("receipt_id") != "lmrec-" + expected_digest[:24]:
        reasons.append("receipt_id_mismatch")
    # output_text is intentionally outside the receipt semantic digest because
    # callers may omit it. When it is present and complete, bind the optional
    # text back to the authenticated output digest and byte count before any
    # consumer treats that text as verified invocation evidence.
    output_text = payload.get("output_text")
    if output_text is not None:
        if not isinstance(output_text, str):
            reasons.append("receipt_output_text_invalid")
        elif payload.get("output_truncated") is not True:
            try:
                text_digest = digest_payload({"output": output_text})
                text_size = len(output_text.encode("utf-8"))
            except (TypeError, ValueError, UnicodeError):
                reasons.append("receipt_output_text_encoding_invalid")
                text_digest = None
                text_size = None
            if (not isinstance(payload.get("output_digest"), str)
                    or text_digest != payload.get("output_digest")):
                reasons.append("receipt_output_text_digest_mismatch")
            if (type(payload.get("output_size_bytes")) is not int
                    or text_size is None
                    or payload.get("output_size_bytes") != text_size):
                reasons.append("receipt_output_text_size_mismatch")
    linkage = {"receipt_digest": payload.get("receipt_digest"),
        "allocation_digest": payload.get("resource_allocation_digest"),
        "attempt_id": payload.get("resource_attempt_id"),
        "consumption_receipt_digests": tuple(payload.get("resource_consumption_receipt_digests") or ())}
    allocation = payload.get("resource_allocation_digest")
    attempt = payload.get("resource_attempt_id")
    consumption = payload.get("resource_consumption_receipt_digests")
    # Empty linkage remains compatible with historical unlinked receipts.
    has_linkage = allocation is not None or attempt is not None or bool(consumption)
    if payload.get("resource_linkage_digest") is not None and not has_linkage:
        reasons.append("resource_linkage_fields_missing")
    if has_linkage:
        if (not isinstance(allocation, str) or not allocation or not isinstance(attempt, str)
                or not attempt or not isinstance(consumption, (list, tuple)) or not consumption
                or any(not isinstance(item, str) or not item for item in consumption)
                or payload.get("resource_linkage_digest") is None):
            reasons.append("resource_linkage_incomplete")
        expected_linkage = digest_payload(linkage)
        if payload.get("resource_linkage_digest") != expected_linkage:
            reasons.append("resource_linkage_digest_mismatch")
    effects = payload.get("effects")
    if not isinstance(effects, Mapping) or any(bool(effects.get(key)) for key in FORBIDDEN_EFFECTS):
        reasons.append("forbidden_effect_recorded")
    return not reasons, reasons


def _status_for_denial(outcome: str) -> str:
    if outcome == "defer": return "deferred"
    if outcome == "deny": return "denied"
    return "blocked_invalid"

class LocalModelPostEffectCustodyError(RuntimeError):
    """Custody failed after backend entry; the invocation must not be replayed implicitly."""

    def __init__(self, *, receipt_id: str, receipt_digest: str,
                 invocation_status: str, failure_phase: str,
                 receipt_persistence_confirmed: bool,
                 resource_linkage_persistence_confirmed: bool | None) -> None:
        self.receipt_id = receipt_id
        self.receipt_digest = receipt_digest
        self.invocation_status = invocation_status
        self.failure_phase = failure_phase
        self.receipt_persistence_confirmed = bool(receipt_persistence_confirmed)
        self.resource_linkage_persistence_confirmed = resource_linkage_persistence_confirmed
        super().__init__("post_effect_custody_unconfirmed")


class LocalModelInvocationDeferred(RuntimeError):
    """A current runtime resource policy deferred inference before backend entry."""

    def __init__(self, reason_code: str) -> None:
        if not isinstance(reason_code, str) or not reason_code:
            raise ValueError("invocation_defer_reason_required")
        self.reason_code = reason_code
        super().__init__("local_model_invocation_deferred")


class GovernedLocalModelInvoker:
    CANCELLATION_QUIESCENCE_TIMEOUT_SECONDS = 0.5

    def __init__(self, *, model: Any, authority_map: LocalModelAuthorityMap, kernel: ControlPlaneKernel | None = None, runtime_root: Path | None = None) -> None:
        self.model = model; self.authority_map = authority_map; self.kernel = kernel or get_control_plane_kernel(); self.runtime_root = Path(runtime_root or Path(os.getenv("SENTIENTOS_RUNTIME_STATE_ROOT", "/tmp/sentientos_runtime_state")) / "governed_local_model_invocation"); self.runtime_root.mkdir(parents=True, exist_ok=True); self.invocation_counts: dict[str, int] = {}; self._evidence_sink: Callable[[Mapping[str, Any]], None] | None = None; self._active_invocation_lock = threading.Lock(); self._active_state_lock = threading.Lock(); self._active_release_event: threading.Event | None = None; self._active_invocation_request_reference: dict[str, str] | None = None; self._active_cancel_reason: str | None = None; self._active_cancel_admission_ref: str | None = None; self._active_cancel_admission_decision: dict[str, Any] | None = None; self._active_cancel_admission_record: dict[str, Any] | None = None; self._active_cancel_confirmed = False; self._active_residency_preload_event: threading.Event | None = None; self._backend_quiescence_callbacks: list[Callable[[], None]] = []

    def register_evidence_sink(self, sink: Callable[[Mapping[str, Any]], None] | None) -> None:
        """Install an explicit observational receipt sink owned by the runtime."""
        self._evidence_sink = sink

    def backend_work_pending(self) -> bool:
        """Return whether this invocation owner still has an active backend worker."""
        with self._active_state_lock:
            return self._active_release_event is not None

    def active_invocation_request_reference(self) -> Mapping[str, str] | None:
        """Return the in-flight request identity while its backend cancellation gate is active."""
        with self._active_state_lock:
            if self._active_release_event is None:
                return None
            value = self._active_invocation_request_reference
            return dict(value) if value is not None else None

    def on_backend_quiescence(self, callback: Callable[[], None]) -> None:
        """Run callback once the current backend worker is known to have stopped."""
        if not callable(callback):
            raise TypeError("backend_quiescence_callback_required")
        with self._active_state_lock:
            run_now = self._active_release_event is None
            if not run_now:
                self._backend_quiescence_callbacks.append(callback)
        if run_now:
            callback()

    def _mark_backend_quiescent(self, release_event: threading.Event) -> None:
        callbacks: list[Callable[[], None]] = []
        with self._active_state_lock:
            if self._active_release_event is not release_event:
                return
            self._active_release_event = None
            self._active_invocation_request_reference = None
            callbacks = self._backend_quiescence_callbacks
            self._backend_quiescence_callbacks = []
        for callback in callbacks:
            try:
                callback()
            except Exception:
                # Lifecycle bookkeeping must not change the backend result.
                pass

    def cancel_pending_generation(self, *, reason: str = "client_disconnect",
                                  cancellation_admission_decision: ControlActionDecision | None = None) -> bool:
        """Request cancellation and confirm the exact backend worker has stopped."""
        if reason not in {"client_disconnect", "workload_transition"}:
            raise ValueError("invocation_cancellation_reason_invalid")
        admission_ref: str | None = None
        inference_preemption = False
        resource_release = False
        if reason == "workload_transition" and cancellation_admission_decision is None:
            raise ValueError("invocation_cancellation_admission_decision_required")
        if cancellation_admission_decision is not None:
            if (type(cancellation_admission_decision) is not ControlActionDecision
                    or not self.kernel.owns_recorded_admitted_decision(
                        cancellation_admission_decision)):
                raise ValueError("invocation_cancellation_admission_decision_unverified")
            decision = cancellation_admission_decision
            inference_preemption = (
                decision.outcome == AdmissionOutcome.ALLOW
                and decision.authority_class == AuthorityClass.LOCAL_MODEL_INFERENCE
                and decision.action_kind == "local_model_inference_preemption"
                and decision.target_subsystem == "governed_local_model_invocation"
                and decision.actor in {
                    "production_chat_host_resource_governor",
                    "production_chat_game_workload_governor",
                    "production_chat_game_performance_governor",
                    "production_chat_resource_entitlement_governor"})
            resource_release = (
                decision.outcome == AdmissionOutcome.ALLOW
                and decision.authority_class == AuthorityClass.LOCAL_MODEL_RESOURCE_RELEASE
                and decision.action_kind == "local_model_resource_release"
                and decision.target_subsystem == "production_chat"
                and decision.actor in {
                    "production_chat_host_resource_governor",
                    "production_chat_workload_resource_governor",
                    "production_chat_game_resource_governor"})
            if not (inference_preemption or resource_release):
                raise ValueError("invocation_cancellation_admission_scope_invalid")
            admission_ref = decision.admission_decision_ref
        with self._active_state_lock:
            event = self._active_release_event
            if event is None:
                return False
            if inference_preemption:
                active_reference = self._active_invocation_request_reference
                if (not isinstance(active_reference, Mapping)
                        or decision.correlation_id is None
                        or not decision.correlation_id.startswith(
                            "active-inference-preemption:"
                            + digest_payload(dict(active_reference)) + ":")):
                    return False
            production_resource_release = (resource_release and decision.actor in {
                "production_chat_host_resource_governor",
                "production_chat_workload_resource_governor",
                "production_chat_game_resource_governor"})
            if production_resource_release:
                active_reference = self._active_invocation_request_reference
                if (not isinstance(active_reference, Mapping)
                        or decision.correlation_id is None
                        or not decision.correlation_id.startswith(
                            "active-resource-release:"
                            + digest_payload(dict(active_reference)) + ":")):
                    return False
            self._active_cancel_reason = reason
            self._active_cancel_admission_ref = admission_ref
            self._active_cancel_admission_decision = (
                _cancellation_admission_decision_witness(decision)
                if admission_ref is not None else None)
            self._active_cancel_admission_record = (
                self.kernel.recorded_decision_payload(decision)
                if admission_ref is not None else None)
            self._active_cancel_confirmed = False
            event.set()
        cancel = getattr(self.model, "cancel_pending_generation", None)
        if not callable(cancel):
            return False
        try:
            requested = cancel() is True
        except Exception:
            requested = False
        with self._active_state_lock:
            if self._active_release_event is event:
                self._active_cancel_confirmed = requested
        if not requested:
            return False
        if not self._active_invocation_lock.acquire(
                timeout=self.CANCELLATION_QUIESCENCE_TIMEOUT_SECONDS):
            return False
        self._active_invocation_lock.release()
        return True

    def release_model_residency(self, *, reason_code: str = "gaming_mode_entered",
                                 correlation_id: str | None = None,
                                 cancel_active: bool = True,
                                 resource_observation: Mapping[str, Any] | None = None
                                 ) -> LocalModelResidencyReleaseReceipt:
        """Admit and audit a local model release before asking Ollama to unload."""
        identity = getattr(self.model, "active_identity", None)
        identity_digest = digest_payload(identity.to_dict()) if identity is not None else "0" * 64
        correlation = correlation_id or f"gaming-release:{uuid.uuid4().hex}"
        metadata: dict[str, Any] = {"correlation_id": correlation,
            "purpose": "local_model_resource_release",
            "model_identity_digest": identity_digest,
            "reason_code": reason_code}
        if resource_observation is not None:
            metadata["resource_observation"] = dict(resource_observation)
        request = ControlActionRequest(
            action_kind="local_model_resource_release",
            authority_class=AuthorityClass.LOCAL_MODEL_RESOURCE_RELEASE,
            actor="local_development_workload_controller",
            target_subsystem="local_model_residency",
            requested_phase=LifecyclePhase.RUNTIME,
            metadata=metadata)
        decision = self.kernel.admit(request)
        status = "denied"
        reasons: list[str] = list(decision.reason_codes)
        backend_result: Mapping[str, Any] | None = None
        lock_acquired = False
        if decision.allowed:
            if identity is None or getattr(identity, "engine", None) != "ollama":
                status = "not_applicable"
                reasons = ["ollama_residency_release_not_applicable"]
            elif (self.authority_map.record_for_active_identity(
                    identity, "local_user_chat") is None
                    and self.authority_map.record_for_active_identity(
                        identity, ROOTLESS_EXPERIMENTAL_EPISTEMIC_PURPOSE) is None
                    and not any(self.authority_map.record_for_active_identity(identity, purpose)
                        is not None for purpose in
                            ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES)):
                status = "denied"
                reasons = ["active_model_release_authority_missing"]
            else:
                try:
                    resident = self.model.is_resident()
                except Exception as exc:
                    resident = None
                    status = "release_failed"
                    reasons = [f"residency_observation_failed:{exc.__class__.__name__}"]
                if resident is False:
                    status = "already_unloaded"
                    reasons = ["local_model_already_unloaded"]
                elif resident is True:
                    lock_acquired = self._active_invocation_lock.acquire(blocking=False)
                    if not lock_acquired and cancel_active:
                        with self._active_state_lock:
                            active_release_event = self._active_release_event
                            if active_release_event is not None:
                                self._active_cancel_reason = "workload_transition"
                                self._active_cancel_admission_ref = decision.admission_decision_ref
                                self._active_cancel_admission_decision = (
                                    _cancellation_admission_decision_witness(decision))
                                self._active_cancel_admission_record = (
                                    self.kernel.recorded_decision_payload(decision))
                                self._active_cancel_confirmed = False
                                active_release_event.set()
                        cancel = getattr(self.model, "cancel_pending_generation", None)
                        cancellation_confirmed = False
                        if callable(cancel):
                            try:
                                cancellation_confirmed = cancel() is True
                            except Exception:
                                cancellation_confirmed = False
                        with self._active_state_lock:
                            if self._active_release_event is active_release_event:
                                self._active_cancel_confirmed = cancellation_confirmed
                        lock_acquired = self._active_invocation_lock.acquire(timeout=1.0)
                    if not lock_acquired:
                        status = "deferred"
                        reasons = [
                            "active_inference_did_not_quiesce" if cancel_active
                            else "active_inference_in_progress"
                        ]
                    else:
                        try:
                            backend_result = self.model.release_residency()
                            still_resident = self.model.is_resident()
                            # Ollama acknowledges keep_alive=0 before its process
                            # list consistently reflects the unload.  Confirm for
                            # a short bounded window so the receipt records the
                            # resulting state rather than a transient stale read.
                            if (still_resident
                                    and getattr(identity, "engine", None) == "ollama"):
                                deadline = time.monotonic() + 10.0
                                while still_resident and time.monotonic() < deadline:
                                    time.sleep(0.25)
                                    still_resident = self.model.is_resident()
                            if still_resident:
                                status = "release_unconfirmed"
                                reasons = ["model_remained_resident_after_release"]
                            else:
                                status = "released"
                                reasons = ["local_model_residency_released"]
                        except Exception as exc:
                            status = "release_failed"
                            reasons = [f"residency_release_failed:{exc.__class__.__name__}"]
                        finally:
                            self._active_invocation_lock.release()
        receipt = LocalModelResidencyReleaseReceipt(
            correlation_id=correlation, model_identity_digest=identity_digest,
            reason_code=reason_code, status=status, reason_codes=tuple(reasons),
            admission_decision_ref=decision.admission_decision_ref,
            backend_result=backend_result, observed_at=datetime.now(timezone.utc).isoformat())
        receipt_path = self.runtime_root / "resource_release_receipts" / (
            uuid.uuid5(uuid.NAMESPACE_URL, correlation).hex + ".json")
        receipt_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(receipt_path.parent, 0o700)
        atomic_write_json(receipt_path, receipt.to_dict())
        return receipt

    def preload_model_residency(self, *, keep_alive: str,
            workload_state: Mapping[str, Any],
            resource_state: Mapping[str, Any],
            correlation_id: str | None = None
            ) -> LocalModelResidencyPreloadReceipt:
        """Preload the exact chat model only under fresh gaming/headroom evidence.

        The operation is a no-prompt Ollama model load. It receives local-model
        inference admission and shares the invocation lock with chat generation.
        """
        identity = getattr(self.model, "active_identity", None)
        identity_digest = digest_payload(identity.to_dict()) if identity is not None else "0" * 64
        correlation = correlation_id or f"gaming-preload:{uuid.uuid4().hex}"
        evidence = workload_state.get("workload_evidence")
        foreground = (workload_state.get("mode") == "automatic"
            and workload_state.get("effective_mode") == "gaming"
            and isinstance(evidence, Mapping)
            and evidence.get("status") == "available"
            and evidence.get("game_foreground") is True)
        utilization = resource_state.get("vram_utilization_percent")
        threshold = resource_state.get("preload_threshold_percent")
        utilization_value: float | None = None
        threshold_value: float | None = None
        if isinstance(utilization, (int, float)) and not isinstance(utilization, bool):
            utilization_value = float(utilization)
        if isinstance(threshold, (int, float)) and not isinstance(threshold, bool):
            threshold_value = float(threshold)
        observed_at = resource_state.get("observed_at")
        observed_time = _known_aware_timestamp(observed_at)
        age_seconds = (None if observed_time is None else
            (datetime.now(timezone.utc) - observed_time.astimezone(
                timezone.utc)).total_seconds())
        resource_ready = (
            resource_state.get("admission_status") == "available"
            and resource_state.get("preload_admission_status") == "available"
            and utilization_value is not None
            and threshold_value is not None
            and utilization_value < threshold_value
            and age_seconds is not None and 0.0 <= age_seconds <= 45.0)
        reasons: list[str] = []
        if not foreground:
            reasons.append("gaming_foreground_evidence_required")
        if not resource_ready:
            reasons.append("fresh_preload_vram_headroom_required")
        if keep_alive not in {"5s", "5m", "15m", "-1"}:
            reasons.append("preload_keep_alive_invalid")
        if identity is None or getattr(identity, "engine", None) != "ollama":
            reasons.append("ollama_residency_preload_not_applicable")
        elif self.authority_map.record_for_active_identity(identity, "local_user_chat") is None:
            reasons.append("active_model_chat_authority_missing")
        decision_ref: str | None = None
        backend_result: Mapping[str, Any] | None = None
        status = "deferred" if reasons else "denied"
        if not reasons:
            assert utilization_value is not None and threshold_value is not None
            request = ControlActionRequest(
                action_kind="local_model_residency_preload",
                authority_class=AuthorityClass.LOCAL_MODEL_INFERENCE,
                actor="local_development_workload_controller",
                target_subsystem="local_model_residency",
                requested_phase=LifecyclePhase.RUNTIME,
                metadata={"correlation_id": correlation,
                    "purpose": "local_model_preload",
                    "model_identity_digest": identity_digest,
                    "keep_alive": keep_alive,
                    "workload_mode": "gaming",
                    "vram_utilization_percent": utilization_value,
                    "preload_threshold_percent": threshold_value})
            decision = self.kernel.admit(request)
            decision_ref = decision.admission_decision_ref
            if not decision.allowed:
                status = "deferred"
                reasons = ["local_model_preload_governance_deferred",
                    *list(decision.reason_codes)]
            else:
                preload_event = threading.Event()
                with self._active_state_lock:
                    if self._active_residency_preload_event is not None:
                        status = "deferred"
                        reasons = ["model_residency_preload_already_active"]
                    else:
                        self._active_residency_preload_event = preload_event
                acquired = (status != "deferred"
                    and self._active_invocation_lock.acquire(blocking=False))
                if not acquired:
                    with self._active_state_lock:
                        if self._active_residency_preload_event is preload_event:
                            self._active_residency_preload_event = None
                    if status != "deferred":
                        status = "deferred"
                        reasons = ["active_inference_or_model_transition"]
                else:
                    try:
                        resident = self.model.is_resident()
                        if resident:
                            status = "already_resident"
                            reasons = ["local_model_already_resident"]
                        else:
                            backend_result = self.model.preload_residency(keep_alive=keep_alive)
                            if self.model.is_resident():
                                status = "preloaded"
                                reasons = ["local_model_residency_preloaded_without_generation"]
                            else:
                                status = "preload_unconfirmed"
                                reasons = ["model_not_resident_after_preload"]
                    except Exception as exc:
                        status = "preload_failed"
                        reasons = [f"model_residency_preload_failed:{type(exc).__name__}"]
                    finally:
                        with self._active_state_lock:
                            if self._active_residency_preload_event is preload_event:
                                self._active_residency_preload_event = None
                        self._active_invocation_lock.release()
        receipt = LocalModelResidencyPreloadReceipt(
            correlation_id=correlation, model_identity_digest=identity_digest,
            status=status, reason_codes=tuple(reasons),
            admission_decision_ref=decision_ref, keep_alive=keep_alive,
            workload_evidence=(dict(evidence) if isinstance(evidence, Mapping) else {}),
            resource_evidence=dict(resource_state), backend_result=backend_result,
            observed_at=datetime.now(timezone.utc).isoformat())
        receipt_path = self.runtime_root / "resource_preload_receipts" / (
            uuid.uuid5(uuid.NAMESPACE_URL, correlation).hex + ".json")
        receipt_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(receipt_path.parent, 0o700)
        atomic_write_json(receipt_path, receipt.to_dict())
        return receipt

    def build_request(self, *, purpose: str, prompt: str, caller: str, correlation_id: str, lifecycle_phase: str = "runtime", expected_output_format: str = "text", budget: LocalModelInvocationBudget | None = None, upstream_evidence: Mapping[str, Any] | None = None, linkage: Mapping[str, Any] | None = None, structured_output_schema: Mapping[str, Any] | None = None) -> LocalModelInvocationRequest:
        identity = getattr(self.model, "active_identity", None)
        record = self.authority_map.record_for_active_identity(identity, purpose) if identity is not None else self.authority_map.eligible_record(purpose)
        production_identity = identity is not None and getattr(identity, "posture", None) == "production"
        if record is None and self.authority_map.records and not production_identity:
            record = self.authority_map.records[0]
        if record is None: raise ValueError("exact_production_authority_record_required" if production_identity else "authority_map_has_no_records")
        if structured_output_schema is not None:
            allowed_structured_purposes = {
                "discernment_judgment", "resident_developmental_interpretation",
                "resident_developmental_retrieval_cognition",
                INTERVENTION_PURPOSE,
                ROOTLESS_EXPERIMENTAL_EPISTEMIC_PURPOSE,
                "local_user_chat",
            }
            if purpose not in allowed_structured_purposes or expected_output_format != "json":
                raise ValueError("structured output is restricted to governed JSON purposes")
            if (purpose == "resident_developmental_retrieval_cognition"
                    and dict(structured_output_schema) not in [
                        RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA,
                        RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA_SPLIT_V1,
                        RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA_V1,
                        RESIDENT_EPISTEMIC_REVISION_OUTPUT_SCHEMA,
                        RESIDENT_COMPANION_INTERACTION_OUTPUT_SCHEMA]):
                raise ValueError("structured_output_schema_not_canonical")
            if purpose == "local_user_chat":
                expected_chat_schema = resident_objective_task_answer_output_schema(
                    task_shape="suite", probe_count=9, allow_abstention=True)
                if dict(structured_output_schema) != expected_chat_schema:
                    raise ValueError("structured_output_schema_not_canonical")
            expected_intervention_schema = companion_history_output_schema(
                (linkage or {}).get("condition_id"))
            request_evidence = dict(upstream_evidence or {})
            is_objective_task = "objective_task_plan_digest" in request_evidence
            allowed_intervention_schemas = [expected_intervention_schema]
            if is_objective_task:
                task_shape = request_evidence.get("objective_task_response_shape")
                probe_count = request_evidence.get("objective_task_probe_count")
                allow_abstention = request_evidence.get(
                    "objective_task_allow_abstention", False)
                include_confidence = request_evidence.get(
                    "objective_task_include_confidence", False)
                include_inferred_relation = request_evidence.get(
                    "objective_task_include_inferred_relation", False)
                response_contract_version = request_evidence.get(
                    "objective_task_response_contract_version")
                if (type(allow_abstention) is not bool
                        or type(include_confidence) is not bool
                        or type(include_inferred_relation) is not bool):
                    raise ValueError("structured_output_schema_not_canonical")
                objective_schema = resident_objective_task_answer_output_schema(
                    task_shape=task_shape, probe_count=probe_count,
                    allow_abstention=allow_abstention,
                    include_confidence=include_confidence,
                    include_inferred_relation=include_inferred_relation,
                    response_contract_version=response_contract_version)
                if objective_schema is not None:
                    allowed_intervention_schemas.append(objective_schema)
                elif "objective_task_response_shape" not in request_evidence:
                    # Read compatibility for requests created before the
                    # task-specific output contract was introduced.
                    allowed_intervention_schemas.append(
                        RESIDENT_OBJECTIVE_TASK_ANSWER_OUTPUT_SCHEMA)
            if (purpose == INTERVENTION_PURPOSE
                    and dict(structured_output_schema) not in allowed_intervention_schemas
                    and (is_objective_task or not _matches_companion_intervention_prompt(
                        structured_output_schema, prompt))):
                raise ValueError("structured_output_schema_not_canonical")
        return LocalModelInvocationRequest(purpose=purpose, prompt=prompt, model_id=record.model_id, authority_map_digest=self.authority_map.map_digest, model_artifact_digest=record.model_content_sha256, caller=caller, lifecycle_phase=lifecycle_phase, correlation_id=correlation_id, expected_output_format=expected_output_format, budget=budget or LocalModelInvocationBudget(), upstream_evidence=upstream_evidence or {}, linkage=linkage or {}, active_model_identity=identity.to_dict() if identity is not None else {}, structured_output_schema=deepcopy(dict(structured_output_schema)) if structured_output_schema is not None else None, authority_map_policy_digest=getattr(self.authority_map, "policy_digest", None))

    def invoke(self, request: LocalModelInvocationRequest, *, persist: bool = True,
               include_output_in_receipt: bool = False,
               pre_effect_guard: Callable[[], Any] | None = None,
               post_effect_guard: Callable[[], None] | None = None,
               resource_context: GovernedLocalModelResourceInvocationContext | None = None,
               on_content_chunk: Callable[[str], None] | None = None) -> LocalModelInvocationReceipt:
        # Treat caller-supplied shapes as untrusted until the preflight validates
        # exact ownership. In particular, do not dereference lease attributes on
        # a mapping or lookalike object before it can receive a fail-closed receipt.
        lease = (resource_context.custody_lease
            if type(resource_context) is GovernedLocalModelResourceInvocationContext
            else None)
        if lease is None:
            return self._invoke_with_custody_lease(request, persist=persist,
                include_output_in_receipt=include_output_in_receipt,
                pre_effect_guard=pre_effect_guard,
                post_effect_guard=post_effect_guard,
                resource_context=resource_context,
                on_content_chunk=on_content_chunk)
        lease.acquire()
        try:
            return self._invoke_with_custody_lease(request, persist=persist,
                include_output_in_receipt=include_output_in_receipt,
                pre_effect_guard=pre_effect_guard,
                post_effect_guard=post_effect_guard,
                resource_context=resource_context,
                on_content_chunk=on_content_chunk)
        finally:
            lease.release()

    def _invoke_with_custody_lease(
            self, request: LocalModelInvocationRequest, *, persist: bool = True,
            include_output_in_receipt: bool = False,
            pre_effect_guard: Callable[[], Any] | None = None,
            post_effect_guard: Callable[[], None] | None = None,
            resource_context: GovernedLocalModelResourceInvocationContext | None = None,
            on_content_chunk: Callable[[str], None] | None = None
            ) -> LocalModelInvocationReceipt:
        started = time.monotonic(); status = "blocked_invalid"; reasons: list[str] = [] ; output: str | None = None; admitted_ref = None; fallback = False; truncated = False; backend_completion: Mapping[str, Any] | None = None
        pre_effect_guard_evidence: Mapping[str, Any] | None = None
        cancellation_resource_observation: Mapping[str, Any] | None = None
        decision_payload: dict[str, Any] = {}; attempt_id: str | None = None; backend_entered = False
        admission_decision_record: Mapping[str, Any] | None = None
        invocation_lock_acquired = False
        receipt_persistence_confirmed = False
        resource_linkage_persistence_confirmed: bool | None = (
            False if resource_context is not None else None)
        generated_output: str | None = None
        cancellation_admission_ref: str | None = None
        cancellation_admission_decision: Mapping[str, Any] | None = None
        cancellation_admission_record: Mapping[str, Any] | None = None
        resource_allocation_binding: dict[str, Any] | None = None
        inference_attempted = threading.Event()
        active_release_event: threading.Event | None = None
        record = self._record_for(request.model_id)
        ok, map_reasons = validate_authority_map(self.authority_map.to_dict())
        if not ok: reasons += ["authority_map_invalid", *map_reasons]
        if request.purpose not in SUPPORTED_PURPOSES: reasons.append("purpose_unsupported")
        if record is None: reasons.append("model_record_missing")
        elif record.runtime_eligibility_status != "eligible" or (request.purpose not in record.allowed_invocation_purposes and request.purpose != "local_model_commissioning_smoke"):
            if record.engine in {"null", "echo"} and request.purpose == "local_user_chat": reasons.append("simulation_backend")
            else: reasons.append("model_not_eligible_for_purpose")
        if len(request.prompt) > request.budget.max_input_chars: reasons.append("input_oversized")
        if request.expected_output_format not in {"text", "json"}: reasons.append("expected_output_format_invalid")
        thread_limit = request.linkage.get("max_backend_threads")
        keep_alive_override = request.linkage.get("ollama_keep_alive")
        if on_content_chunk is not None and not callable(on_content_chunk):
            reasons.append("stream_content_callback_invalid")
        elif on_content_chunk is not None and record is not None and record.engine != "ollama":
            reasons.append("streaming_backend_unsupported")
        if "ollama_keep_alive" in request.linkage and (
                request.purpose != "local_user_chat"
                or type(keep_alive_override) is not str
                or keep_alive_override not in {"0", "5s", "5m", "15m", "-1"}
                or record is None or record.engine != "ollama"):
            reasons.append("ollama_keep_alive_override_invalid")
        if "max_backend_threads" in request.linkage and (
                request.purpose != "local_user_chat"
                or type(thread_limit) is not int or not 1 <= thread_limit <= 256):
            reasons.append("backend_thread_ceiling_invalid")
        elif ("max_backend_threads" in request.linkage
                and getattr(self.model, "supports_per_invocation_thread_limit", False) is not True):
            reasons.append("backend_thread_limit_unavailable")
        if request.structured_output_schema is not None:
            schema = request.structured_output_schema
            if request.expected_output_format != "json": reasons.append("structured_output_schema_invalid")
            elif request.purpose == "discernment_judgment":
                if not isinstance(schema.get("oneOf"), list): reasons.append("structured_output_schema_invalid")
                from .discernment_participant import judgment_output_schema
                canonical_schema = judgment_output_schema(proposition=str(request.linkage.get("proposition") or ""), allowed_observation_namespace=str(request.linkage.get("allowed_observation_namespace") or ""))
                if dict(schema) != canonical_schema: reasons.append("structured_output_schema_not_canonical")
            elif request.purpose == "resident_developmental_retrieval_cognition":
                if schema not in [RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA,
                        RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA_SPLIT_V1,
                        RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA_V1,
                        RESIDENT_EPISTEMIC_REVISION_OUTPUT_SCHEMA,
                        RESIDENT_COMPANION_INTERACTION_OUTPUT_SCHEMA]:
                    reasons.append("structured_output_schema_not_canonical")
            elif request.purpose == ROOTLESS_EXPERIMENTAL_EPISTEMIC_PURPOSE:
                if schema != RESIDENT_EPISTEMIC_REVISION_OUTPUT_SCHEMA:
                    reasons.append("structured_output_schema_not_canonical")
            elif request.purpose == "local_user_chat":
                expected_chat_schema = resident_objective_task_answer_output_schema(
                    task_shape="suite", probe_count=9, allow_abstention=True)
                if dict(schema) != expected_chat_schema:
                    reasons.append("structured_output_schema_not_canonical")
            elif request.purpose == INTERVENTION_PURPOSE:
                expected_intervention_schema = companion_history_output_schema(
                    request.linkage.get("condition_id"))
                is_objective_task = "objective_task_plan_digest" in request.upstream_evidence
                allowed_intervention_schemas = [expected_intervention_schema]
                if is_objective_task:
                    task_shape = request.upstream_evidence.get(
                        "objective_task_response_shape")
                    probe_count = request.upstream_evidence.get(
                        "objective_task_probe_count")
                    allow_abstention = request.upstream_evidence.get(
                        "objective_task_allow_abstention", False)
                    include_confidence = request.upstream_evidence.get(
                        "objective_task_include_confidence", False)
                    include_inferred_relation = request.upstream_evidence.get(
                        "objective_task_include_inferred_relation", False)
                    response_contract_version = request.upstream_evidence.get(
                        "objective_task_response_contract_version")
                    if (type(allow_abstention) is not bool
                            or type(include_confidence) is not bool
                            or type(include_inferred_relation) is not bool):
                        reasons.append("structured_output_schema_not_canonical")
                        allow_abstention = False
                        include_confidence = False
                        include_inferred_relation = False
                        response_contract_version = None
                    objective_schema = resident_objective_task_answer_output_schema(
                        task_shape=task_shape, probe_count=probe_count,
                        allow_abstention=allow_abstention,
                        include_confidence=include_confidence,
                        include_inferred_relation=include_inferred_relation,
                        response_contract_version=response_contract_version)
                    if objective_schema is not None:
                        allowed_intervention_schemas.append(objective_schema)
                    elif "objective_task_response_shape" not in request.upstream_evidence:
                        # Historical receipts remain verifiable under the
                        # previous combined single/suite schema.
                        allowed_intervention_schemas.append(
                            RESIDENT_OBJECTIVE_TASK_ANSWER_OUTPUT_SCHEMA)
                if (schema not in allowed_intervention_schemas
                        and (is_objective_task or not _matches_companion_intervention_prompt(
                            schema, request.prompt))):
                    reasons.append("structured_output_schema_not_canonical")
            elif request.purpose != "resident_developmental_interpretation": reasons.append("structured_output_schema_invalid")
        if request.purpose == "genesis_proposal_advice":
            ev = dict(request.upstream_evidence.get("genesis_review") or {}) if isinstance(request.upstream_evidence, Mapping) else {}
            link = dict(request.linkage or {})
            if not ev or ev.get("status") not in {"approved", "allow", "reviewed"}: reasons.append("genesis_review_evidence_missing_or_invalid")
            for key in ("need_identity", "signal_batch_digest", "authority_map_digest", "invocation_purpose", "proposal_only"):
                if key not in link: reasons.append(f"genesis_linkage_missing_{key}")
        if self.invocation_counts.get(request.correlation_id, 0) >= request.budget.max_calls_per_correlation: reasons.append("duplicate_correlation")
        if request.authority_map_digest != self.authority_map.map_digest: reasons.append("model_authority_stale")
        if (request.authority_map_policy_digest is not None
                and request.authority_map_policy_digest
                    != getattr(self.authority_map, "policy_digest", None)):
            reasons.append("model_authority_policy_stale")
        if record and request.model_artifact_digest != record.model_content_sha256: reasons.append("model_digest_mismatch")
        identity = getattr(self.model, "active_identity", None)
        production_identity = identity is not None and getattr(identity, "posture", None) == "production"
        rootless_experimental_identity = (identity is not None
            and getattr(identity, "posture", None) == "rootless_experimental")
        development_identity = (identity is not None
            and getattr(identity, "posture", None) == "development_only")
        if (production_identity or rootless_experimental_identity or development_identity
                or request.purpose in {"discernment_judgment", "local_model_commissioning_smoke",
                    "maintenance_implementation", INTERVENTION_PURPOSE, MODEL_REPLACEMENT_PURPOSE}):
            if identity is None: reasons.append("active_model_identity_unavailable")
            elif identity.fallback or (production_identity and identity.posture != "production"):
                reasons.append("active_model_not_production")
            elif rootless_experimental_identity and request.purpose not in {
                    ROOTLESS_EXPERIMENTAL_PURPOSE,
                    ROOTLESS_EXPERIMENTAL_EPISTEMIC_PURPOSE}:
                reasons.append("rootless_experimental_purpose_mismatch")
            elif self.authority_map.record_for_active_identity(identity, request.purpose) != record: reasons.append("active_model_authority_mismatch")
            if identity is not None and request.active_model_identity != identity.to_dict(): reasons.append("active_model_request_identity_mismatch")

        # Structural custody and narrowing only.  This is deliberately before
        # effect admission and never creates or debits an allocation.
        if resource_context is not None and not any(r for r in reasons if r not in {"simulation_backend"}):
            try:
                if type(resource_context) is not GovernedLocalModelResourceInvocationContext:
                    raise GovernedLocalModelResourceError("trusted_resource_context_required")
                allocation = GovernedLocalModelResourceAllocation.from_mapping(resource_context.allocation.to_dict())
                if allocation != resource_context.allocation or resource_context.allocator.ledger.allocation(allocation.allocation_id) != allocation:
                    raise GovernedLocalModelResourceError("allocation_substitution")
                if resource_context.allocator.policy != resource_context.policy or allocation.policy_digest != resource_context.policy.policy_digest or allocation.epoch != resource_context.policy.epoch:
                    raise GovernedLocalModelResourceError("allocation_policy_mismatch")
                resource_allocation_binding = {
                    "schema_version": (
                        "sentientos.governed_local_model_resource_allocation_admission_context:v1"),
                    "allocation_id": allocation.allocation_id,
                    "allocation_digest": allocation.allocation_digest,
                    "allocator_id": allocation.allocator_id,
                    "resource_kind": allocation.resource_kind,
                    "policy_digest": allocation.policy_digest,
                    "policy_epoch": allocation.epoch,
                    "principal_binding_digest": allocation.principal_binding_digest,
                }
                if (allocation.resource_specific_bounds.max_cpu_seconds_per_allocation is not None
                        and (record is None or record.engine != "llama_cpp"
                            or type(thread_limit) is not int
                            or getattr(self.model, "supports_per_invocation_thread_limit", False)
                                is not True)):
                    raise GovernedLocalModelResourceError(
                        "cpu_budget_requires_verified_backend_thread_limit")
                for dimension in LocalModelInvocationBudget.__dataclass_fields__:
                    if getattr(request.budget, dimension) > getattr(allocation.resource_specific_bounds, dimension):
                        raise GovernedLocalModelResourceError(f"request_budget_exceeds_allocation:{dimension}")
            except GovernedLocalModelResourceError as exc:
                reasons.append("resource_preflight:" + str(exc).split(":", 1)[0])

        if not any(r for r in reasons if r not in {"simulation_backend"}):
            phase = LifecyclePhase(request.lifecycle_phase) if request.lifecycle_phase in LifecyclePhase._value2member_map_ else self.kernel.phase
            execution_profile = _verified_model_execution_profile(self.model, record)
            admission_metadata: dict[str, Any] = {
                "correlation_id": request.correlation_id,
                "purpose": request.purpose,
                "request_digest": request.request_digest,
            }
            if resource_allocation_binding is not None:
                # Record the exact preflighted entitlement as admission context.
                # The allocator's final_gate below remains authoritative for
                # currentness and durable debit; this binding grants no effect.
                admission_metadata["resource_allocation_binding"] = dict(
                    resource_allocation_binding)
            host_observation = request.linkage.get("host_resource_observation")
            if isinstance(host_observation, Mapping):
                observation_correlation_id = host_observation.get(
                    "observation_correlation_id")
                if isinstance(observation_correlation_id, str):
                    admission_metadata["host_resource_observation_id"] = (
                        observation_correlation_id)
            if execution_profile is not None:
                admission_metadata["model_execution_profile"] = execution_profile
            workload_mode = request.linkage.get("workload_mode")
            workload_evidence = request.linkage.get("workload_evidence")
            if (workload_mode in {"normal", "gaming"}
                    and isinstance(workload_evidence, Mapping)):
                admission_metadata["workload_mode"] = workload_mode
                admission_metadata["workload_evidence"] = dict(workload_evidence)
            cp_req = ControlActionRequest(action_kind="local_model_inference", authority_class=AuthorityClass.LOCAL_MODEL_INFERENCE, actor=request.caller, target_subsystem="governed_local_model_invocation", requested_phase=phase, metadata=admission_metadata)
            decision = self.kernel.admit(cp_req)
            admission_decision_record = self.kernel.recorded_decision_payload(decision)
            decision_payload = (dict(admission_decision_record)
                if admission_decision_record is not None else {})
            admitted_ref = decision.admission_decision_ref
            if admission_decision_record is None:
                reasons += ["admission_decision_not_recorded", *list(decision.reason_codes)]
                status = "admission_unrecorded"
            elif not decision.allowed: reasons += list(decision.reason_codes); status = _status_for_denial(decision.outcome.value)
            else:
                invocation_lock_acquired = self._active_invocation_lock.acquire(
                    blocking=False)
                if not invocation_lock_acquired:
                    with self._active_state_lock:
                        preload_in_progress = self._active_residency_preload_event is not None
                    if preload_in_progress:
                        invocation_lock_acquired = self._active_invocation_lock.acquire(
                            timeout=min(10.0, request.budget.timeout_seconds))
                if not invocation_lock_acquired:
                    status = "backend_failure"
                    reasons.append("backend_failure:RuntimeError")
                if resource_context is not None:
                    if invocation_lock_acquired:
                        try:
                            attempt_id = resource_context.allocator.final_gate(
                                allocation=resource_context.allocation,
                                principal=resource_context.principal,
                                authenticated=resource_context.authenticated,
                                current=resource_context.current,
                                policy=resource_context.policy,
                                current_time=resource_context.clock(),
                                durable_attempt_nonce=resource_context.durable_attempt_nonce,
                                requested_timeout_seconds=request.budget.timeout_seconds,
                                max_backend_threads=(thread_limit
                                    if type(thread_limit) is int else None))
                        except GovernedLocalModelResourceError as exc:
                            status = "resource_denied"; reasons.append("resource_gate:" + str(exc).split(":", 1)[0])
                        except Exception:
                            self._active_invocation_lock.release()
                            invocation_lock_acquired = False
                            raise
                if invocation_lock_acquired and (resource_context is None or attempt_id is not None):
                    try:
                        self.invocation_counts[request.correlation_id] = self.invocation_counts.get(request.correlation_id, 0) + 1
                        generation: dict[str, Any] = {"max_new_tokens": min(request.budget.max_new_tokens, int(record.generation_ceilings.get("max_new_tokens", request.budget.max_new_tokens))) if record else request.budget.max_new_tokens, "temperature": 0 if request.purpose in {"genesis_proposal_advice", "discernment_judgment", "local_model_commissioning_smoke", "resident_developmental_retrieval_cognition", INTERVENTION_PURPOSE, MODEL_REPLACEMENT_PURPOSE, ROOTLESS_EXPERIMENTAL_PURPOSE, ROOTLESS_EXPERIMENTAL_EPISTEMIC_PURPOSE} else None, "structured_output_schema": dict(request.structured_output_schema) if request.structured_output_schema is not None else None, "use_model_chat_template": request.purpose == ROOTLESS_EXPERIMENTAL_EPISTEMIC_PURPOSE}
                        if thread_limit is not None:
                            generation["max_backend_threads"] = thread_limit
                        if "ollama_keep_alive" in request.linkage:
                            generation["keep_alive"] = keep_alive_override
                        if on_content_chunk is not None:
                            generation["on_content_chunk"] = on_content_chunk
                        gen_kwargs: dict[str, Any] = {k: v for k, v in generation.items() if v is not None}
                        if pre_effect_guard is not None:
                            try:
                                guard_result = pre_effect_guard()
                                if guard_result is not None:
                                    if not isinstance(guard_result, Mapping):
                                        raise ValueError(
                                            "pre_effect_guard_evidence_invalid")
                                    encoded_guard = json.dumps(dict(guard_result),
                                        sort_keys=True, ensure_ascii=False,
                                        separators=(",", ":"), allow_nan=False).encode("utf-8")
                                    if len(encoded_guard) > 65_536:
                                        raise ValueError(
                                            "pre_effect_guard_evidence_over_bound")
                                    pre_effect_guard_evidence = dict(guard_result)
                            except Exception:
                                if resource_context is not None and attempt_id is not None:
                                    resource_context.allocator.reconcile_not_begun(resource_context.allocation, attempt_id, observed_at=resource_context.clock())
                                raise
                        latest_identity = getattr(self.model, "active_identity", None)
                        if (identity is not None and
                                (latest_identity is None
                                 or request.active_model_identity != latest_identity.to_dict())):
                            if resource_context is not None and attempt_id is not None:
                                resource_context.allocator.reconcile_not_begun(
                                    resource_context.allocation, attempt_id,
                                    observed_at=resource_context.clock())
                            self._active_invocation_lock.release()
                            invocation_lock_acquired = False
                            raise RuntimeError("active_model_request_identity_mismatch")
                        if resource_context is not None and attempt_id is not None:
                            resource_context.allocator.record_backend_entry(
                                resource_context.allocation, attempt_id,
                                observed_at=resource_context.clock())
                            backend_entered = True
                        active_release_event = threading.Event()
                        with self._active_state_lock:
                            self._active_release_event = active_release_event
                            self._active_invocation_request_reference = {
                                "request_id": request.request_id,
                                "request_digest": request.request_digest,
                                "correlation_id": request.correlation_id,
                            }
                            self._active_cancel_reason = None
                            self._active_cancel_admission_ref = None
                            self._active_cancel_admission_decision = None
                            self._active_cancel_admission_record = None
                            self._active_cancel_confirmed = False
                        # Ollama supports an event check around connection setup, closing the
                        # race where disconnect lands just before the HTTP request is installed.
                        if getattr(identity, "engine", None) == "ollama":
                            gen_kwargs["_cancel_event"] = active_release_event
                        lock_release_guard = threading.Lock()
                        lock_released = False
                        def _release_invocation_lock() -> None:
                            nonlocal lock_released
                            with lock_release_guard:
                                if not lock_released:
                                    lock_released = True
                                    self._active_invocation_lock.release()
                        def _call_model() -> tuple[str, Mapping[str, Any] | None]:
                            try:
                                return _call_model_inner()
                            finally:
                                _release_invocation_lock()
                        def _call_model_inner() -> tuple[str, Mapping[str, Any] | None]:
                            inference_attempted.set()
                            metadata_generator = getattr(self.model, "generate_governed_with_metadata", None)
                            if callable(metadata_generator):
                                response = metadata_generator(request.prompt, **gen_kwargs)
                                if (isinstance(response, tuple) and len(response) == 2
                                        and isinstance(response[0], str)
                                        and (response[1] is None or isinstance(response[1], Mapping))):
                                    return response[0], response[1]
                                raise ValueError("backend_completion_response_invalid")
                            governed_generate = getattr(self.model, "generate_governed", None)
                            if governed_generate is not None:
                                return cast(str, governed_generate(request.prompt, **gen_kwargs)), None
                            try: return cast(str, self.model.generate(request.prompt, **gen_kwargs)), None
                            except TypeError:
                                if "max_backend_threads" in gen_kwargs:
                                    raise
                                return cast(str, self.model.generate(request.prompt)), None
                        executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
                        shutdown_without_wait = False
                        try:
                            future = executor.submit(_call_model)
                        except Exception:
                            _release_invocation_lock()
                            invocation_lock_acquired = False
                            with self._active_state_lock:
                                if self._active_release_event is active_release_event:
                                    self._active_release_event = None
                            raise
                        def _backend_future_done(_future: Any) -> None:
                            _release_invocation_lock()
                            self._mark_backend_quiescent(active_release_event)
                        future.add_done_callback(_backend_future_done)
                        invocation_lock_acquired = False
                        try:
                            output, backend_completion = future.result(timeout=max(float(request.budget.timeout_seconds), 0.001))
                        except concurrent.futures.TimeoutError as exc:
                            with self._active_state_lock:
                                self._active_cancel_reason = "timeout"
                                active_release_event.set()
                            cancel = getattr(self.model, "cancel_pending_generation", None)
                            requested = False
                            cancellation_hook_available = callable(cancel)
                            if callable(cancel):
                                try: requested = cancel() is True
                                except Exception: pass
                            observation_reader = getattr(self.model,
                                "take_cancelled_generation_resource_observation", None)
                            if callable(observation_reader):
                                try:
                                    sampled = observation_reader()
                                except Exception:
                                    sampled = None
                                if (requested and _valid_backend_resource_observation(sampled,
                                        expected_source="parent_sampled_exact_runtime_worker")):
                                    cancellation_resource_observation = dict(sampled)
                            future.cancel()
                            try: future.result(timeout=0.5)
                            except concurrent.futures.CancelledError: pass
                            except concurrent.futures.TimeoutError: pass
                            except Exception: pass
                            if future.done(): reasons.append("timeout_worker_terminated")
                            elif requested: reasons.append("timeout_cancellation_unconfirmed")
                            elif cancellation_hook_available: reasons.append("timeout_worker_cancellation_failed")
                            else: reasons.append("timeout_worker_cancellation_unavailable")
                            executor.shutdown(wait=False, cancel_futures=True)
                            shutdown_without_wait = True
                            raise TimeoutError() from exc
                        finally:
                            if not shutdown_without_wait:
                                executor.shutdown(wait=True, cancel_futures=True)
                                self._mark_backend_quiescent(active_release_event)
                            elif future.done():
                                self._mark_backend_quiescent(active_release_event)
                        if backend_completion is not None:
                            if not validate_backend_completion_observation(backend_completion):
                                raise ValueError("backend_completion_observation_invalid")
                            if backend_completion.get("token_limit_reached") is True:
                                truncated = True
                                reasons.append("backend_token_limit_reached")
                        generated_output = output
                        if post_effect_guard is not None:
                            try: post_effect_guard()
                            except Exception:
                                output = None; status = "serving_lifetime_stale_after_generation"; reasons.append("post_effect_currentness_failed")
                        if output is not None and len(output.encode("utf-8")) > request.budget.max_output_chars:
                            output = output.encode("utf-8")[:request.budget.max_output_chars].decode("utf-8", "ignore"); truncated = True; reasons.append("output_oversized")
                        if output is None: pass
                        elif not output.strip(): reasons.append("empty_output"); status = "degraded_fallback"; fallback = True
                        elif request.purpose == "genesis_proposal_advice" and not self._valid_genesis_advice(output): reasons.append("output_malformed"); status = "output_malformed"
                        elif request.purpose == "discernment_judgment" and not self._valid_discernment_judgment(output, request): reasons.append("output_malformed"); status = "output_malformed"
                        else: status = "admitted_simulation" if record and record.engine in {"null", "echo"} else "admitted_completed"
                    except LocalModelInvocationDeferred as exc:
                        status = "deferred"
                        reasons.extend(["runtime_resource_admission_deferred",
                            exc.reason_code])
                    except TimeoutError: status = "timeout"; reasons.append("timeout")
                    except GovernedLocalModelResourceError as exc: status = "resource_custody_failure"; reasons.append("resource_transition:" + str(exc).split(":", 1)[0])
                    except Exception as exc:
                        if active_release_event is not None and active_release_event.is_set():
                            status = "cancelled"
                            with self._active_state_lock:
                                cancel_reason = self._active_cancel_reason
                                cancellation_admission_ref = self._active_cancel_admission_ref
                                cancellation_admission_decision = (
                                    dict(self._active_cancel_admission_decision)
                                    if self._active_cancel_admission_decision is not None
                                    else None)
                                cancellation_admission_record = (
                                    dict(self._active_cancel_admission_record)
                                    if self._active_cancel_admission_record is not None
                                    else None)
                                cancellation_confirmed = self._active_cancel_confirmed
                            reasons.append({"workload_transition": "cancelled_for_workload_transition",
                                "client_disconnect": "cancelled_by_client_disconnect",
                                "timeout": "cancelled_after_timeout"}.get(cancel_reason or "unknown",
                                    "cancelled_by_runtime"))
                            observation_reader = getattr(self.model,
                                "take_cancelled_generation_resource_observation", None)
                            if cancellation_confirmed and callable(observation_reader):
                                try:
                                    sampled = observation_reader()
                                except Exception:
                                    sampled = None
                                if _valid_backend_resource_observation(sampled,
                                        expected_source="parent_sampled_exact_runtime_worker"):
                                    cancellation_resource_observation = dict(sampled)
                        elif str(exc) == "active_model_request_identity_mismatch":
                            status = "backend_failure"
                            reasons.append("active_model_request_identity_mismatch")
                        else:
                            status = "backend_failure"
                            diagnostic_code = getattr(exc, "diagnostic_code", None)
                            if diagnostic_code in OLLAMA_BACKEND_DIAGNOSTICS:
                                reasons.append(f"backend_failure:{diagnostic_code}")
                            else:
                                reasons.append(f"backend_failure:{exc.__class__.__name__}")
                if invocation_lock_acquired:
                    self._active_invocation_lock.release()
                    invocation_lock_acquired = False
        if status == "blocked_invalid" and not reasons: reasons.append("blocked_invalid")
        if status not in {"cancelled", "timeout"}:
            cancellation_resource_observation = None
        effect_occurred = inference_attempted.is_set()
        receipt_output = generated_output if generated_output is not None else output
        actual_generation_parameters = ({key: value for key, value in gen_kwargs.items()
            if key not in {"on_content_chunk", "_cancel_event"}} if "gen_kwargs" in locals() else {})
        cancellation_delegates = (cancellation_admission_decision.get(
            "delegated_outcomes") if isinstance(cancellation_admission_decision, Mapping)
            else None)
        cancellation_governor = (cancellation_delegates.get("runtime_governor")
            if isinstance(cancellation_delegates, Mapping) else None)
        cancellation_has_governor_evidence = (
            isinstance(cancellation_governor, Mapping)
            and isinstance(cancellation_governor.get("evidence_refs"), Mapping))
        cancellation_preemption_ref = _cancellation_preemption_reference(
            cancellation_admission_decision,
            admission_reference=cancellation_admission_ref,
            request=request.to_receipt_request_dict())
        receipt_schema = (INVOCATION_RECEIPT_SCHEMA_V10
            if (status == "cancelled" and cancellation_preemption_ref is not None)
            else INVOCATION_RECEIPT_SCHEMA_V9
            if (status == "cancelled" and cancellation_admission_ref is not None
                and cancellation_has_governor_evidence)
            else INVOCATION_RECEIPT_SCHEMA_V8
            if admitted_ref is not None
            else INVOCATION_RECEIPT_SCHEMA_V7
                if cancellation_admission_ref is not None
            else INVOCATION_RECEIPT_SCHEMA_V5
                if cancellation_resource_observation is not None
            else INVOCATION_RECEIPT_SCHEMA_V3 if backend_completion is not None
            else INVOCATION_RECEIPT_SCHEMA)
        receipt = LocalModelInvocationReceipt(request=request.to_receipt_request_dict(), status=status, reason_codes=tuple(reasons or ["completed"]), output_text=output, output_digest=digest_payload({"output": receipt_output}) if receipt_output is not None else None, output_size_bytes=len((receipt_output or "").encode("utf-8")), generation_config={**request.budget.to_dict(), "actual_generation_parameters": actual_generation_parameters}, admission_decision_ref=admitted_ref, purpose=request.purpose, latency_ms=int((time.monotonic()-started)*1000), output_truncated=truncated, fallback_occurred=fallback, effects={"local_model_inference": effect_occurred, **FORBIDDEN_EFFECTS}, observed_at=datetime.now(timezone.utc).isoformat(), schema_version=receipt_schema, backend_completion=backend_completion, cancellation_admission_decision_ref=cancellation_admission_ref, cancellation_resource_observation=cancellation_resource_observation, cancellation_admission_decision=cancellation_admission_decision, cancellation_admission_record=cancellation_admission_record, admission_decision_record=admission_decision_record, cancellation_preemption_ref=cancellation_preemption_ref)
        if persist:
            try:
                self._persist(request, receipt, decision_payload,
                    include_output=include_output_in_receipt)
                receipt_persistence_confirmed = True
            except Exception as exc:
                if backend_entered:
                    raise LocalModelPostEffectCustodyError(
                        receipt_id=receipt.receipt_id, receipt_digest=receipt.receipt_digest,
                        invocation_status=receipt.status, failure_phase="invocation_receipt_publication",
                        receipt_persistence_confirmed=False,
                        resource_linkage_persistence_confirmed=resource_linkage_persistence_confirmed) from exc
                raise
        if resource_context is not None and attempt_id is not None and backend_entered:
            try:
                backend_resource_observation: Mapping[str, object] | None = (
                    cancellation_resource_observation)
                if (isinstance(backend_completion, Mapping)
                        and backend_completion.get("schema_version") ==
                            LLAMA_COMPLETION_OBSERVATION_SCHEMA_V3
                        and validate_backend_completion_observation(backend_completion)):
                    backend_metrics = backend_completion.get("invocation_resources")
                    if isinstance(backend_metrics, Mapping):
                        backend_resource_observation = {
                            "schema_version": (
                                "sentientos.governed_local_model_backend_resource_observation:v1"),
                            "backend": "llama_cpp",
                            "observation_source": "exact_runtime_worker_process",
                            "user_cpu_seconds": backend_metrics.get("user_cpu_seconds"),
                            "system_cpu_seconds": backend_metrics.get("system_cpu_seconds"),
                            "wall_seconds": backend_metrics.get("wall_seconds"),
                            "process_peak_rss_bytes": backend_metrics.get(
                                "process_peak_rss_bytes"),
                        }
                measurement = resource_context.allocator.measurement(
                    resource_context.allocation, generation_attempted=True, call_units_consumed=1,
                    generated_output_size_bytes=(len(generated_output.encode("utf-8"))
                        if generated_output is not None else None),
                    returned_output_size_bytes=(len(output.encode("utf-8"))
                        if output is not None else None),
                    output_truncated=truncated, latency_ms=receipt.latency_ms,
                    invocation_outcome=status,
                    backend_resource_observation=backend_resource_observation)
                state = ("measured_timeout" if status == "timeout" else
                    "measured_backend_failure" if status == "backend_failure" else
                    "measured_cancelled" if status == "cancelled" else
                    "measured_completed")
                measured = resource_context.allocator.append_receipt(
                    resource_context.allocation, attempt_id, state=state,
                    observed_at=resource_context.clock(), measurement=measurement)
                reconciled = resource_context.allocator.append_receipt(
                    resource_context.allocation, attempt_id, state="reconciled",
                    observed_at=resource_context.clock(), measurement=measurement,
                    effect_receipt_digest=receipt.receipt_digest)
            except Exception as exc:
                raise LocalModelPostEffectCustodyError(
                    receipt_id=receipt.receipt_id, receipt_digest=receipt.receipt_digest,
                    invocation_status=receipt.status, failure_phase="resource_ledger_reconciliation",
                    receipt_persistence_confirmed=receipt_persistence_confirmed,
                    resource_linkage_persistence_confirmed=False) from exc
            try:
                receipt = replace(receipt,
                    resource_allocation_digest=resource_context.allocation.allocation_digest,
                    resource_attempt_id=attempt_id,
                    resource_consumption_receipt_digests=(measured.receipt_digest,
                        reconciled.receipt_digest))
                receipt = replace(receipt, resource_linkage_digest=digest_payload({
                    "receipt_digest": receipt.receipt_digest,
                    "allocation_digest": receipt.resource_allocation_digest,
                    "attempt_id": receipt.resource_attempt_id,
                    "consumption_receipt_digests": receipt.resource_consumption_receipt_digests}))
            except Exception as exc:
                raise LocalModelPostEffectCustodyError(
                    receipt_id=receipt.receipt_id, receipt_digest=receipt.receipt_digest,
                    invocation_status=receipt.status, failure_phase="resource_linkage_construction",
                    receipt_persistence_confirmed=receipt_persistence_confirmed,
                    resource_linkage_persistence_confirmed=False) from exc
            if persist:
                try:
                    self._persist(request, receipt, decision_payload,
                        include_output=include_output_in_receipt)
                    resource_linkage_persistence_confirmed = True
                except Exception as exc:
                    raise LocalModelPostEffectCustodyError(
                        receipt_id=receipt.receipt_id, receipt_digest=receipt.receipt_digest,
                        invocation_status=receipt.status, failure_phase="resource_linkage_publication",
                        receipt_persistence_confirmed=True,
                        resource_linkage_persistence_confirmed=False) from exc
        if self._evidence_sink is not None:
            try:
                self._evidence_sink(receipt.to_dict(include_output=False))
            except Exception as exc:
                if backend_entered:
                    raise LocalModelPostEffectCustodyError(
                        receipt_id=receipt.receipt_id, receipt_digest=receipt.receipt_digest,
                        invocation_status=receipt.status, failure_phase="observational_evidence_sink",
                        receipt_persistence_confirmed=receipt_persistence_confirmed,
                        resource_linkage_persistence_confirmed=resource_linkage_persistence_confirmed) from exc
                raise
        if persist and pre_effect_guard_evidence is not None:
            try:
                self._persist_pre_effect_guard_evidence(receipt=receipt,
                    request=request, evidence=pre_effect_guard_evidence)
            except Exception as exc:
                if backend_entered:
                    raise LocalModelPostEffectCustodyError(
                        receipt_id=receipt.receipt_id,
                        receipt_digest=receipt.receipt_digest,
                        invocation_status=receipt.status,
                        failure_phase="pre_effect_guard_evidence_publication",
                        receipt_persistence_confirmed=receipt_persistence_confirmed,
                        resource_linkage_persistence_confirmed=(
                            resource_linkage_persistence_confirmed)) from exc
                raise
        return receipt

    def _record_for(self, model_id: str) -> LocalModelAuthorityRecord | None:
        return next((r for r in self.authority_map.records if r.model_id == model_id), None)

    def _persist(self, request: LocalModelInvocationRequest, receipt: LocalModelInvocationReceipt, decision: Mapping[str, Any], *, include_output: bool) -> None:
        atomic_write_json(self.runtime_root / "requests" / f"{request.request_id}.json", request.to_receipt_request_dict())
        if decision: atomic_write_json(self.runtime_root / "decisions" / f"{request.request_id}.json", dict(decision))
        atomic_write_json(self.runtime_root / "receipts" / f"{receipt.receipt_id}.json", receipt.to_dict(include_output=include_output))

    def _persist_pre_effect_guard_evidence(self, *,
            receipt: LocalModelInvocationReceipt,
            request: LocalModelInvocationRequest,
            evidence: Mapping[str, Any]) -> None:
        semantic = {"schema_version":
                "sentientos.local_model_pre_effect_guard_evidence:v1",
            "receipt_id": receipt.receipt_id,
            "receipt_digest": receipt.receipt_digest,
            "request_id": request.request_id,
            "request_digest": request.request_digest,
            "guard_evidence": dict(evidence)}
        digest = digest_payload(semantic)
        payload = {**semantic, "evidence_digest": digest}
        path = self.runtime_root / "pre_effect_guard_evidence" / (
            f"{receipt.receipt_id}.json")
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            existing = None
        if existing is not None:
            if existing != payload:
                raise ValueError("pre_effect_guard_evidence_identity_collision")
            return
        atomic_write_json(path, payload)

    @staticmethod
    def _valid_genesis_advice(text: str) -> bool:
        try: data = json.loads(text)
        except json.JSONDecodeError: return False
        if not isinstance(data, Mapping): return False
        required = {"objective_refinement", "proposed_directives", "testing_requirements", "rationale", "capability_interpretation"}
        if not required.issubset(data): return False
        blob = json.dumps(data).lower()
        forbidden = ["import ", "subprocess", "shell", "git ", "openai", "huggingface", "http://", "https://", "adoptionrite", "specbinder", "write_file", "memory"]

        try:
            from .genesis_model_advice import parse_advice_output
            payload, reasons = parse_advice_output(text)
            return payload is not None and not reasons
        except Exception:
            return not any(item in blob for item in forbidden)

    @staticmethod
    def _valid_discernment_judgment(text: str, request: LocalModelInvocationRequest) -> bool:
        try:
            from .discernment_participant import validate_judgment_output
            validate_judgment_output(
                json.loads(text),
                allowed_observation_namespace=str(request.linkage.get("allowed_observation_namespace") or ""),
                expected_proposition=str(request.linkage.get("proposition") or ""),
            )
            return True
        except (TypeError, ValueError, json.JSONDecodeError):
            return False
