# mypy: disable-error-code="no-untyped-call,var-annotated,dict-item,arg-type"
"""Admitted, bounded read-only host resource observation runtime.

This module composes existing safe collectors, resource pressure evaluation, and
proposal-only policy receipts. It never mutates host state and never grants
fulfillment, adoption, privilege, Git, repository, model, network, or actuation
authority.
"""
from __future__ import annotations

import concurrent.futures as cf
import hashlib, json, math, os, platform, re, tempfile, time
import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from sentientos.control_plane_kernel import AuthorityClass, ControlActionRequest, ControlActionDecision, ControlPlaneKernel, get_control_plane_kernel
from sentientos.host_collectors import HostCollectorResult, collect_cpu_observation, collect_disk_observation, collect_fan_pwm_observation, collect_memory_observation, collect_network_interface_observation, collect_nvidia_gpu_observation, collect_platform_observation, collect_process_observation, collect_service_manager_observation, collect_thermal_sensor_observation, validate_host_collector_result
from sentientos.host_resource_governor import HostResourcePressureReport, HostResourceTelemetrySnapshot, build_host_resource_telemetry_from_collector_results, evaluate_host_resource_pressure, host_resource_report_digest, summarize_host_resource_pressure, validate_host_resource_pressure_report
from sentientos.host_resource_policy import HostResourcePolicyDecision, HostResourceProposalReceipt, build_host_resource_proposal_receipts, evaluate_host_resource_policy, host_resource_policy_decision_digest, host_resource_policy_decision_from_dict, summarize_host_resource_policy_decision, summarize_host_resource_proposal_receipt, validate_host_resource_policy_decision, validate_host_resource_proposal_receipt
from sentientos.governed_local_model_resource_allocation import GovernedLocalModelResourceLedger
from sentientos.world_state_board import WorldStateSourceKind, digest, record_digest
from sentientos.local_runtime_provisioning import semantic_digest

SCHEMA_VERSION = "host_resource_observation_runtime.v1"
RESOURCE_CONSUMPTION_WORLD_STATE_SCHEMA = "sentientos.resource_consumption_world_state_record:v2"
CollectorCallable = Callable[..., HostCollectorResult]
STATUSES = {"available", "partial", "unavailable", "error", "timeout", "invalid", "unsupported", "skipped"}
FORBIDDEN_TEXT = re.compile(r"([A-Za-z]:\\\\|/home/|/tmp/|/workspace/|SENTIENTOS_|TOKEN|PASSWORD|SECRET|Traceback|cmdline|environ|[0-9a-f]{2}(:[0-9a-f]{2}){5})", re.I)
MAX_RETAINED_OBSERVATION_EPOCHS = 128
MAX_HOST_COLLECTOR_RESULT_BYTES = 65_536
HOST_RESOURCE_EVIDENCE_MAX_AGE_SECONDS = 15.0
_RESOURCE_ENTITLEMENT_OBSERVATION_V1_FIELDS = {
    "schema_version", "allocation_id", "allocation_digest", "allocator_id",
    "resource_kind", "policy_digest", "policy_epoch", "principal_binding_digest",
    "remaining_call_entitlement", "checked_at", "observation_id",
    "observation_digest",
}
_RESOURCE_ENTITLEMENT_OBSERVATION_V2_FIELDS = (
    _RESOURCE_ENTITLEMENT_OBSERVATION_V1_FIELDS
    | {"entitlement_status", "invalidation_reason_code"})
_SERVING_RESOURCE_ENTITLEMENT_BINDING_V1_FIELDS = {
    "schema_version", "binding_scope", "allocation_id", "allocation_digest",
    "allocator_id", "resource_kind", "policy_digest", "policy_epoch",
    "principal_binding_digest", "remaining_call_entitlement", "checked_at",
}
_SERVING_RESOURCE_ENTITLEMENT_BINDING_V2_FIELDS = (
    _SERVING_RESOURCE_ENTITLEMENT_BINDING_V1_FIELDS | {"max_gpu_layers"})


def _resource_entitlement_observation_shape_valid(
        value: Mapping[str, Any], trigger_kind: object) -> bool:
    schema = value.get("schema_version")
    remaining = value.get("remaining_call_entitlement")
    if set(value) == _RESOURCE_ENTITLEMENT_OBSERVATION_V1_FIELDS:
        return (schema ==
                "sentientos.governed_local_model_resource_entitlement_observation:v1"
            and trigger_kind == "call_entitlement_exhausted"
            and type(remaining) is int and remaining == 0)
    if (set(value) != _RESOURCE_ENTITLEMENT_OBSERVATION_V2_FIELDS
            or schema !=
                "sentientos.governed_local_model_resource_entitlement_observation:v2"
            or type(remaining) is not int or remaining < 0):
        return False
    if trigger_kind == "call_entitlement_exhausted":
        return (value.get("entitlement_status") == "exhausted"
            and remaining == 0
            and value.get("invalidation_reason_code") is None)
    if trigger_kind == "resource_entitlement_invalidated":
        return (value.get("entitlement_status") == "invalidated"
            and value.get("invalidation_reason_code") in {
                "allocation_expired", "policy_expired", "currentness_stale",
                "principal_expired", "allocation_not_current"})
    return False


def _serving_resource_entitlement_binding_shape_valid(
        value: Mapping[str, Any]) -> bool:
    schema = value.get("schema_version")
    if (schema == "sentientos.governed_local_model_serving_entitlement_binding:v1"
            and set(value) == _SERVING_RESOURCE_ENTITLEMENT_BINDING_V1_FIELDS):
        return True
    if (schema != "sentientos.governed_local_model_serving_entitlement_binding:v2"
            or set(value) != _SERVING_RESOURCE_ENTITLEMENT_BINDING_V2_FIELDS):
        return False
    max_gpu_layers = value.get("max_gpu_layers")
    return (max_gpu_layers is None
        or (type(max_gpu_layers) is int and 0 <= max_gpu_layers <= 256))


def summarize_gpu_telemetry_source(result: HostCollectorResult) -> dict[str, Any]:
    """Retain the collector's attribution scope without implying process control."""
    values = result.values if isinstance(result.values, Mapping) else {}
    sample_scope = values.get("sample_scope")
    if not isinstance(sample_scope, str) or not sample_scope or len(sample_scope) > 128:
        sample_scope = "unspecified"
    attribution = values.get("per_process_attribution_available")
    if type(attribution) is not bool:
        attribution = None
    return {"collector_id": result.collector_id, "status": result.status,
        "source": result.source[:128], "sample_scope": sample_scope,
        "per_process_attribution_available": attribution}


def gpu_telemetry_complete(results: Sequence[HostCollectorResult]) -> bool:
    """Require both load and VRAM readings for every enumerated NVIDIA adapter."""
    gpu_results = [result for result in results
        if isinstance(result, HostCollectorResult)
        and result.collector_id == "nvidia_gpu"]
    if len(gpu_results) != 1:
        return False
    result = gpu_results[0]
    values = result.values if isinstance(result.values, Mapping) else {}
    devices = values.get("devices")
    device_count = values.get("device_count")
    if (not isinstance(devices, (list, tuple)) or not devices
            or type(device_count) is not int or device_count != len(devices)):
        return False
    source = result.source.casefold()
    # NVML knows the physical count even when opening one device handle fails.
    # The nvidia-smi fallback enumerates its queried rows directly.
    nvml_source = "nvml" in source
    nvidia_smi_source = source == "nvidia-smi:device-wide-query"
    if nvml_source:
        enumerated_count = values.get("enumerated_device_count")
        if (type(enumerated_count) is not int
                or enumerated_count != device_count):
            return False
    device_indices: list[int] = []
    for device in devices:
        if not isinstance(device, Mapping):
            return False
        if "index" in device:
            index = device.get("index")
            if type(index) is not int or index < 0:
                return False
            device_indices.append(index)
        missing = device.get("unavailable_measurements", ())
        if (not isinstance(missing, (list, tuple, set))
                or any(not isinstance(item, str) for item in missing)
                or any(item in {"utilization", "memory"} for item in missing)):
            return False
        for key in ("gpu_utilization_percent", "vram_utilization_percent"):
            sample = device.get(key)
            if (isinstance(sample, bool) or not isinstance(sample, (int, float))
                    or not math.isfinite(float(sample))
                    or not 0 <= float(sample) <= 100):
                return False
    if ((nvml_source or nvidia_smi_source)
            and len(device_indices) != len(devices)):
        return False
    if device_indices and len(set(device_indices)) != len(device_indices):
        return False
    if nvml_source and set(device_indices) != set(range(device_count)):
        return False
    return result.status in {"available", "partial"}


def _resource_release_reason_codes_valid(value: object) -> bool:
    if not isinstance(value, (list, tuple)) or len(value) > 64:
        return False
    return all(isinstance(reason, str) and reason and len(reason) <= 128
        for reason in value)


def _resource_release_checks_valid(value: object) -> bool:
    return (isinstance(value, (list, tuple))
        and len(value) <= 128
        and all(isinstance(check, str) and check and len(check) <= 128
            for check in value))


def _game_recovery_hold_release_linkage(
        hold: Mapping[str, Any],
        release_receipts: Sequence[Mapping[str, Any]] | None
        ) -> tuple[str, str | None]:
    if release_receipts is None:
        return "not_requested", None
    reference = hold.get("release_admission_decision_ref")
    matches = [receipt for receipt in release_receipts
        if receipt.get("release_admission_decision_ref") == reference]
    if not matches:
        return "missing", None
    if len(matches) != 1:
        return "ambiguous", None
    receipt = matches[0]
    observation = receipt.get("resource_observation")
    admission = receipt.get("release_admission_record")
    hold_admission = hold.get("release_admission_record")
    model_digest = receipt.get("model_identity_digest")
    if isinstance(model_digest, str):
        model_digest = model_digest.removeprefix("sha256:")
    linked = (
        receipt.get("trigger_kind") == "idle_game_performance_gpu_residency"
        and receipt.get("status") in {"worker_closed", "release_effect_unconfirmed"}
        and receipt.get("serving_session_id") == hold.get("serving_session_id")
        and model_digest == hold.get("model_identity_digest")
        and isinstance(admission, Mapping)
        and isinstance(hold_admission, Mapping)
        and dict(admission) == dict(hold_admission)
        and isinstance(observation, Mapping)
        and observation.get("game_performance_source_id") == hold.get("game_source_id")
        and observation.get("game_performance_generation_id") == hold.get(
            "game_generation_id")
        and observation.get("game_performance_observed_at") == hold.get(
            "game_pressure_observed_at"))
    return ("verified", str(receipt.get("receipt_id"))) if linked else (
        "mismatched", None)


_DIGEST_BOUND_INVOCATION_RECEIPT_SCHEMAS = frozenset({
    "sentientos.local_model_invocation_receipt:v2",
    "sentientos.local_model_invocation_receipt:v3",
    "sentientos.local_model_invocation_receipt:v4",
    "sentientos.local_model_invocation_receipt:v5",
    "sentientos.local_model_invocation_receipt:v6",
    "sentientos.local_model_invocation_receipt:v7",
    "sentientos.local_model_invocation_receipt:v8",
    "sentientos.local_model_invocation_receipt:v9",
    "sentientos.local_model_invocation_receipt:v10",
})


def _invocation_receipt_event_time_posture(invocation: Mapping[str, Any]) -> str:
    observed_at = invocation.get("observed_at")
    if not isinstance(observed_at, str):
        return "historical_invocation_time_unknown"
    if invocation.get("schema_version") in _DIGEST_BOUND_INVOCATION_RECEIPT_SCHEMAS:
        return "invocation_receipt_created_at_semantic_digest_bound"
    return "invocation_receipt_observed_at_unbound_metadata"

@dataclass(frozen=True)
class HostObservationBudget:
    max_collectors: int = 10
    per_collector_timeout_seconds: float = 1.0
    total_deadline_seconds: float = 5.0
    max_workers: int = 4
    retry_count: int = 0
    max_serialized_result_bytes: int = 65536
    def to_dict(self) -> dict[str, Any]: return asdict(self)

@dataclass(frozen=True)
class HostObservationCollectorSpec:
    collector_id: str
    required: bool
    supported_platforms: tuple[str, ...]
    order: int
    function: CollectorCallable = field(compare=False, repr=False)
    description: str = "read-only telemetry"
    def to_dict(self) -> dict[str, Any]:
        return {"collector_id": self.collector_id, "required": self.required, "supported_platforms": self.supported_platforms, "order": self.order, "description": self.description}

@dataclass(frozen=True)
class HostObservationPlan:
    plan_id: str
    budget: HostObservationBudget
    collectors: tuple[HostObservationCollectorSpec, ...]
    semantic_digest: str
    authority_class: str = AuthorityClass.OBSERVATION.value
    effect_authority: bool = False
    def to_dict(self) -> dict[str, Any]:
        return {"plan_id": self.plan_id, "semantic_digest": self.semantic_digest, "budget": self.budget.to_dict(), "collectors": [c.to_dict() for c in self.collectors], "authority_class": self.authority_class, "effect_authority": False, "does_not_mutate_host": True}

@dataclass(frozen=True)
class HostObservationEpoch:
    epoch_id: str
    correlation_id: str
    plan_id: str
    admission_decision_ref: str
    admission_outcome: str
    results: tuple[HostCollectorResult, ...]
    status_counts: Mapping[str, int]
    required_failed: tuple[str, ...]
    optional_failed: tuple[str, ...]
    timed_out_collectors: tuple[str, ...]
    validation_findings: tuple[str, ...]
    semantic_digest: str
    observed_at: str
    collectors_called: int
    effect_authority: bool = False
    def to_dict(self) -> dict[str, Any]: return asdict(self)

@dataclass(frozen=True)
class HostResourceRuntimeEvaluation:
    evaluation_id: str
    plan: HostObservationPlan
    epoch: HostObservationEpoch
    snapshot: HostResourceTelemetrySnapshot
    pressure_report: HostResourcePressureReport
    policy_decision: HostResourcePolicyDecision
    proposal_receipts: tuple[HostResourceProposalReceipt, ...]
    validation_findings: tuple[str, ...]
    semantic_digest: str
    no_effect_authority: bool = True
    def to_dict(self) -> dict[str, Any]: return asdict(self)

@dataclass(frozen=True)
class HostResourceRuntimeReceipt:
    receipt_id: str
    evaluation_id: str
    bundle_digest: str
    artifact_root: str
    artifact_paths: Mapping[str, str]
    semantic_digest: str
    no_effect_authority: bool = True
    repository_mutation_performed: bool = False
    host_mutation_performed: bool = False
    def to_dict(self) -> dict[str, Any]: return asdict(self)

@dataclass(frozen=True)
class HostResourceRuntimeValidationResult:
    ok: bool
    findings: tuple[str, ...] = ()


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, default=lambda x: asdict(x) if hasattr(x, "__dataclass_fields__") else str(x))

def _id(prefix: str, value: Any) -> str: return prefix + hashlib.sha256(canonical_json(value).encode()).hexdigest()[:24]

def _now() -> str: return datetime.now(timezone.utc).isoformat()

def default_collector_specs() -> tuple[HostObservationCollectorSpec, ...]:
    allp = ("linux", "darwin", "windows", "unknown")
    return tuple(sorted((
        HostObservationCollectorSpec("platform", True, allp, 10, collect_platform_observation),
        HostObservationCollectorSpec("disk", True, allp, 20, collect_disk_observation),
        HostObservationCollectorSpec("memory", True, allp, 30, collect_memory_observation),
        HostObservationCollectorSpec("cpu", True, allp, 40, collect_cpu_observation),
        HostObservationCollectorSpec("process", False, allp, 50, collect_process_observation),
        HostObservationCollectorSpec("network_interfaces", False, ("linux",), 60, collect_network_interface_observation),
        HostObservationCollectorSpec("service_manager", False, allp, 70, collect_service_manager_observation),
        HostObservationCollectorSpec("nvidia_gpu", False, allp, 75, collect_nvidia_gpu_observation),
        HostObservationCollectorSpec("thermal_sensors", False, ("linux",), 80, collect_thermal_sensor_observation),
        HostObservationCollectorSpec("fan_pwm", False, ("linux",), 90, collect_fan_pwm_observation),
    ), key=lambda s: (s.order, s.collector_id)))

def build_observation_plan(*, budget: HostObservationBudget | None = None, specs: Sequence[HostObservationCollectorSpec] | None = None) -> HostObservationPlan:
    b = budget or HostObservationBudget(); cs = tuple(sorted(specs or default_collector_specs(), key=lambda s: (s.order, s.collector_id)))[: b.max_collectors]
    sem = {"budget": b.to_dict(), "collectors": [c.to_dict() for c in cs]}
    return HostObservationPlan(_id("hop_", sem), b, cs, _id("hops_", sem))

def _unsupported_result(spec: HostObservationCollectorSpec,
        observed_at: str) -> HostCollectorResult:
    status = "unavailable" if spec.required else "unsupported"
    return HostCollectorResult(
        spec.collector_id, status, observed_at, "unsupported_platform",
        values={"unsupported_platform": True}, warnings=("unsupported_platform",))

def _exception_result(spec: HostObservationCollectorSpec, observed_at: str, exc: BaseException) -> HostCollectorResult:
    return HostCollectorResult(spec.collector_id, "error", observed_at, "contained_exception", findings=(), warnings=("collector_exception_contained",), values={"exception_label": type(exc).__name__})

def _timeout_result(spec: HostObservationCollectorSpec, observed_at: str) -> HostCollectorResult:
    return HostCollectorResult(spec.collector_id, "error", observed_at, "bounded_timeout", warnings=("collector_timeout",), values={"timeout": True})

def redact_value(value: Any, *, depth: int = 0) -> Any:
    if depth > 8: return "<redacted:too_deep>"
    if isinstance(value, Mapping):
        out = {}
        for k, v in value.items():
            key = str(k)
            if key.lower() in {"address", "cmdline", "environ", "environment", "username", "user", "path", "absolute_path", "traceback"}:
                out[key] = "<redacted>"
            elif key == "path_label":
                out[key] = "runtime-root"
            elif key == "name" and isinstance(v, str) and depth > 1:
                out[key] = _id("local_label_", v)[:24]
            else:
                out[key] = redact_value(v, depth=depth+1)
        return out
    if isinstance(value, (list, tuple)): return [redact_value(v, depth=depth+1) for v in value[:128]]
    if isinstance(value, float): return value if math.isfinite(value) else None
    if isinstance(value, str): return FORBIDDEN_TEXT.sub("<redacted>", value)[:2048]
    return value

def sanitize_result(result: HostCollectorResult) -> HostCollectorResult:
    d = result.to_dict(); d = redact_value(d)
    return HostCollectorResult(**d)

def validate_plan(plan: HostObservationPlan) -> HostResourceRuntimeValidationResult:
    findings: list[str] = []
    if not isinstance(plan, HostObservationPlan):
        return HostResourceRuntimeValidationResult(False,
            ("observation_plan_invalid",))
    budget = plan.budget
    if not isinstance(budget, HostObservationBudget):
        return HostResourceRuntimeValidationResult(False,
            ("observation_budget_invalid",))
    if (plan.authority_class != AuthorityClass.OBSERVATION.value
            or plan.effect_authority):
        findings.append("observation_plan_authority_invalid")
    for name in ("max_collectors", "max_workers", "retry_count",
            "max_serialized_result_bytes"):
        value = getattr(budget, name, None)
        if type(value) is not int:
            findings.append("invalid_budget_" + name)
    for name in ("per_collector_timeout_seconds", "total_deadline_seconds"):
        value = getattr(budget, name, None)
        try:
            numeric = float(value)
            valid_numeric = (not isinstance(value, bool)
                and isinstance(value, (int, float))
                and math.isfinite(numeric) and numeric > 0)
        except (OverflowError, TypeError, ValueError):
            valid_numeric = False
        if not valid_numeric:
            findings.append("invalid_budget_" + name)
    if type(budget.max_collectors) is int and budget.max_collectors < 1:
        findings.append("invalid_budget_max_collectors")
    if type(budget.max_workers) is int and budget.max_workers < 1:
        findings.append("invalid_budget_max_workers")
    if type(budget.retry_count) is int and budget.retry_count != 0:
        findings.append("unsupported_retry_count")
    if (type(budget.max_serialized_result_bytes) is int
            and not 512 <= budget.max_serialized_result_bytes
                <= MAX_HOST_COLLECTOR_RESULT_BYTES):
        findings.append("invalid_budget_max_serialized_result_bytes")
    if not isinstance(plan.collectors, (tuple, list)):
        return HostResourceRuntimeValidationResult(False,
            tuple(sorted(set((*findings, "collector_plan_invalid")))))
    ids: list[str] = []
    allowed_platforms = {"linux", "darwin", "windows", "unknown"}
    for spec in plan.collectors:
        if not isinstance(spec, HostObservationCollectorSpec):
            findings.append("invalid_collector_spec")
            continue
        collector_id = getattr(spec, "collector_id", None)
        if not isinstance(collector_id, str) or not collector_id or len(collector_id) > 128:
            findings.append("invalid_collector_id")
        else:
            ids.append(collector_id)
        if type(getattr(spec, "required", None)) is not bool:
            findings.append("invalid_collector_required_flag")
        supported = getattr(spec, "supported_platforms", None)
        if (not isinstance(supported, (tuple, list)) or not supported
                or any(not isinstance(item, str) or item not in allowed_platforms
                    for item in supported)):
            findings.append("invalid_collector_platforms")
        if (type(getattr(spec, "order", None)) is not int
                or spec.order < 0):
            findings.append("invalid_collector_order")
        if not callable(getattr(spec, "function", None)):
            findings.append("invalid_collector_function")
        description = getattr(spec, "description", None)
        if not isinstance(description, str) or len(description) > 256:
            findings.append("invalid_collector_description")
    if len(ids) != len(set(ids)):
        findings.append("duplicate_collector_id")
    if (type(budget.max_collectors) is int
            and len(plan.collectors) > budget.max_collectors):
        findings.append("collector_count_exceeds_budget")
    plan_semantic = {"budget": budget.to_dict(),
        "collectors": [spec.to_dict() for spec in plan.collectors
            if isinstance(spec, HostObservationCollectorSpec)]}
    if (plan.plan_id != _id("hop_", plan_semantic)
            or plan.semantic_digest != _id("hops_", plan_semantic)):
        findings.append("observation_plan_identity_invalid")
    return HostResourceRuntimeValidationResult(not findings,
        tuple(sorted(set(findings))))

def validate_epoch(epoch: HostObservationEpoch, *,
        max_serialized_result_bytes: int = MAX_HOST_COLLECTOR_RESULT_BYTES
        ) -> HostResourceRuntimeValidationResult:
    f=list(epoch.validation_findings)
    for r in epoch.results:
        f.extend(f"{r.collector_id}:{x}" for x in validate_host_collector_result(r).findings)
        blob=canonical_json(r.to_dict())
        if FORBIDDEN_TEXT.search(blob): f.append(f"{r.collector_id}:privacy_pattern_unredacted")
        if len(blob.encode()) > max_serialized_result_bytes:
            f.append(f"{r.collector_id}:oversized_result")
    return HostResourceRuntimeValidationResult(not f, tuple(sorted(set(f))))

def _collector_failure_diagnostics(plan: HostObservationPlan,
        results: Sequence[HostCollectorResult]
        ) -> tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
    """Derive required, optional, and timed-out collectors from exact results."""
    required_ids = {spec.collector_id for spec in plan.collectors if spec.required}
    required_failed: set[str] = set()
    optional_failed: set[str] = set()
    timed_out: set[str] = set()
    for result in results:
        findings = validate_host_collector_result(result).findings
        failed = (result.status in {"error", "unavailable", "timeout", "invalid"}
            or bool(findings))
        if failed:
            (required_failed if result.collector_id in required_ids
                else optional_failed).add(result.collector_id)
        result_values = result.values if isinstance(result.values, Mapping) else {}
        if (result.status == "timeout"
                or result.status == "error"
                    and result.source == "bounded_timeout"
                    and result_values.get("timeout") is True):
            timed_out.add(result.collector_id)
    return (tuple(sorted(required_failed)), tuple(sorted(optional_failed)),
        tuple(sorted(timed_out)))

def validate_evaluation(e: HostResourceRuntimeEvaluation) -> HostResourceRuntimeValidationResult:
    f=list(e.validation_findings)
    plan_validation = validate_plan(e.plan)
    f.extend(plan_validation.findings)
    plan_semantic = {"budget": e.plan.budget.to_dict(),
        "collectors": [collector.to_dict() for collector in e.plan.collectors]}
    if (e.plan.plan_id != _id("hop_", plan_semantic)
            or e.plan.semantic_digest != _id("hops_", plan_semantic)
            or e.plan.effect_authority
            or e.plan.authority_class != AuthorityClass.OBSERVATION.value):
        f.append("observation_plan_identity_or_authority_invalid")
    collector_ids = [collector.collector_id for collector in e.epoch.results]
    planned_collector_ids = [collector.collector_id for collector in e.plan.collectors]
    if (e.epoch.plan_id != e.plan.plan_id
            or len(collector_ids) != len(set(collector_ids))
            or set(collector_ids) != set(planned_collector_ids)
            or len(collector_ids) != len(planned_collector_ids)):
        f.append("observation_epoch_collector_set_mismatch")
    counts = {status: 0 for status in STATUSES}
    for result in e.epoch.results:
        counts[result.status if result.status in counts else "invalid"] += 1
    if dict(e.epoch.status_counts) != counts:
        f.append("observation_epoch_status_counts_mismatch")
    expected_required_failed, expected_optional_failed, expected_timed_out = (
        _collector_failure_diagnostics(e.plan, e.epoch.results))
    if e.epoch.required_failed != expected_required_failed:
        f.append("observation_epoch_required_failures_mismatch")
    if e.epoch.optional_failed != expected_optional_failed:
        f.append("observation_epoch_optional_failures_mismatch")
    if e.epoch.timed_out_collectors != expected_timed_out:
        f.append("observation_epoch_timeouts_mismatch")
    epoch_semantic = {"correlation_id": e.epoch.correlation_id,
        "plan": e.plan.semantic_digest,
        "admission": e.epoch.admission_decision_ref,
        "observed_at": e.epoch.observed_at,
        "results": [{key: value for key, value in redact_value(result.to_dict()).items()
            if key != "observed_at"} for result in e.epoch.results]}
    if (e.epoch.epoch_id != _id("hoe_", epoch_semantic)
            or e.epoch.semantic_digest != _id("hoes_", epoch_semantic)):
        f.append("observation_epoch_semantic_identity_mismatch")
    max_result_bytes = (e.plan.budget.max_serialized_result_bytes
        if type(e.plan.budget.max_serialized_result_bytes) is int
        and 1 <= e.plan.budget.max_serialized_result_bytes
            <= MAX_HOST_COLLECTOR_RESULT_BYTES
        else MAX_HOST_COLLECTOR_RESULT_BYTES)
    f.extend(validate_epoch(e.epoch,
        max_serialized_result_bytes=max_result_bytes).findings)
    f.extend(validate_host_resource_pressure_report(e.pressure_report, e.snapshot).findings)
    f.extend(validate_host_resource_policy_decision(e.policy_decision).findings)
    for r in e.proposal_receipts: f.extend(validate_host_resource_proposal_receipt(r).findings)
    try:
        expected_snapshot_id = _id("hrs_", {"plan": e.plan.semantic_digest,
            "results": [redact_value(result.to_dict()) for result in e.epoch.results]})
        expected_snapshot = build_host_resource_telemetry_from_collector_results(
            e.epoch.results, snapshot_id=expected_snapshot_id)
        if e.snapshot != expected_snapshot:
            f.append("host_resource_snapshot_not_derived_from_collector_results")
        expected_pressure = evaluate_host_resource_pressure(expected_snapshot)
        if e.pressure_report != expected_pressure:
            f.append("host_resource_pressure_report_not_derived_from_snapshot")
        expected_policy = evaluate_host_resource_policy(expected_pressure)
        if e.policy_decision != expected_policy:
            f.append("host_resource_policy_not_derived_from_pressure_report")
        expected_receipts = build_host_resource_proposal_receipts(
            expected_policy, created_at=e.epoch.observed_at)
        if e.proposal_receipts != expected_receipts:
            f.append("host_resource_proposal_receipts_not_derived_from_policy")
        evaluation_semantic = {"epoch": e.epoch.semantic_digest,
            "snapshot": expected_snapshot.snapshot_id,
            "pressure": expected_pressure.report_id,
            "policy": expected_policy.decision_id,
            "receipts": [receipt.receipt_id for receipt in expected_receipts]}
        if (e.evaluation_id != _id("hre_", evaluation_semantic)
                or e.semantic_digest != _id("hres_", evaluation_semantic)):
            f.append("host_resource_evaluation_semantic_identity_mismatch")
    except (AttributeError, TypeError, ValueError, OverflowError):
        f.append("host_resource_evaluation_derivation_invalid")
    if not e.no_effect_authority: f.append("effect_authority_true")
    return HostResourceRuntimeValidationResult(not f, tuple(sorted(set(f))))

class HostResourceRuntimeCoordinator:
    def __init__(self, *, kernel: ControlPlaneKernel | None = None, runtime_state_root: Path | str | None = None, plan: HostObservationPlan | None = None, clock: Callable[[], str] | None = None) -> None:
        self.kernel=kernel or get_control_plane_kernel(); self.runtime_state_root=Path(runtime_state_root or os.getenv("SENTIENTOS_RUNTIME_STATE_ROOT", tempfile.gettempdir()+"/sentientos_runtime")); self.plan=plan or build_observation_plan(); self.clock=clock or _now; self._epochs_by_correlation: dict[str, HostResourceRuntimeEvaluation] = {}; self._cycle_lock = threading.Lock(); self.collector_call_count=0
    def request_admission(self, correlation_id: str) -> ControlActionDecision:
        # Resource observation is also used by live runtime scheduling. Bind the
        # request to the kernel current phase instead of hard-coding maintenance;
        # this remains observation-only and never grants actuation authority.
        return self.kernel.admit(ControlActionRequest("host_resource_observation_epoch", AuthorityClass.OBSERVATION, "sentientosd", "host_resource_observation_runtime", self.kernel.phase, {"correlation_id": correlation_id, "no_effect_authority": True}))
    def run_cycle(self, *, correlation_id: str, decision: ControlActionDecision | None = None) -> HostResourceRuntimeEvaluation | None:
        """Run one bounded read-only epoch, serialized within this owner."""
        with self._cycle_lock:
            return self._run_cycle(correlation_id=correlation_id, decision=decision)

    def latest_evaluation(
        self,
        *,
        max_age_seconds: float = HOST_RESOURCE_EVIDENCE_MAX_AGE_SECONDS,
    ) -> HostResourceRuntimeEvaluation | None:
        """Return the latest completed read-only sample if fresh, without collecting telemetry.

        The nonblocking cache read is suitable for fast paths that must not wait
        for a host observation. It carries no admission or actuation authority.
        """
        if (isinstance(max_age_seconds, bool)
                or not isinstance(max_age_seconds, (int, float))
                or not math.isfinite(float(max_age_seconds))
                or not 0 <= float(max_age_seconds) <= 300):
            return None
        if not self._cycle_lock.acquire(blocking=False):
            return None
        try:
            evaluation = (next(reversed(self._epochs_by_correlation.values()), None)
                if self._epochs_by_correlation else None)
        finally:
            self._cycle_lock.release()
        if evaluation is None or not validate_evaluation(evaluation).ok:
            return None
        try:
            observed_at = datetime.fromisoformat(evaluation.epoch.observed_at)
            current_at = datetime.fromisoformat(self.clock())
            if observed_at.tzinfo is None or current_at.tzinfo is None:
                return None
            age_seconds = (current_at.astimezone(timezone.utc)
                - observed_at.astimezone(timezone.utc)).total_seconds()
        except (TypeError, ValueError, OverflowError):
            return None
        return evaluation if 0 <= age_seconds <= float(max_age_seconds) else None

    def _run_cycle(self, *, correlation_id: str, decision: ControlActionDecision | None = None) -> HostResourceRuntimeEvaluation | None:
        if correlation_id in self._epochs_by_correlation: return self._epochs_by_correlation[correlation_id]
        if not validate_plan(self.plan).ok:
            return None
        decision = decision or self.request_admission(correlation_id)
        if (not self.kernel.owns_recorded_admitted_decision(decision)
                or decision.authority_class != AuthorityClass.OBSERVATION
                or decision.action_kind != "host_resource_observation_epoch"
                or decision.actor != "sentientosd"
                or decision.target_subsystem != "host_resource_observation_runtime"
                or decision.correlation_id != correlation_id):
            return None
        observed_at=self.clock(); results=[]; findings=[]; cycle_collectors_called=0; start=time.monotonic()
        platform_label = {"windows": "windows", "linux": "linux",
            "darwin": "darwin"}.get(platform.system().lower(), "unknown")
        # Do not use the executor as a context manager here: its implicit
        # ``shutdown(wait=True)`` would make a timed-out collector hold the
        # maintenance tick open until the worker returns.  The observation
        # budget is a real upper bound for the coordinator, so timed-out work
        # is cancelled where possible and late worker results are discarded.
        ex = cf.ThreadPoolExecutor(max_workers=min(self.plan.budget.max_workers, max(1, len(self.plan.collectors))))
        try:
            futs={}
            for spec in self.plan.collectors:
                if platform_label not in spec.supported_platforms and "unknown" not in spec.supported_platforms:
                    results.append(_unsupported_result(spec, observed_at)); continue
                futs[ex.submit(spec.function, observed_at=observed_at)] = spec; self.collector_call_count += 1; cycle_collectors_called += 1
            for fut, spec in list(futs.items()):
                remaining = self.plan.budget.total_deadline_seconds - (time.monotonic()-start)
                if remaining <= 0: fut.cancel(); results.append(_timeout_result(spec, observed_at)); continue
                try: raw=fut.result(timeout=min(self.plan.budget.per_collector_timeout_seconds, remaining))
                except cf.TimeoutError: fut.cancel(); results.append(_timeout_result(spec, observed_at)); continue
                except BaseException as exc: results.append(_exception_result(spec, observed_at, exc)); continue
                sanitized = sanitize_result(raw)
                serialized_size = len(canonical_json(
                    sanitized.to_dict()).encode("utf-8"))
                if serialized_size > self.plan.budget.max_serialized_result_bytes:
                    sanitized = HostCollectorResult(
                        collector_id=spec.collector_id,
                        status="error",
                        observed_at=observed_at,
                        source="serialized_result_limit_exceeded",
                        values={"serialized_size_bytes": serialized_size,
                            "max_serialized_result_bytes": (
                                self.plan.budget.max_serialized_result_bytes)},
                        warnings=("serialized_result_limit_exceeded",))
                results.append(sanitized)
        finally:
            ex.shutdown(wait=False, cancel_futures=True)
        ordered_results=tuple(sorted(results, key=lambda r: [s.order for s in self.plan.collectors if s.collector_id==r.collector_id][0] if any(s.collector_id==r.collector_id for s in self.plan.collectors) else 999))
        counts={s:0 for s in STATUSES}
        for r in ordered_results:
            counts[r.status if r.status in counts else "invalid"] += 1
        required_failed, optional_failed, timed_out = (
            _collector_failure_diagnostics(self.plan, ordered_results))
        snapshot=build_host_resource_telemetry_from_collector_results(ordered_results, snapshot_id=_id("hrs_", {"plan": self.plan.semantic_digest, "results": [redact_value(r.to_dict()) for r in ordered_results]}))
        pressure=evaluate_host_resource_pressure(snapshot); decision2=evaluate_host_resource_policy(pressure); receipts=build_host_resource_proposal_receipts(decision2, created_at=observed_at)
        epoch_sem={"correlation_id": correlation_id, "plan": self.plan.semantic_digest, "admission": decision.admission_decision_ref, "observed_at": observed_at, "results": [{k:v for k,v in redact_value(r.to_dict()).items() if k not in {"observed_at"}} for r in ordered_results]}
        epoch = HostObservationEpoch(
            epoch_id=_id("hoe_", epoch_sem),
            correlation_id=correlation_id,
            plan_id=self.plan.plan_id,
            admission_decision_ref=decision.admission_decision_ref,
            admission_outcome=decision.outcome.value,
            results=ordered_results,
            status_counts=counts,
            required_failed=required_failed,
            optional_failed=optional_failed,
            timed_out_collectors=timed_out,
            validation_findings=tuple(findings),
            semantic_digest=_id("hoes_", epoch_sem),
            observed_at=observed_at,
            collectors_called=cycle_collectors_called,
            effect_authority=False,
        )
        ev_sem={"epoch": epoch.semantic_digest, "snapshot": snapshot.snapshot_id, "pressure": pressure.report_id, "policy": decision2.decision_id, "receipts": [r.receipt_id for r in receipts]}
        evaluation=HostResourceRuntimeEvaluation(_id("hre_", ev_sem), self.plan, epoch, snapshot, pressure, decision2, receipts, validate_epoch(epoch).findings, _id("hres_", ev_sem), True)
        self._epochs_by_correlation[correlation_id]=evaluation
        while len(self._epochs_by_correlation) > MAX_RETAINED_OBSERVATION_EPOCHS:
            self._epochs_by_correlation.pop(next(iter(self._epochs_by_correlation)))
        if validate_evaluation(evaluation).ok:
            self.kernel.observe_host_resource_evaluation(evaluation)
        return evaluation
    def persist_bundle(self, evaluation: HostResourceRuntimeEvaluation, *, tick_id: str) -> HostResourceRuntimeReceipt:
        return persist_evidence_bundle(self.runtime_state_root, evaluation, tick_id=tick_id)

def summary_for_evaluation(e: HostResourceRuntimeEvaluation) -> dict[str, Any]:
    return {"status": "degraded" if e.epoch.required_failed or e.validation_findings else "ok", "evaluation_id": e.evaluation_id, "epoch_id": e.epoch.epoch_id, "plan_id": e.plan.plan_id, "collector_status_counts": dict(e.epoch.status_counts), "required_failed": e.epoch.required_failed, "optional_failed": e.epoch.optional_failed, "timed_out_collectors": e.epoch.timed_out_collectors, "snapshot_id": e.snapshot.snapshot_id, "pressure_labels": e.pressure_report.pressure_labels, "policy_status": e.policy_decision.status, "proposal_receipt_count": len(e.proposal_receipts), "proposal_receipts": [r.receipt_id for r in e.proposal_receipts], "no_effect_authority": True, "host_mutation_performed": False, "repository_mutation_performed": False, "semantic_digest": e.semantic_digest}

def world_state_records(e: HostResourceRuntimeEvaluation) -> list[dict[str, Any]]:
    base={"source_kind": WorldStateSourceKind.RESOURCE_GOVERNOR.value, "subject_kind": "host_resource_observation_runtime", "effect_claimed": False, "effect_proven": False, "observed_at": e.epoch.observed_at}
    records = [
        {**base,"source_id":"host_resource_runtime:plan","subject_id":"host_resource_observation_plan","stage":"observation","disposition":"recorded","payload":e.plan.to_dict(),"digest":digest(e.plan.to_dict())},
        {**base,"source_id":"host_resource_runtime:epoch","subject_id":"host_resource_observation_epoch","stage":"observation","disposition":"degraded" if e.epoch.required_failed else "recorded","payload":{"epoch_id":e.epoch.epoch_id,"status_counts":dict(e.epoch.status_counts),"collectors_called":e.epoch.collectors_called,"timed_out_collectors":e.epoch.timed_out_collectors,"admission":e.epoch.admission_decision_ref},"digest":digest({"epoch":e.epoch.semantic_digest})},
        {**base,"source_id":"host_resource_runtime:snapshot","subject_id":"host_resource_snapshot","stage":"observation","disposition":"recorded","payload":e.snapshot.to_dict(),"digest":digest(e.snapshot.to_dict())},
        {**base,"source_id":"host_resource_runtime:pressure","subject_id":"host_resource_pressure","stage":"proposal","disposition":"recorded","payload":summarize_host_resource_pressure(e.pressure_report),"digest":host_resource_report_digest(e.pressure_report)},
        {**base,"source_id":"host_resource_runtime:policy","subject_id":"host_resource_policy","stage":"proposal","disposition":e.policy_decision.status,"payload":summarize_host_resource_policy_decision(e.policy_decision),"digest":digest(e.policy_decision.to_dict())},
        {**base,"source_id":"host_resource_runtime:receipts","subject_id":"host_resource_proposal_receipts","stage":"proposal","disposition":"recorded","payload":{"receipt_count": len(e.proposal_receipts), "receipt_ids": [r.receipt_id for r in e.proposal_receipts], "receipts": [summarize_host_resource_proposal_receipt(r) for r in e.proposal_receipts]},"digest":digest([r.to_dict() for r in e.proposal_receipts])},
    ]
    return [{**item, "digest": record_digest(item)} for item in records]

def resource_consumption_world_state_records(*, ledger: GovernedLocalModelResourceLedger,
                                              invocation_receipts: Sequence[Mapping[str, Any]] = (),
                                              verified_predecessor_invocation_receipts: Sequence[Mapping[str, Any]] = (),
                                              observed_at: str | None = None,
                                              max_receipts: int = 256,
                                              max_invocation_receipts: int = 256,
                                              max_attempts: int = 64,
                                              source_identity: Mapping[str, str] | None = None,
                                              verified_chat_process_generation_attributions: Sequence[Mapping[str, Any]] = (),
                                              verified_chat_process_recovery_transitions: Sequence[Mapping[str, Any]] = (),
                                              verified_chat_process_runtime_observation: Mapping[str, Any] | None = None,
                                              verified_serving_operation_attempts: Sequence[Mapping[str, Any]] = (),
                                              verified_serving_operation_history: Sequence[Mapping[str, Any]] = (),
                                              verified_inference_admission_decisions: Sequence[Mapping[str, Any]] | None = None,
                                              verified_resource_release_receipts: Sequence[Mapping[str, Any]] | None = None,
                                              verified_preemption_invocation_receipts: Sequence[Mapping[str, Any]] = (),
                                              verified_game_resource_recovery_holds: Sequence[Mapping[str, Any]] | None = None,
                                              game_resource_recovery_posture: str | None = None) -> list[dict[str, Any]]:
    """Project existing allocation/consumption custody as later evidence.

    The projection carries exact ledger identities and invocation linkage. It
    deliberately reports measured receipt fields only; host-wide telemetry is
    not attributed to an invocation without an independent receipt.
    """
    snapshot = ledger.observation_snapshot()
    if (max_receipts < 1 or max_receipts > 256 or max_invocation_receipts < 1
            or max_invocation_receipts > 256 or max_attempts < 1 or max_attempts > 128):
        raise ValueError("resource_observation_bounds_invalid")
    selected_source_identity = dict(source_identity or {})
    if (set(selected_source_identity) - {"installation_identity", "provisioning_id", "manifest_digest"}
            or any(not isinstance(key, str) or not isinstance(value, str) or not value or len(value) > 512
                   for key, value in selected_source_identity.items())):
        raise ValueError("resource_source_identity_invalid")
    raw_receipt_rows = snapshot["receipts"]
    allocation_rows = snapshot["allocations"]
    attempt_rows = snapshot["attempts"]
    if (not isinstance(raw_receipt_rows, (list, tuple))
            or not isinstance(allocation_rows, (list, tuple))
            or not isinstance(attempt_rows, (list, tuple))):
        raise ValueError("resource_ledger_snapshot_shape_invalid")
    raw_receipts = tuple(raw_receipt_rows)
    if len(invocation_receipts) > 256:
        raise ValueError("resource_invocation_receipt_bound_exceeded")
    if len(verified_predecessor_invocation_receipts) > 256:
        raise ValueError("resource_predecessor_invocation_receipt_bound_exceeded")
    if len(verified_chat_process_generation_attributions) > 256:
        raise ValueError("chat_process_generation_attribution_bound_exceeded")
    if len(verified_chat_process_recovery_transitions) > 256:
        raise ValueError("chat_process_recovery_transition_bound_exceeded")
    if len(verified_serving_operation_attempts) > 256:
        raise ValueError("serving_operation_attempt_bound_exceeded")
    if (verified_inference_admission_decisions is not None
            and len(verified_inference_admission_decisions) > 256):
        raise ValueError("inference_admission_decision_bound_exceeded")
    if (verified_resource_release_receipts is not None
            and len(verified_resource_release_receipts) > 256):
        raise ValueError("resource_release_receipt_bound_exceeded")
    if len(verified_preemption_invocation_receipts) > 256:
        raise ValueError("preemption_invocation_receipt_bound_exceeded")
    recovery_postures = {"verified_no_recovery_holds",
        "verified_pending_recovery", "verified_recovery_cleared",
        "unknown_hold_custody_directory_missing"}
    if (verified_game_resource_recovery_holds is not None
            and len(verified_game_resource_recovery_holds) > 4096):
        raise ValueError("game_resource_recovery_hold_bound_exceeded")
    if ((verified_game_resource_recovery_holds is None
            and game_resource_recovery_posture is not None)
            or (verified_game_resource_recovery_holds is not None
                and game_resource_recovery_posture not in recovery_postures)):
        raise ValueError("game_resource_recovery_posture_invalid")
    if (verified_game_resource_recovery_holds is not None
            and ((game_resource_recovery_posture == "verified_no_recovery_holds"
                    and verified_game_resource_recovery_holds)
                or (game_resource_recovery_posture == "verified_pending_recovery"
                    and not any(item.get("clearance") is None
                        for item in verified_game_resource_recovery_holds))
                or (game_resource_recovery_posture == "verified_recovery_cleared"
                    and (not verified_game_resource_recovery_holds
                        or any(item.get("clearance") is None
                            for item in verified_game_resource_recovery_holds)))
                or (game_resource_recovery_posture ==
                    "unknown_hold_custody_directory_missing"
                    and verified_game_resource_recovery_holds))):
        raise ValueError("game_resource_recovery_posture_mismatch")
    game_recovery_hold_summaries = []
    for item in (verified_game_resource_recovery_holds or ())[-16:]:
        if not isinstance(item, Mapping):
            raise ValueError("game_resource_recovery_hold_shape_invalid")
        admission = item.get("release_admission_record")
        clearance = item.get("clearance")
        summary = {key: item.get(key) for key in (
            "hold_id", "hold_semantic_digest", "release_admission_decision_ref",
            "serving_session_id", "model_identity_digest", "game_source_id",
            "game_generation_id", "game_pressure_observed_at", "posture")}
        summary["release_admission_record_digest"] = (
            digest(dict(admission)) if isinstance(admission, Mapping) else None)
        summary["clearance"] = ({
            key: clearance.get(key) for key in (
                "game_source_id", "game_generation_id", "game_message_id",
                "game_observed_at", "game_foreground", "game_process_running",
                "clearance_semantic_digest")}
            if isinstance(clearance, Mapping) else None)
        game_recovery_hold_summaries.append(summary)
    release_receipt_summaries: list[dict[str, Any]] = []
    release_lineage_findings: list[str] = []
    seen_release_receipt_ids: set[str] = set()
    if verified_resource_release_receipts is not None:
        def bounded_release_observation(value: Any, *, post_release: bool = False
                ) -> dict[str, Any] | None:
            if not isinstance(value, Mapping):
                return None
            allowed = ({"observation_correlation_id", "report_id", "report_digest",
                "observed_at", "gpu_utilization_percent", "vram_utilization_percent",
                "ram_utilization_percent", "cpu_utilization_percent",
                "gpu_telemetry_available", "gpu_telemetry_complete",
                "gpu_telemetry_sources"}
                if post_release else {
                "observation_correlation_id", "host_report_id", "host_report_digest",
                "pressure_labels", "game_workload_message_id", "workload_mode",
                "workload_mode_source", "workload_observation_status", "configured_mode",
                "game_foreground", "game_process_running", "gpu_utilization_percent",
                "vram_utilization_percent", "ram_utilization_percent",
                "cpu_utilization_percent", "model_gpu_layers",
                "gpu_telemetry_available", "gpu_telemetry_complete",
                "gpu_telemetry_sources", "host_telemetry_used_for_admission",
                "active_inference_preemption_requested", "host_policy_binding",
                "resource_entitlement_observation", "serving_entitlement_binding",
                "game_performance_message_id", "game_performance_payload_digest",
                "game_performance_process_id_digest",
                "game_performance_process_name_digest",
                "game_performance_source_id", "game_performance_generation_id",
                "game_performance_sequence", "game_performance_observed_at",
                "frame_time_p95_ms", "hitch_count_over_50ms",
                "process_cpu_percent", "process_rss_bytes"})
            summary = {key: value[key] for key in allowed if key in value}
            performance_fields = {
                "workload_mode", "game_performance_message_id",
                "game_performance_payload_digest", "game_performance_process_id_digest",
                "game_performance_process_name_digest", "game_performance_source_id",
                "game_performance_generation_id", "game_performance_sequence",
                "game_performance_observed_at", "frame_time_p95_ms",
                "hitch_count_over_50ms", "process_cpu_percent", "process_rss_bytes",
                "model_gpu_layers",
            }
            if any(key.startswith("game_performance_") for key in value):
                observed_at = value.get("game_performance_observed_at")
                try:
                    performance_timestamp = datetime.fromisoformat(
                        observed_at.replace("Z", "+00:00")
                        if isinstance(observed_at, str) else "")
                except ValueError:
                    performance_timestamp = None
                valid_optional_number = lambda key, minimum, maximum: (
                    value.get(key) is None or (type(value.get(key)) in (int, float)
                        and math.isfinite(float(value[key]))
                        and minimum <= float(value[key]) <= maximum))
                performance_digests = (
                    "game_performance_message_id", "game_performance_payload_digest",
                    "game_performance_process_id_digest",
                    "game_performance_process_name_digest")
                if (not performance_fields <= set(value)
                        or release_receipt.get("trigger_kind") !=
                            "idle_game_performance_gpu_residency"
                        or value.get("workload_mode") != "normal"
                        or any(not isinstance(value.get(key), str)
                            or re.fullmatch(r"[0-9a-f]{64}", value[key]) is None
                            for key in performance_digests)
                        or any(not isinstance(value.get(key), str)
                            or not value[key] or len(value[key]) > 256
                            for key in ("game_performance_source_id",
                                "game_performance_generation_id"))
                        or type(value.get("game_performance_sequence")) is not int
                        or value["game_performance_sequence"] < 1
                        or performance_timestamp is None
                        or performance_timestamp.tzinfo is None
                        or performance_timestamp.utcoffset() is None
                        or not valid_optional_number("frame_time_p95_ms", 0, 10_000)
                        or not valid_optional_number("process_cpu_percent", 0, 10_000)
                        or (value.get("frame_time_p95_ms") is not None
                            and value["frame_time_p95_ms"] <= 0)
                        or (value.get("hitch_count_over_50ms") is not None
                            and (type(value["hitch_count_over_50ms"]) is not int
                                or not 0 <= value["hitch_count_over_50ms"] <= 100_000))
                        or (value.get("process_rss_bytes") is not None
                            and (type(value["process_rss_bytes"]) is not int
                                or not 0 <= value["process_rss_bytes"] <= 2**63 - 1))
                        or value.get("active_inference_preemption_requested") is not
                            (release_receipt.get(
                                "active_inference_preemption_requested") is True)
                        or value.get("host_telemetry_used_for_admission") is not False):
                    raise ValueError("resource_release_game_performance_evidence_invalid")
                if (type(value.get("model_gpu_layers")) is not int
                        or not 1 <= value["model_gpu_layers"] <= 256):
                    raise ValueError("resource_release_game_performance_evidence_invalid")
                admission_record = release_receipt.get("release_admission_record")
                delegated = (admission_record.get("delegated_outcomes")
                    if isinstance(admission_record, Mapping) else None)
                governor = (delegated.get("runtime_governor")
                    if isinstance(delegated, Mapping) else None)
                evidence_refs = (governor.get("evidence_refs")
                    if isinstance(governor, Mapping) else None)
                admission_evidence = (evidence_refs.get(
                    "resource_observation_evidence")
                    if isinstance(evidence_refs, Mapping) else None)
                evidence_fields = {
                    "status", "workload_mode", "game_performance_message_id",
                    "game_performance_payload_digest",
                    "game_performance_process_id_digest",
                    "game_performance_process_name_digest",
                    "game_performance_source_id", "game_performance_generation_id",
                    "game_performance_sequence", "game_performance_observed_at",
                    "frame_time_p95_ms", "hitch_count_over_50ms",
                    "process_cpu_percent", "process_rss_bytes", "model_gpu_layers",
                    "serving_session_id", "active_inference_preemption_requested",
                }
                observation_evidence_fields = evidence_fields - {"status"}
                mismatched_evidence_fields = (
                    observation_evidence_fields.intersection(value)
                    if isinstance(admission_evidence, Mapping) else set())
                if isinstance(admission_evidence, Mapping):
                    mismatched_evidence_fields = {
                        key for key in mismatched_evidence_fields
                        if admission_evidence.get(key) != value.get(key)}
                if (not isinstance(admission_evidence, Mapping)
                        or set(admission_evidence) != evidence_fields
                        or admission_evidence.get("status") != "current"
                        or mismatched_evidence_fields
                        or admission_evidence.get("serving_session_id")
                            != release_receipt.get("serving_session_id")):
                    raise ValueError(
                        "resource_release_game_performance_admission_mismatch:" +
                        ",".join(sorted(mismatched_evidence_fields)))
            labels = summary.get("pressure_labels")
            if isinstance(labels, (list, tuple)):
                summary["pressure_labels"] = tuple(
                    item for item in labels[:16]
                    if isinstance(item, str) and len(item) <= 128)
            for key in ("gpu_telemetry_available", "gpu_telemetry_complete"):
                if key in summary and type(summary[key]) is not bool:
                    summary.pop(key)
            sources = summary.get("gpu_telemetry_sources")
            if isinstance(sources, (list, tuple)):
                bounded_sources = []
                for item in sources[:16]:
                    if not isinstance(item, Mapping):
                        continue
                    base_fields = {"collector_id", "status", "source"}
                    attribution_fields = base_fields | {"sample_scope",
                        "per_process_attribution_available"}
                    if (frozenset(item) not in {frozenset(base_fields),
                            frozenset(attribution_fields)}
                            or not all(isinstance(item.get(key), str)
                                and item.get(key) and len(item[key]) <= 128
                                for key in base_fields)):
                        continue
                    source = {key: item[key] for key in (
                        "collector_id", "status", "source")}
                    if set(item) == attribution_fields:
                        attribution = item.get("per_process_attribution_available")
                        if (not isinstance(item.get("sample_scope"), str)
                                or not item["sample_scope"]
                                or len(item["sample_scope"]) > 128
                                or (attribution is not None and type(attribution) is not bool)):
                            continue
                        source.update({key: item[key] for key in (
                            "sample_scope", "per_process_attribution_available")})
                    bounded_sources.append(source)
                summary["gpu_telemetry_sources"] = tuple(bounded_sources)
            elif "gpu_telemetry_sources" in summary:
                summary.pop("gpu_telemetry_sources")
            return summary

        for release_receipt in verified_resource_release_receipts:
            if (not isinstance(release_receipt, Mapping)
                    or release_receipt.get("schema_version") not in {
                        "sentientos.production_chat_resource_release_receipt:v2",
                        "sentientos.production_chat_resource_release_receipt:v3",
                        "sentientos.production_chat_resource_release_receipt:v4",
                        "sentientos.production_chat_resource_release_receipt:v5",
                        "sentientos.production_chat_resource_release_receipt:v6",
                        "sentientos.production_chat_resource_release_receipt:v7"}):
                raise ValueError("resource_release_receipt_invalid")
            receipt_id = release_receipt.get("receipt_id")
            receipt_digest = release_receipt.get("receipt_semantic_digest")
            # Recovery enriches the stored receipt with independently verified
            # serving and invocation links. Remove only those derived fields,
            # then recheck the immutable release body before it contributes to
            # resource lineage.
            enriched_fields = {
                "serving_receipt_linkage_posture", "serving_receipt_id",
                "serving_receipt_semantic_digest", "invocation_linkage_posture",
                "cancelled_invocation_receipt_id",
                "cancelled_invocation_receipt_digest",
                "cancelled_invocation_preemption_ref",
                "host_measurement_binding_posture",
                "preemption_release_linkage_posture",
                "preemption_cause_invocation_receipt_id",
                "preemption_cause_invocation_receipt_digest",
                "preemption_cause_admission_decision_ref",
            }
            release_body = {key: value for key, value in release_receipt.items()
                if key not in enriched_fields and key != "receipt_semantic_digest"}
            release_identity_body = dict(release_body)
            release_identity_body.pop("receipt_id", None)
            try:
                expected_release_digest = hashlib.sha256(json.dumps(
                    release_body, sort_keys=True, separators=(",", ":"),
                    ensure_ascii=False, allow_nan=False).encode("utf-8")).hexdigest()
                expected_release_id = "serving-resource-release-" + hashlib.sha256(
                    json.dumps(release_identity_body, sort_keys=True,
                        separators=(",", ":"), ensure_ascii=False,
                        allow_nan=False).encode("utf-8")).hexdigest()[:24]
            except (TypeError, ValueError) as exc:
                raise ValueError("resource_release_receipt_canonicalization_invalid") from exc
            if receipt_digest != expected_release_digest:
                raise ValueError("resource_release_receipt_digest_mismatch")
            if receipt_id != expected_release_id:
                raise ValueError("resource_release_receipt_id_mismatch")
            decision_ref = release_receipt.get("release_admission_decision_ref")
            correlation = release_receipt.get("release_correlation_id")
            if (not isinstance(receipt_id, str) or not receipt_id
                    or receipt_id in seen_release_receipt_ids
                    or not isinstance(receipt_digest, str) or not receipt_digest
                    or not isinstance(correlation, str) or not correlation
                    or decision_ref != f"kernel_decision:{correlation}"
                    or release_receipt.get("serving_receipt_linkage_posture")
                        != "verified"
                    or not isinstance(release_receipt.get("serving_receipt_id"), str)
                    or not isinstance(release_receipt.get(
                        "serving_receipt_semantic_digest"), str)
                    or release_receipt.get("invocation_linkage_posture") not in {
                        "verified", "not_required", "pending_invocation_receipt",
                        "legacy_unlinked"}):
                raise ValueError("resource_release_receipt_identity_invalid")
            if (release_receipt.get("status") == "admission_unrecorded"
                    and release_receipt.get("schema_version") not in {
                        "sentientos.production_chat_resource_release_receipt:v4",
                        "sentientos.production_chat_resource_release_receipt:v5",
                        "sentientos.production_chat_resource_release_receipt:v6",
                        "sentientos.production_chat_resource_release_receipt:v7"}):
                raise ValueError("resource_release_admission_witness_invalid")
            if release_receipt.get("schema_version") in {
                    "sentientos.production_chat_resource_release_receipt:v4",
                    "sentientos.production_chat_resource_release_receipt:v5",
                    "sentientos.production_chat_resource_release_receipt:v6",
                    "sentientos.production_chat_resource_release_receipt:v7"}:
                witness = release_receipt.get("release_admission_witness")
                witness_fields = {
                    "schema_version", "outcome", "reason_codes", "current_phase",
                    "requested_phase", "authority_class", "action_kind", "actor",
                    "target_subsystem", "correlation_id", "admission_decision_ref"}
                if (not isinstance(witness, Mapping)
                        or set(witness) != witness_fields
                        or witness.get("schema_version")
                            != "sentientos.resource_release_admission_witness:v1"
                        or witness.get("outcome")
                            != release_receipt.get("release_admission_outcome")
                        or (release_receipt.get("status") == "admission_unrecorded"
                            and witness.get("outcome") != "allow")
                        or witness.get("outcome") not in {
                            "allow", "deny", "defer", "quarantine"}
                        or witness.get("reason_codes")
                            != release_receipt.get("release_reason_codes")
                        or witness.get("authority_class") != "local_model_resource_release"
                        or witness.get("action_kind") != "local_model_resource_release"
                        or witness.get("actor") not in {
                            "production_chat_host_resource_governor",
                            "production_chat_workload_resource_governor",
                            "production_chat_game_resource_governor",
                            "production_chat_resource_entitlement_governor"}
                        or witness.get("target_subsystem") != "production_chat"
                        or witness.get("correlation_id") != correlation
                        or not isinstance(witness.get("correlation_id"), str)
                        or len(witness["correlation_id"]) > 256
                        or witness.get("admission_decision_ref") != decision_ref
                        or witness.get("current_phase") not in {
                            "bootstrap", "runtime", "maintenance", "shutdown"}
                        or witness.get("requested_phase") != "runtime"
                        or not _resource_release_reason_codes_valid(
                            witness.get("reason_codes"))):
                    raise ValueError("resource_release_admission_witness_invalid")
            admission_record = release_receipt.get("release_admission_record")
            if release_receipt.get("schema_version") in {
                    "sentientos.production_chat_resource_release_receipt:v5",
                    "sentientos.production_chat_resource_release_receipt:v6",
                    "sentientos.production_chat_resource_release_receipt:v7"}:
                witness = release_receipt.get("release_admission_witness")
                if not isinstance(witness, Mapping):
                    raise ValueError("resource_release_admission_witness_invalid")
                expected_record_fields = {
                    "event_type", "timestamp", "final_disposition", "outcome",
                    "reason_codes", "delegate_checks_consulted", "lifecycle_phase",
                    "current_phase", "requested_phase", "authority_class", "action_kind",
                    "actor_source", "actor", "execution_owner", "target_subsystem",
                    "delegated_outcomes", "federation_context", "proof_budget_context",
                    "protected_mutation_intent", "correlation_id", "admission_decision_ref"}
                if admission_record is None:
                    if release_receipt.get("status") in {
                            "worker_closed", "release_effect_unconfirmed"}:
                        raise ValueError("resource_release_admission_record_missing")
                elif (not isinstance(admission_record, Mapping)
                        or release_receipt.get("status") == "admission_unrecorded"
                        or set(admission_record) != expected_record_fields
                        or admission_record.get("event_type") != "control_plane_decision"
                        or not isinstance(admission_record.get("timestamp"), str)
                        or not admission_record.get("timestamp")
                        or admission_record.get("final_disposition")
                            != release_receipt.get("release_admission_outcome")
                        or admission_record.get("outcome")
                            != release_receipt.get("release_admission_outcome")
                        or admission_record.get("reason_codes")
                            != release_receipt.get("release_reason_codes")
                        or admission_record.get("authority_class")
                            != "local_model_resource_release"
                        or admission_record.get("action_kind")
                            != "local_model_resource_release"
                        or admission_record.get("actor") != witness.get("actor")
                        or admission_record.get("actor_source")
                            != admission_record.get("actor")
                        or admission_record.get("execution_owner")
                            != admission_record.get("actor")
                        or admission_record.get("target_subsystem")
                            != "production_chat"
                        or admission_record.get("current_phase")
                            != witness.get("current_phase")
                        or admission_record.get("lifecycle_phase")
                            != admission_record.get("current_phase")
                        or admission_record.get("requested_phase") != "runtime"
                        or admission_record.get("correlation_id") != correlation
                        or admission_record.get("admission_decision_ref") != decision_ref
                        or not _resource_release_checks_valid(
                            admission_record.get("delegate_checks_consulted"))
                        or not isinstance(admission_record.get("delegated_outcomes"), Mapping)):
                    raise ValueError("resource_release_admission_record_invalid")
            if release_receipt.get("invocation_linkage_posture") in {
                    "pending_invocation_receipt", "legacy_unlinked"}:
                release_lineage_findings.append(
                    "resource_release_invocation_linkage_" + str(
                        release_receipt.get("invocation_linkage_posture")) + ":" + receipt_id)
            if release_receipt.get("status") == "admission_unrecorded":
                release_lineage_findings.append(
                    "resource_release_admission_unrecorded:" + receipt_id)
            if release_receipt.get("invocation_linkage_posture") == "verified":
                invocation_receipt_id = release_receipt.get(
                    "cancelled_invocation_receipt_id")
                invocation_receipt_digest = release_receipt.get(
                    "cancelled_invocation_receipt_digest")
                if (not isinstance(invocation_receipt_id, str)
                        or not isinstance(invocation_receipt_digest, str)):
                    raise ValueError("resource_release_invocation_linkage_invalid")
            seen_release_receipt_ids.add(receipt_id)
            summary = {key: release_receipt.get(key) for key in (
                "schema_version", "receipt_id", "receipt_semantic_digest", "status", "trigger_kind",
                "trigger_correlation_id", "release_correlation_id",
                "serving_session_id", "serving_operation_id", "model_identity_digest",
                "serving_receipt_linkage_posture", "serving_receipt_id",
                "serving_receipt_semantic_digest",
                "invocation_linkage_posture", "cancelled_invocation_receipt_id",
                "cancelled_invocation_receipt_digest",
                "cancelled_invocation_preemption_ref",
                "host_measurement_binding_posture",
                "preemption_cause", "preemption_release_linkage_posture",
                "preemption_cause_invocation_receipt_id",
                "preemption_cause_invocation_receipt_digest",
                "preemption_cause_admission_decision_ref",
                "release_admission_decision_ref", "release_admission_outcome",
                "release_admission_witness", "release_admission_record",
                "active_inference_preemption_requested",
                "active_inference_cancellation_confirmed", "worker_exit_observed",
                "close_failure", "inference_performed", "host_mutation_performed")}
            summary["resource_observation"] = bounded_release_observation(
                release_receipt.get("resource_observation"))
            summary["post_release_observation"] = bounded_release_observation(
                release_receipt.get("post_release_observation"), post_release=True)
            resource_observation = release_receipt.get("resource_observation")
            if release_receipt.get("trigger_kind") in {
                    "call_entitlement_exhausted", "resource_entitlement_invalidated"}:
                entitlement = (resource_observation.get(
                    "resource_entitlement_observation")
                    if isinstance(resource_observation, Mapping) else None)
                serving_binding = (resource_observation.get(
                    "serving_entitlement_binding")
                    if isinstance(resource_observation, Mapping) else None)
                delegated = (admission_record.get("delegated_outcomes")
                    if isinstance(admission_record, Mapping) else None)
                governor = (delegated.get("runtime_governor")
                    if isinstance(delegated, Mapping) else None)
                evidence_refs = (governor.get("evidence_refs")
                    if isinstance(governor, Mapping) else None)
                admission_evidence = (evidence_refs.get(
                    "resource_observation_evidence")
                    if isinstance(evidence_refs, Mapping) else None)
                if not isinstance(resource_observation, Mapping):
                    raise ValueError("resource_release_entitlement_evidence_invalid")
                if not isinstance(entitlement, Mapping):
                    raise ValueError("resource_release_entitlement_evidence_invalid")
                if not isinstance(serving_binding, Mapping):
                    raise ValueError("resource_release_entitlement_evidence_invalid")
                if not isinstance(admission_evidence, Mapping):
                    raise ValueError("resource_release_entitlement_evidence_invalid")
                entitlement_digest = None
                entitlement_body = {key: item for key, item in entitlement.items()
                    if key not in {"observation_id", "observation_digest"}}
                entitlement_digest = hashlib.sha256(canonical_json(
                    entitlement_body).encode("utf-8")).hexdigest()
                if (not isinstance(entitlement, Mapping)
                        or not _resource_entitlement_observation_shape_valid(
                            entitlement, release_receipt.get("trigger_kind"))
                        or admission_evidence.get("status") != "current"
                        or admission_evidence.get("resource_entitlement_observation")
                            != entitlement
                        or type(entitlement.get("remaining_call_entitlement")) is not int
                        or type(entitlement.get("policy_epoch")) is not int
                        or not isinstance(entitlement.get("checked_at"), str)
                        or entitlement.get("observation_digest") != entitlement_digest
                        or entitlement.get("observation_id") !=
                            "lmentitlement-" + str(entitlement_digest)[:24]
                        or len(canonical_json(dict(entitlement)).encode("utf-8")) > 4096
                        or not _serving_resource_entitlement_binding_shape_valid(
                            serving_binding)
                        or serving_binding.get("binding_scope") !=
                            "inference_call_entitlement"
                        or len(canonical_json(dict(serving_binding)).encode("utf-8")) > 4096
                        or any(serving_binding.get(key) != entitlement.get(key)
                            for key in ("allocation_id", "allocation_digest", "allocator_id",
                                "resource_kind", "policy_digest", "policy_epoch",
                                "principal_binding_digest"))
                        or resource_observation.get("host_telemetry_used_for_admission") is not False
                        or resource_observation.get("host_report_id") is not None
                        or resource_observation.get("host_report_digest") is not None
                        or resource_observation.get("pressure_labels") != []):
                    raise ValueError("resource_release_entitlement_evidence_invalid")
            policy_binding = (resource_observation.get("host_policy_binding")
                if isinstance(resource_observation, Mapping) else None)
            if policy_binding is not None:
                delegated = (admission_record.get("delegated_outcomes")
                    if isinstance(admission_record, Mapping) else None)
                governor = (delegated.get("runtime_governor")
                    if isinstance(delegated, Mapping) else None)
                evidence_refs = (governor.get("evidence_refs")
                    if isinstance(governor, Mapping) else None)
                admission_evidence = (evidence_refs.get(
                    "resource_observation_evidence")
                    if isinstance(evidence_refs, Mapping) else None)
                evidence_binding = (admission_evidence.get("host_policy_binding")
                    if isinstance(admission_evidence, Mapping) else None)
                policy_payload = (policy_binding.get("policy_decision")
                    if isinstance(policy_binding, Mapping) else None)
                policy_decision = (host_resource_policy_decision_from_dict(
                    policy_payload) if isinstance(policy_payload, Mapping) else None)
                if (not isinstance(policy_binding, Mapping)
                        or not isinstance(evidence_binding, Mapping)
                        or dict(policy_binding) != dict(evidence_binding)
                        or policy_binding.get("schema_version") !=
                            "sentientos.host_resource_policy_admission_binding:v1"
                        or set(policy_binding) != {
                            "schema_version", "policy_decision_id",
                            "policy_decision_status", "policy_decision_digest",
                            "policy_proposal_only", "policy_decision"}
                        or len(canonical_json(dict(policy_binding)).encode("utf-8"))
                            > 16_384
                        or policy_decision is None
                        or host_resource_policy_decision_digest(policy_decision)
                            != policy_binding.get("policy_decision_digest")
                        or policy_binding.get("policy_decision_id")
                            != policy_decision.decision_id
                        or policy_binding.get("policy_decision_status")
                            != policy_decision.status
                        or policy_binding.get("policy_proposal_only") is not True
                        or not isinstance(resource_observation, Mapping)
                        or policy_decision.report_id != resource_observation.get(
                            "host_report_id")
                        or policy_decision.report_digest != resource_observation.get(
                            "host_report_digest")):
                    raise ValueError("resource_release_host_policy_binding_invalid")
                summary["resource_observation"] = {
                    **(summary["resource_observation"] or {}),
                    "host_policy_binding": dict(policy_binding)}
            comparison = release_receipt.get("resource_measurement_comparison")
            if isinstance(comparison, Mapping):
                comparison_summary = {
                    key: comparison.get(key) for key in (
                        "status", "gpu_utilization_delta_percentage_points",
                        "vram_utilization_delta_percentage_points",
                        "ram_utilization_delta_percentage_points",
                        "cpu_utilization_delta_percentage_points", "interpretation")
                    if key in comparison}
                for side in ("before", "after"):
                    observation = comparison.get(side)
                    if isinstance(observation, Mapping):
                        comparison_summary[side] = bounded_release_observation({
                            "report_id": observation.get("host_report_id"),
                            "report_digest": observation.get("host_report_digest"),
                            "observed_at": observation.get("observed_at"),
                            "gpu_utilization_percent": observation.get(
                                "gpu_utilization_percent"),
                            "vram_utilization_percent": observation.get(
                                "vram_utilization_percent"),
                            "ram_utilization_percent": observation.get(
                                "ram_utilization_percent"),
                            "cpu_utilization_percent": observation.get(
                                "cpu_utilization_percent"),
                            "gpu_telemetry_sources": observation.get(
                                "gpu_telemetry_sources"),
                            "gpu_telemetry_available": observation.get(
                                "gpu_telemetry_available"),
                            "gpu_telemetry_complete": observation.get(
                                "gpu_telemetry_complete")}, post_release=True)
                summary["resource_measurement_comparison"] = comparison_summary
            release_receipt_summaries.append(summary)
    if verified_serving_operation_history and release_receipt_summaries:
        from sentientos.local_model_authority import digest_payload
        serving_release_bindings: dict[
            tuple[str, str], tuple[str, str, str, int | None]] = {}
        for history in verified_serving_operation_history:
            if not isinstance(history, Mapping):
                continue
            receipt = history.get("receipt")
            if (history.get("status") not in {
                    "serving_receipt_verified", "legacy_receipt_without_reservation"}
                    or not isinstance(receipt, Mapping)):
                continue
            binding = receipt.get("binding")
            session_id = receipt.get("session_id")
            operation_id = (binding.get("serving_operation_id")
                if isinstance(binding, Mapping) else None)
            loaded_identity = (binding.get("observed_loaded_model_identity")
                if isinstance(binding, Mapping) else None)
            load_configuration = (binding.get("load_configuration")
                if isinstance(binding, Mapping) else None)
            gpu_layers = (load_configuration.get("n_gpu_layers")
                if isinstance(load_configuration, Mapping) else None)
            if (gpu_layers is not None
                    and (type(gpu_layers) is not int or not 0 <= gpu_layers <= 256)):
                raise ValueError("serving_operation_history_gpu_layer_configuration_invalid")
            serving_receipt_id = receipt.get("receipt_id")
            serving_receipt_digest = history.get("receipt_semantic_digest")
            if (not isinstance(session_id, str) or not isinstance(operation_id, str)
                    or not isinstance(loaded_identity, Mapping)
                    or not isinstance(serving_receipt_id, str)
                    or not isinstance(serving_receipt_digest, str)):
                continue
            expected_serving_receipt_digest = semantic_digest({
                key: value for key, value in receipt.items()
                if key != "receipt_semantic_digest"})
            expected_serving_receipt_id = "serving-receipt-" + semantic_digest({
                key: value for key, value in receipt.items()
                if key not in {"receipt_id", "receipt_semantic_digest"}})[:24]
            if (serving_receipt_digest != expected_serving_receipt_digest
                    or receipt.get("receipt_semantic_digest")
                        != expected_serving_receipt_digest
                    or serving_receipt_id != expected_serving_receipt_id):
                raise ValueError("serving_operation_history_receipt_identity_invalid")
            history_key = (session_id, operation_id)
            candidate_binding = (
                digest_payload(dict(loaded_identity)), serving_receipt_id,
                serving_receipt_digest, gpu_layers)
            prior_binding = serving_release_bindings.get(history_key)
            if prior_binding is not None and prior_binding != candidate_binding:
                raise ValueError("resource_release_serving_history_collision")
            if prior_binding is not None:
                continue
            serving_release_bindings[history_key] = candidate_binding
        for release in release_receipt_summaries:
            admission = release.get("release_admission_record")
            delegated = (admission.get("delegated_outcomes")
                if isinstance(admission, Mapping) else None)
            governor = (delegated.get("runtime_governor")
                if isinstance(delegated, Mapping) else None)
            evidence_refs = (governor.get("evidence_refs")
                if isinstance(governor, Mapping) else None)
            target = (evidence_refs.get("resource_release_target")
                if isinstance(evidence_refs, Mapping) else None)
            if not isinstance(target, Mapping):
                continue
            binding = serving_release_bindings.get((
                str(release.get("serving_session_id")),
                str(release.get("serving_operation_id"))))
            if binding is None:
                release_lineage_findings.append(
                    "resource_release_serving_model_linkage_missing_or_mismatched:"
                    + str(release.get("receipt_id")))
            elif (target.get("serving_session_id")
                    != release.get("serving_session_id")
                    or target.get("model_identity_digest") != binding[0]
                    or release.get("model_identity_digest") not in {
                        binding[0], "sha256:" + binding[0]}
                    or release.get("serving_receipt_id") != binding[1]
                    or release.get("serving_receipt_semantic_digest") != binding[2]):
                release_lineage_findings.append(
                    "resource_release_serving_model_linkage_missing_or_mismatched:"
                    + str(release.get("receipt_id")))
            if release.get("trigger_kind") in {
                    "idle_game_gpu_residency",
                    "idle_gaming_profile_gpu_residency",
                    "idle_game_performance_gpu_residency"}:
                observation = release.get("resource_observation")
                observed_layers = (observation.get("model_gpu_layers")
                    if isinstance(observation, Mapping) else None)
                if (type(observed_layers) is not int
                        or not 1 <= observed_layers <= 256
                        or binding is None
                        or binding[3] != observed_layers):
                    release_lineage_findings.append(
                        "resource_release_gpu_layer_linkage_missing_or_mismatched:"
                        + str(release.get("receipt_id")))
    game_recovery_release_linkage_states = []
    hold_summary_by_id = {str(item.get("hold_id")): item
        for item in game_recovery_hold_summaries}
    for hold in verified_game_resource_recovery_holds or ():
        linkage, release_id = _game_recovery_hold_release_linkage(
            hold, release_receipt_summaries
            if verified_resource_release_receipts is not None else None)
        hold_summary = hold_summary_by_id.get(str(hold.get("hold_id")))
        if hold_summary is not None:
            hold_summary["release_receipt_linkage_posture"] = linkage
            if release_id is not None:
                hold_summary["release_receipt_id"] = release_id
        game_recovery_release_linkage_states.append(linkage)
        if linkage not in {"verified", "not_requested"}:
            release_lineage_findings.append(
                f"game_recovery_hold_release_receipt_linkage_{linkage}:"
                + str(hold.get("hold_id")))
    game_recovery_custody_posture = (
        "not_requested" if verified_game_resource_recovery_holds is None
        else game_resource_recovery_posture)
    if (verified_game_resource_recovery_holds is not None
            and verified_resource_release_receipts is not None
            and not game_recovery_hold_summaries
            and game_recovery_custody_posture not in {
                "not_requested", "verified_no_recovery_holds",
                "verified_recovery_cleared"}):
        release_lineage_findings.append(
            "game_recovery_hold_custody_unverified_without_hold_records")
    admission_by_receipt: dict[str, Mapping[str, Any]] = {}
    host_observation_binding_posture_by_receipt: dict[str, str] = {}
    workload_preemption_admission_posture_by_receipt: dict[str, str] = {}
    witness_v1_fields = {
        "schema_version", "invocation_receipt_id", "invocation_receipt_digest",
        "request_id", "request_digest", "admission_decision_ref", "correlation_id",
        "resource_allocation_binding"}
    witness_v2_fields = witness_v1_fields | {"host_resource_observation_binding"}
    witness_v3_fields = witness_v2_fields | {"admission_decision_record"}
    witness_v4_fields = witness_v3_fields | {
        "admission_final_disposition", "admission_outcome"}
    if verified_inference_admission_decisions is not None:
        for witness in verified_inference_admission_decisions:
            if (not isinstance(witness, Mapping)
                    or witness.get("schema_version") not in {
                        "sentientos.resource_bound_inference_admission_witness:v1",
                        "sentientos.resource_bound_inference_admission_witness:v2",
                        "sentientos.resource_bound_inference_admission_witness:v3",
                        "sentientos.resource_bound_inference_admission_witness:v4"}
                    or (witness.get("schema_version") ==
                        "sentientos.resource_bound_inference_admission_witness:v1"
                        and set(witness) != witness_v1_fields)
                    or (witness.get("schema_version") ==
                        "sentientos.resource_bound_inference_admission_witness:v2"
                        and set(witness) != witness_v2_fields)
                    or (witness.get("schema_version") ==
                        "sentientos.resource_bound_inference_admission_witness:v3"
                        and set(witness) != witness_v3_fields)
                    or (witness.get("schema_version") ==
                        "sentientos.resource_bound_inference_admission_witness:v4"
                        and (set(witness) != witness_v4_fields
                            or witness.get("admission_final_disposition")
                                not in {"defer", "deny"}
                            or witness.get("admission_outcome")
                                != witness.get("admission_final_disposition")))):
                raise ValueError("inference_admission_decision_witness_invalid")
            receipt_id = witness.get("invocation_receipt_id")
            if not isinstance(receipt_id, str) or not receipt_id or receipt_id in admission_by_receipt:
                raise ValueError("inference_admission_decision_identity_invalid")
            admission_by_receipt[receipt_id] = witness
    invocation_by_id: dict[str, Mapping[str, Any]] = {}
    # Recovery callers may build this projection directly, outside the
    # installation-state observation owner. Recheck the receipt's own custody
    # contract here before allowing it to contribute invocation lineage.
    from sentientos.governed_local_model_invocation import validate_receipt
    for invocation in invocation_receipts:
        if not isinstance(invocation, Mapping):
            raise ValueError("resource_invocation_receipt_invalid")
        if "schema_version" in invocation:
            if invocation.get("schema_version") not in {
                    "sentientos.local_model_invocation_receipt:v2",
                    "sentientos.local_model_invocation_receipt:v3",
                    "sentientos.local_model_invocation_receipt:v4",
                    "sentientos.local_model_invocation_receipt:v5",
                    "sentientos.local_model_invocation_receipt:v6",
                    "sentientos.local_model_invocation_receipt:v7",
                    "sentientos.local_model_invocation_receipt:v8",
                    "sentientos.local_model_invocation_receipt:v9",
                    "sentientos.local_model_invocation_receipt:v10"}:
                raise ValueError("resource_invocation_receipt_schema_unsupported")
            # Current receipts must prove their semantic digest and schema
            # contract before any downstream resource lineage uses them. Keep
            # schema-less historical recovery evidence compatible; it is not
            # accepted as a current, typed invocation receipt.
            valid_invocation, invocation_findings = validate_receipt(invocation)
            if not valid_invocation:
                raise ValueError("resource_invocation_receipt_invalid:"
                    + invocation_findings[0])
        receipt_id = invocation.get("receipt_id")
        receipt_digest = invocation.get("receipt_digest")
        if not isinstance(receipt_id, str) or not receipt_id or not isinstance(receipt_digest, str) or not receipt_digest:
            raise ValueError("resource_invocation_receipt_identity_invalid")
        if receipt_id in invocation_by_id:
            if dict(invocation_by_id[receipt_id]) != dict(invocation):
                raise ValueError("resource_invocation_receipt_identity_conflict")
            raise ValueError("resource_invocation_receipt_duplicate")
        invocation_by_id[receipt_id] = invocation
    # Exact preemption-cause receipts remain separate from allocation-scoped
    # invocations. They can corroborate a verified release cause link below,
    # but cannot add allocation consumption or admission evidence.
    for invocation in verified_preemption_invocation_receipts:
        if not isinstance(invocation, Mapping):
            raise ValueError("preemption_invocation_receipt_invalid")
        valid_invocation, invocation_findings = validate_receipt(invocation)
        if (not valid_invocation or invocation.get("status") != "cancelled"
                or not isinstance(invocation.get(
                    "cancellation_admission_decision_ref"), str)):
            finding = invocation_findings[0] if invocation_findings else (
                "cancelled_invocation_binding_invalid")
            raise ValueError("preemption_invocation_receipt_invalid:" + finding)
        receipt_id = invocation.get("receipt_id")
        receipt_digest = invocation.get("receipt_digest")
        if (not isinstance(receipt_id, str) or not receipt_id
                or not isinstance(receipt_digest, str) or not receipt_digest):
            raise ValueError("preemption_invocation_receipt_identity_invalid")
        prior = invocation_by_id.get(receipt_id)
        if prior is not None:
            if dict(prior) != dict(invocation):
                raise ValueError("resource_invocation_receipt_identity_conflict")
            continue
        invocation_by_id[receipt_id] = invocation
    for release_receipt in release_receipt_summaries:
        if release_receipt.get("invocation_linkage_posture") != "verified":
            release_receipt.pop("cancelled_invocation_preemption_ref", None)
            continue
        invocation_id = release_receipt.get("cancelled_invocation_receipt_id")
        invocation_digest = release_receipt.get("cancelled_invocation_receipt_digest")
        linked_invocation = invocation_by_id.get(str(invocation_id))
        if not isinstance(linked_invocation, Mapping):
            release_receipt.pop("cancelled_invocation_preemption_ref", None)
            release_lineage_findings.append(
                f"resource_release_invocation_linkage_missing_or_mismatched:{release_receipt.get('receipt_id')}")
            continue
        linkage_valid = (linked_invocation.get("receipt_digest") == invocation_digest
                and linked_invocation.get("status") == "cancelled"
                and linked_invocation.get("cancellation_admission_decision_ref")
                    == release_receipt.get("release_admission_decision_ref"))
        if not linkage_valid:
            release_receipt.pop("cancelled_invocation_preemption_ref", None)
            release_lineage_findings.append(
                f"resource_release_invocation_linkage_missing_or_mismatched:{release_receipt.get('receipt_id')}")
            continue
        invocation_preemption_ref = linked_invocation.get(
            "cancellation_preemption_ref")
        release_preemption_ref = release_receipt.get(
            "cancelled_invocation_preemption_ref")
        if (linked_invocation.get("schema_version") ==
                "sentientos.local_model_invocation_receipt:v10"):
            if (not isinstance(invocation_preemption_ref, Mapping)
                    or not isinstance(release_preemption_ref, Mapping)
                    or dict(release_preemption_ref)
                        != dict(invocation_preemption_ref)):
                release_receipt.pop("cancelled_invocation_preemption_ref", None)
                release_lineage_findings.append(
                    f"resource_release_preemption_linkage_missing_or_mismatched:{release_receipt.get('receipt_id')}")
        elif release_preemption_ref is not None:
            release_receipt.pop("cancelled_invocation_preemption_ref", None)
            release_lineage_findings.append(
                f"resource_release_preemption_linkage_unexpected:{release_receipt.get('receipt_id')}")
    for release_receipt in release_receipt_summaries:
        if release_receipt.get("schema_version") != (
                "sentientos.production_chat_resource_release_receipt:v7"):
            continue
        cause = release_receipt.get("preemption_cause")
        cause_reference = (cause.get("cancellation_admission_decision_ref")
            if isinstance(cause, Mapping) else None)
        request_reference = (cause.get("active_inference_request_reference")
            if isinstance(cause, Mapping) else None)
        invocation = next((item for item in invocation_by_id.values()
            if isinstance(item.get("request"), Mapping)
            and isinstance(request_reference, Mapping)
            and all(item["request"].get(key) == request_reference.get(key)
                for key in ("request_id", "request_digest", "correlation_id"))), None)
        invocation_request = (invocation.get("request")
            if isinstance(invocation, Mapping) else None)
        invocation_linkage = (invocation_request.get("linkage")
            if isinstance(invocation_request, Mapping) else None)
        active_model_identity = (invocation_request.get("active_model_identity")
            if isinstance(invocation_request, Mapping) else None)
        release_model_digest = release_receipt.get("model_identity_digest")
        if (isinstance(release_model_digest, str)
                and release_model_digest.startswith("sha256:")):
            release_model_digest = release_model_digest[7:]
        from sentientos.local_model_authority import digest_payload
        valid_cause_link = (release_receipt.get(
                "preemption_release_linkage_posture") == "verified"
            and isinstance(invocation, Mapping)
            and invocation.get("receipt_id") == release_receipt.get(
                "preemption_cause_invocation_receipt_id")
            and invocation.get("receipt_digest") == release_receipt.get(
                "preemption_cause_invocation_receipt_digest")
            and invocation.get("status") == "cancelled"
            and invocation.get("cancellation_admission_decision_ref") == cause_reference
            and isinstance(invocation_linkage, Mapping)
            and invocation_linkage.get("serving_session_id") == release_receipt.get(
                "serving_session_id")
            and isinstance(active_model_identity, Mapping)
            and digest_payload(dict(active_model_identity)) == release_model_digest
            and release_receipt.get("preemption_cause_admission_decision_ref")
                == cause_reference)
        if not valid_cause_link:
            release_lineage_findings.append(
                "resource_release_preemption_cause_linkage_missing_or_mismatched:"
                + str(release_receipt.get("receipt_id")))
    # An invalidation can first cancel a running invocation, then release the
    # resident model on the next reconciliation pass. In that two-step path,
    # the release admission has its own decision reference, so the older
    # same-decision linkage above does not apply. Join the independently
    # admitted release and cancellation through the exact owner-minted
    # entitlement observation they both carry.
    for release_receipt in release_receipt_summaries:
        if release_receipt.get("trigger_kind") != "resource_entitlement_invalidated":
            continue
        resource_observation = release_receipt.get("resource_observation")
        entitlement_observation = (resource_observation.get(
            "resource_entitlement_observation")
            if isinstance(resource_observation, Mapping) else None)
        admission_record = release_receipt.get("release_admission_record")
        delegated = (admission_record.get("delegated_outcomes")
            if isinstance(admission_record, Mapping) else None)
        governor = (delegated.get("runtime_governor")
            if isinstance(delegated, Mapping) else None)
        evidence_refs = (governor.get("evidence_refs")
            if isinstance(governor, Mapping) else None)
        release_evidence = (evidence_refs.get("resource_observation_evidence")
            if isinstance(evidence_refs, Mapping) else None)
        admitted_entitlement = (release_evidence.get(
            "resource_entitlement_observation")
            if isinstance(release_evidence, Mapping) else None)
        if (not isinstance(release_evidence, Mapping)
                or release_evidence.get("status") != "current"
                or not isinstance(entitlement_observation, Mapping)
                or dict(entitlement_observation) != admitted_entitlement
                or not isinstance(entitlement_observation.get("observation_id"), str)
                or not isinstance(entitlement_observation.get("observation_digest"), str)):
            release_receipt["entitlement_preemption_linkage_posture"] = (
                "release_entitlement_evidence_unbound")
            release_lineage_findings.append(
                "resource_release_entitlement_preemption_evidence_unbound:"
                + str(release_receipt.get("receipt_id")))
            continue
        matching_invocations = []
        for invocation in invocation_by_id.values():
            if (invocation.get("status") != "cancelled"
                    or "cancelled_for_workload_transition" not in
                        invocation.get("reason_codes", ())
                    or invocation.get("schema_version") !=
                        "sentientos.local_model_invocation_receipt:v10"):
                continue
            decision = invocation.get("cancellation_admission_decision")
            decision_delegated = (decision.get("delegated_outcomes")
                if isinstance(decision, Mapping) else None)
            decision_governor = (decision_delegated.get("runtime_governor")
                if isinstance(decision_delegated, Mapping) else None)
            decision_evidence_refs = (decision_governor.get("evidence_refs")
                if isinstance(decision_governor, Mapping) else None)
            entitlement_evidence = (decision_evidence_refs.get(
                "resource_entitlement_evidence")
                if isinstance(decision_evidence_refs, Mapping) else None)
            preemption = (decision_evidence_refs.get("active_inference_preemption")
                if isinstance(decision_evidence_refs, Mapping) else None)
            entitlement_preemption_allowed = (
                isinstance(decision_governor, Mapping)
                and decision_governor.get("allowed") is True
                and decision_governor.get("reason") ==
                    "allowed_resource_entitlement_invalidation_inference_preemption"
                and isinstance(decision, Mapping)
                and decision.get("actor") ==
                    "production_chat_resource_entitlement_governor")
            invocation_model_digest = (preemption.get("model_identity_digest")
                if isinstance(preemption, Mapping) else None)
            release_model_digest = release_receipt.get("model_identity_digest")
            if isinstance(release_model_digest, str):
                release_model_digest = release_model_digest.removeprefix("sha256:")
            if (not entitlement_preemption_allowed
                    or not isinstance(entitlement_evidence, Mapping)
                    or entitlement_evidence.get("entitlement_status") != "invalidated"
                    or entitlement_evidence.get("observation_id")
                        != entitlement_observation.get("observation_id")
                    or entitlement_evidence.get("observation_digest")
                        != entitlement_observation.get("observation_digest")
                    or not isinstance(preemption, Mapping)
                    or preemption.get("preemption_kind")
                        != "resource_entitlement_invalidated"
                    or preemption.get("resource_entitlement_observation_id")
                        != entitlement_observation.get("observation_id")
                    or preemption.get("resource_entitlement_observation_digest")
                        != entitlement_observation.get("observation_digest")
                    or preemption.get("allocation_digest")
                        != entitlement_observation.get("allocation_digest")
                    or preemption.get("serving_session_id")
                        != release_receipt.get("serving_session_id")
                    or invocation_model_digest != release_model_digest):
                continue
            matching_invocations.append(invocation)
        if len(matching_invocations) > 1:
            release_receipt["entitlement_preemption_linkage_posture"] = "ambiguous"
            release_lineage_findings.append(
                "resource_release_entitlement_preemption_ambiguous:"
                + str(release_receipt.get("receipt_id")))
        elif matching_invocations:
            invocation = matching_invocations[0]
            reference = invocation.get("cancellation_preemption_ref")
            if not isinstance(reference, Mapping):
                release_receipt["entitlement_preemption_linkage_posture"] = (
                    "invocation_preemption_reference_missing")
                release_lineage_findings.append(
                    "resource_release_entitlement_preemption_reference_missing:"
                    + str(release_receipt.get("receipt_id")))
            else:
                release_receipt.update({
                    "entitlement_preemption_linkage_posture": "verified",
                    "entitlement_preemption_invocation_receipt_id":
                        invocation.get("receipt_id"),
                    "entitlement_preemption_invocation_receipt_digest":
                        invocation.get("receipt_digest"),
                    "entitlement_preemption_ref": dict(reference),
                })
        else:
            release_receipt["entitlement_preemption_linkage_posture"] = "not_linked"
    predecessor_invocation_by_id: dict[str, Mapping[str, Any]] = {}
    for predecessor in verified_predecessor_invocation_receipts:
        if not isinstance(predecessor, Mapping):
            raise ValueError("resource_predecessor_invocation_receipt_invalid")
        receipt_id = predecessor.get("receipt_id")
        receipt_digest = predecessor.get("receipt_digest")
        if (not isinstance(receipt_id, str) or not receipt_id
                or not isinstance(receipt_digest, str) or not receipt_digest):
            raise ValueError("resource_predecessor_invocation_receipt_identity_invalid")
        if receipt_id in predecessor_invocation_by_id:
            if dict(predecessor_invocation_by_id[receipt_id]) != dict(predecessor):
                raise ValueError("resource_predecessor_invocation_receipt_identity_conflict")
            raise ValueError("resource_predecessor_invocation_receipt_duplicate")
        target_receipt = invocation_by_id.get(receipt_id)
        if target_receipt is not None and dict(target_receipt) != dict(predecessor):
            raise ValueError("resource_invocation_receipt_identity_conflict")
        predecessor_invocation_by_id[receipt_id] = predecessor
    generation_attribution_by_receipt: dict[str, Mapping[str, Any]] = {}
    attribution_fields = {"invocation_receipt_id", "invocation_receipt_digest",
        "invocation_request_id", "invocation_request_digest", "chat_process_handoff",
        "attribution_posture", "currentness_posture"}
    for attribution in verified_chat_process_generation_attributions:
        if not isinstance(attribution, Mapping) or set(attribution) != attribution_fields:
            raise ValueError("chat_process_generation_attribution_invalid")
        receipt_id, receipt_digest = (attribution.get("invocation_receipt_id"),
                                      attribution.get("invocation_receipt_digest"))
        invocation_record = invocation_by_id.get(str(receipt_id))
        request = invocation_record.get("request") if isinstance(invocation_record, Mapping) else None
        handoff = attribution.get("chat_process_handoff")
        if (not isinstance(receipt_id, str) or not isinstance(receipt_digest, str)
                or not isinstance(attribution.get("invocation_request_id"), str)
                or not isinstance(attribution.get("invocation_request_digest"), str)
                or not isinstance(handoff, Mapping)
                or handoff.get("status") != "runtime_launcher_process_and_source_bound"
                or not isinstance(handoff.get("process_instance_id"), str)
                or not isinstance(handoff.get("software_generation_digest"), str)
                or attribution.get("attribution_posture")
                    != "invocation_receipt_and_historical_chat_handoff_verified"
                or attribution.get("currentness_posture")
                    != "historical_process_identity_not_reobserved_during_recovery"
                or not isinstance(request, Mapping)
                or invocation.get("receipt_digest") != receipt_digest
                or invocation.get("status") != "admitted_completed"
                or not isinstance(invocation.get("effects"), Mapping)
                or invocation["effects"].get("local_model_inference") is not True
                or not isinstance(invocation.get("output_digest"), str)
                or request.get("request_id") != attribution.get("invocation_request_id")
                or request.get("request_digest") != attribution.get("invocation_request_digest")):
            raise ValueError("chat_process_generation_attribution_binding_invalid")
        request_linkage = request.get("linkage")
        request_software = (request_linkage.get("software_generation_attribution")
            if isinstance(request_linkage, Mapping) else None)
        if not isinstance(request_software, Mapping):
            raise ValueError("chat_process_generation_request_linkage_missing")
        for key in ("handoff_id", "handoff_digest", "process_instance_id",
                "software_generation_digest", "startup_timestamp",
                "source_generation_scope", "configured_serving_operation_id"):
            if key in handoff and request_software.get(key) != handoff.get(key):
                raise ValueError("chat_process_generation_request_handoff_substitution")
        prior = generation_attribution_by_receipt.get(receipt_id)
        if prior is not None:
            if dict(prior) != dict(attribution):
                raise ValueError("chat_process_generation_attribution_identity_conflict")
            raise ValueError("chat_process_generation_attribution_duplicate")
        generation_attribution_by_receipt[receipt_id] = attribution
    allocation_by_digest = {str(item.get("allocation_digest")): item for item in allocation_rows if isinstance(item, Mapping)}
    ledger_receipts = {str(item.get("receipt_digest")): item for item in raw_receipts if isinstance(item, Mapping)}
    attempt_by_id = {str(item.get("attempt_id")): item for item in attempt_rows if isinstance(item, Mapping)}
    lineage_findings: list[str] = []
    lineage_findings.extend(release_lineage_findings)
    linked_effect_receipts: dict[str, str] = {}
    def normalized_host_observation_binding(value: Any) -> dict[str, Any] | None:
        if not isinstance(value, Mapping) or value.get("status") != "current":
            return None
        legacy_fields = (
            "evaluation_id", "semantic_digest", "epoch_id", "snapshot_id",
            "report_id", "report_digest", "observation_correlation_id",
            "observed_at", "pressure_labels", "cpu_utilization_percent",
            "ram_utilization_percent", "gpu_utilization_percent",
            "vram_utilization_percent", "thermal_zone_temperatures_c",
            "gpu_telemetry_available", "gpu_telemetry_complete",
            "gpu_telemetry_sources")
        policy_fields = (
            "policy_decision_id", "policy_decision_status",
            "policy_decision_digest", "policy_proposal_only")
        policy_field_count = sum(key in value for key in policy_fields)
        if policy_field_count not in {0, len(policy_fields)}:
            return None
        policy_artifact_present = "policy_decision" in value
        if policy_artifact_present != bool(policy_field_count):
            return None
        policy_artifact = value.get("policy_decision")
        if policy_artifact_present:
            policy_decision = (host_resource_policy_decision_from_dict(policy_artifact)
                if isinstance(policy_artifact, Mapping) else None)
            if (policy_decision is None
                    or host_resource_policy_decision_digest(policy_decision)
                        != value.get("policy_decision_digest")
                    or policy_decision.decision_id != value.get("policy_decision_id")
                    or policy_decision.status != value.get("policy_decision_status")
                    or policy_decision.proposal_only is not True):
                return None
        fields = (legacy_fields + (policy_fields if policy_field_count else ())
            + (("policy_decision",) if policy_artifact_present else ()))
        if not all(key in value for key in fields):
            return None
        if policy_field_count:
            policy_digest = value.get("policy_decision_digest")
            if (not isinstance(value.get("policy_decision_id"), str)
                    or not value.get("policy_decision_id")
                    or not isinstance(value.get("policy_decision_status"), str)
                    or not value.get("policy_decision_status")
                    or not isinstance(policy_digest, str)
                    or re.fullmatch(r"[0-9a-f]{64}", policy_digest) is None
                    or value.get("policy_proposal_only") is not True):
                return None
        labels = value.get("pressure_labels")
        if (not isinstance(labels, (list, tuple))
                or not all(isinstance(label, str) for label in labels)):
            return None
        raw_sources = value.get("gpu_telemetry_sources")
        if not isinstance(raw_sources, (list, tuple)):
            return None
        sources = []
        attribution_scope_present = False
        for source in raw_sources:
            if not isinstance(source, Mapping):
                return None
            base_fields = {"collector_id", "status", "source"}
            attribution_fields = base_fields | {"sample_scope",
                "per_process_attribution_available"}
            if (frozenset(source) not in {frozenset(base_fields),
                    frozenset(attribution_fields)}
                    or not all(isinstance(source.get(key), str) and source.get(key)
                        and len(source[key]) <= 128 for key in base_fields)):
                return None
            normalized_source = {key: source[key]
                for key in ("collector_id", "status", "source")}
            if set(source) == attribution_fields:
                attribution = source.get("per_process_attribution_available")
                if (not isinstance(source.get("sample_scope"), str)
                        or not source["sample_scope"]
                        or len(source["sample_scope"]) > 128
                        or (attribution is not None and type(attribution) is not bool)):
                    return None
                attribution_scope_present = True
                normalized_source.update({key: source[key] for key in (
                    "sample_scope", "per_process_attribution_available")})
            sources.append(normalized_source)
        thermal = value.get("thermal_zone_temperatures_c")
        if not isinstance(thermal, Mapping):
            return None
        return {"schema_version": (
                "sentientos.resource_admission_host_observation_binding:v4"
                if attribution_scope_present else
                "sentientos.resource_admission_host_observation_binding:v3"
                if policy_artifact_present else
                "sentientos.resource_admission_host_observation_binding:v2"
                if policy_field_count else
                "sentientos.resource_admission_host_observation_binding:v1"),
            "status": "current",
            **{key: (tuple(sorted(set(labels))) if key == "pressure_labels"
                else dict(thermal) if key == "thermal_zone_temperatures_c"
                else tuple(sources) if key == "gpu_telemetry_sources"
                else value[key]) for key in fields}}

    for invocation in invocation_receipts[-max_invocation_receipts:]:
        reason_codes = invocation.get("reason_codes")
        if (isinstance(reason_codes, (list, tuple))
                and "cancelled_for_workload_transition" in reason_codes):
            cancellation_ref = invocation.get("cancellation_admission_decision_ref")
            if (not isinstance(cancellation_ref, str)
                    or not cancellation_ref.startswith("kernel_decision:")
                    or len(cancellation_ref) <= len("kernel_decision:")):
                lineage_findings.append(
                    f"workload_preemption_admission_linkage_missing:{invocation.get('receipt_id')}")
                workload_preemption_admission_posture_by_receipt[str(
                    invocation.get("receipt_id"))] = "missing_or_invalid_reference"
            elif (invocation.get("schema_version") in {
                    "sentientos.local_model_invocation_receipt:v6",
                    "sentientos.local_model_invocation_receipt:v7",
                    "sentientos.local_model_invocation_receipt:v8",
                    "sentientos.local_model_invocation_receipt:v9",
                    "sentientos.local_model_invocation_receipt:v10"}
                    and isinstance(invocation.get("cancellation_admission_decision"), Mapping)
                    and invocation["cancellation_admission_decision"].get(
                        "admission_decision_ref") == cancellation_ref):
                workload_preemption_admission_posture_by_receipt[str(
                    invocation.get("receipt_id"))] = (
                        "verified_receipt_bound_kernel_record"
                        if invocation.get("schema_version") in {
                            "sentientos.local_model_invocation_receipt:v7",
                            "sentientos.local_model_invocation_receipt:v8",
                            "sentientos.local_model_invocation_receipt:v9",
                            "sentientos.local_model_invocation_receipt:v10"}
                        else "verified_receipt_bound_decision")
            else:
                workload_preemption_admission_posture_by_receipt[str(
                    invocation.get("receipt_id"))] = "legacy_reference_only"
                lineage_findings.append(
                    f"workload_preemption_admission_decision_unverified:{invocation.get('receipt_id')}")
        admission_witness = admission_by_receipt.get(str(invocation.get("receipt_id")))
        witness_binding = (admission_witness.get("resource_allocation_binding")
            if isinstance(admission_witness, Mapping) else None)
        admission_allocation_digest = (witness_binding.get("allocation_digest")
            if isinstance(witness_binding, Mapping) else None)
        if (verified_inference_admission_decisions is not None
                and (invocation.get("resource_allocation_digest") is not None
                    or (invocation.get("status") in {
                            "resource_denied", "denied", "deferred"}
                        and isinstance(invocation.get("effects"), Mapping)
                        and invocation["effects"].get("local_model_inference") is False
                        and admission_allocation_digest in allocation_by_digest))):
            request = invocation.get("request")
            request_id = request.get("request_id") if isinstance(request, Mapping) else None
            request_digest = request.get("request_digest") if isinstance(request, Mapping) else None
            correlation_id = request.get("correlation_id") if isinstance(request, Mapping) else None
            allocation = allocation_by_digest.get(str(
                invocation.get("resource_allocation_digest")
                or admission_allocation_digest))
            allocation_binding = (admission_witness.get("resource_allocation_binding")
                if isinstance(admission_witness, Mapping) else None)
            expected_binding = ({
                "schema_version": (
                    "sentientos.governed_local_model_resource_allocation_admission_context:v1"),
                "allocation_id": allocation.get("allocation_id"),
                "allocation_digest": allocation.get("allocation_digest"),
                "allocator_id": allocation.get("allocator_id"),
                "resource_kind": allocation.get("resource_kind"),
                "policy_digest": allocation.get("policy_digest"),
                "policy_epoch": allocation.get("epoch"),
                "principal_binding_digest": allocation.get("principal_binding_digest"),
            } if isinstance(allocation, Mapping) else None)
            host_binding_posture = "not_verified"
            witness_schema = (admission_witness.get("schema_version")
                if isinstance(admission_witness, Mapping) else None)
            request_linkage = request.get("linkage") if isinstance(request, Mapping) else None
            request_host_observation = (request_linkage.get("host_resource_observation")
                if isinstance(request_linkage, Mapping) else None)
            host_binding = (admission_witness.get("host_resource_observation_binding")
                if isinstance(admission_witness, Mapping)
                and witness_schema in {
                    "sentientos.resource_bound_inference_admission_witness:v2",
                    "sentientos.resource_bound_inference_admission_witness:v3",
                    "sentientos.resource_bound_inference_admission_witness:v4"}
                else None)
            if isinstance(request_host_observation, Mapping):
                if request_host_observation.get("status") == "current":
                    expected_host_binding = normalized_host_observation_binding(
                        request_host_observation)
                    if (expected_host_binding is None
                            or not isinstance(host_binding, Mapping)
                            or dict(host_binding) != expected_host_binding):
                        lineage_findings.append(
                            f"inference_host_observation_linkage_missing_or_mismatched:{invocation.get('receipt_id')}")
                        host_binding_posture = "degraded_current_observation_unbound"
                    else:
                        host_binding_posture = "verified_current_observation"
                else:
                    host_binding_posture = "not_current_observation"
            else:
                host_binding_posture = "not_provided"
            if (not isinstance(admission_witness, Mapping)
                    or frozenset(admission_witness) not in {frozenset(witness_v1_fields),
                        frozenset(witness_v2_fields), frozenset(witness_v3_fields),
                        frozenset(witness_v4_fields)}
                    or (witness_schema == "sentientos.resource_bound_inference_admission_witness:v1"
                        and isinstance(request_host_observation, Mapping)
                        and request_host_observation.get("status") == "current")
                    or admission_witness.get("invocation_receipt_id") != invocation.get("receipt_id")
                    or admission_witness.get("invocation_receipt_digest") != invocation.get("receipt_digest")
                    or admission_witness.get("request_id") != request_id
                    or admission_witness.get("request_digest") != request_digest
                    or admission_witness.get("correlation_id") != correlation_id
                    or not isinstance(correlation_id, str)
                    or (invocation.get("schema_version") in {
                        "sentientos.local_model_invocation_receipt:v8",
                        "sentientos.local_model_invocation_receipt:v9",
                        "sentientos.local_model_invocation_receipt:v10"}
                        and witness_schema not in {
                            "sentientos.resource_bound_inference_admission_witness:v3",
                            "sentientos.resource_bound_inference_admission_witness:v4"})
                    or admission_witness.get("admission_decision_ref")
                        != invocation.get("admission_decision_ref")
                    or admission_witness.get("admission_decision_ref")
                        != f"kernel_decision:{correlation_id}"
                    or (witness_schema ==
                        "sentientos.resource_bound_inference_admission_witness:v3"
                        and admission_witness.get("admission_decision_record")
                            != invocation.get("admission_decision_record"))
                    or (witness_schema ==
                        "sentientos.resource_bound_inference_admission_witness:v4"
                        and (admission_witness.get("admission_decision_record")
                                != invocation.get("admission_decision_record")
                            or not isinstance(invocation.get(
                                "admission_decision_record"), Mapping)
                            or admission_witness.get("admission_final_disposition")
                                != invocation["admission_decision_record"].get(
                                    "final_disposition")
                            or admission_witness.get("admission_outcome")
                                != invocation["admission_decision_record"].get(
                                    "outcome")
                            or invocation.get("status") != (
                                "deferred" if admission_witness.get(
                                    "admission_outcome") == "defer" else "denied")))
                    or not isinstance(allocation_binding, Mapping)
                    or dict(allocation_binding) != expected_binding):
                lineage_findings.append(
                    f"inference_admission_linkage_missing_or_mismatched:{invocation.get('receipt_id')}")
            host_observation_binding_posture_by_receipt[str(
                invocation.get("receipt_id"))] = host_binding_posture
        allocation_digest = invocation.get("resource_allocation_digest")
        attempt_id = invocation.get("resource_attempt_id")
        receipt_digests = tuple(invocation.get("resource_consumption_receipt_digests") or ())
        # Historical receipts predating resource custody have no linkage and
        # remain valid invocation evidence; they cannot be verified as resource
        # linked, but must not be reported as a lineage failure.
        if allocation_digest is None and attempt_id is None and not receipt_digests:
            # Legacy unlinked invocation receipts remain compatible, but a new
            # schema-v2 receipt paired with a ledger effect receipt must retain
            # its linkage fields. A crash between ledger reconciliation and
            # final receipt publication is incomplete custody, not legacy data.
            if (invocation.get("schema_version") in
                    _DIGEST_BOUND_INVOCATION_RECEIPT_SCHEMAS
                    and any(isinstance(item, Mapping)
                        and item.get("state") == "reconciled"
                        and item.get("effect_receipt_digest") == invocation.get("receipt_digest")
                        for item in raw_receipts)):
                lineage_findings.append(
                    f"invocation_resource_linkage_missing:{invocation.get('receipt_id')}")
            continue
        allocation = allocation_by_digest.get(str(allocation_digest))
        if allocation is None:
            lineage_findings.append(f"allocation_missing:{allocation_digest}")
        attempt = attempt_by_id.get(str(attempt_id))
        if attempt is None:
            lineage_findings.append(f"attempt_missing:{attempt_id}")
        elif allocation is not None and attempt.get("allocation_id") != allocation.get("allocation_id"):
            lineage_findings.append(f"attempt_allocation_substitution:{attempt_id}")
        linked = [item for item in raw_receipts if isinstance(item, Mapping) and item.get("attempt_id") == attempt_id]
        valid_receipt_digests = all(
            isinstance(receipt_digest_value, str) and bool(receipt_digest_value)
            for receipt_digest_value in receipt_digests)
        reported_receipt_digests = set(receipt_digests) if valid_receipt_digests else set()
        if (not receipt_digests or not valid_receipt_digests
                or any(receipt_digest_value not in ledger_receipts
                    for receipt_digest_value in reported_receipt_digests)):
            lineage_findings.append(f"consumption_receipt_missing:{attempt_id}")
        if linked:
            # The attempt-begun receipt proves the pre-inference debit gate and
            # intentionally is not part of the invocation's post-inference
            # linkage. Every receipt appended after that gate must be bound by
            # the invocation, however; a subset would conceal omitted measured
            # or reconciled consumption evidence.
            attempt_consumption_receipts = [
                item for item in linked if item.get("state") != "attempt_begun"]
            actual_receipt_digests = {
                str(item.get("receipt_digest")) for item in attempt_consumption_receipts}
            if (not valid_receipt_digests
                    or len(reported_receipt_digests) != len(receipt_digests)
                    or reported_receipt_digests != actual_receipt_digests):
                lineage_findings.append(f"consumption_receipt_set_mismatch:{attempt_id}")
        for receipt_digest_value in receipt_digests:
            linked_receipt = ledger_receipts.get(str(receipt_digest_value))
            if linked_receipt is None:
                continue
            if linked_receipt.get("attempt_id") != attempt_id:
                lineage_findings.append(f"consumption_attempt_substitution:{attempt_id}")
            if allocation is not None and linked_receipt.get("allocation_digest") != allocation.get("allocation_digest"):
                lineage_findings.append(f"consumption_allocation_substitution:{attempt_id}")
            if allocation is not None and linked_receipt.get("principal_binding_digest") != allocation.get("principal_binding_digest"):
                lineage_findings.append(f"consumption_principal_substitution:{attempt_id}")
        reconciled = [item for item in linked if item.get("state") == "reconciled"]
        matching_reconciled = [item for item in reconciled if item.get("effect_receipt_digest") == invocation.get("receipt_digest")]
        if len(matching_reconciled) != 1:
            lineage_findings.append(f"effect_receipt_mismatch:{attempt_id}")
        effect_digest = str(invocation.get("receipt_digest"))
        prior_attempt = linked_effect_receipts.get(effect_digest)
        if prior_attempt is not None and prior_attempt != str(attempt_id):
            lineage_findings.append(f"effect_receipt_reused:{effect_digest}")
        linked_effect_receipts[effect_digest] = str(attempt_id)
    invocation_by_effect = {str(item.get("receipt_digest")): item for item in invocation_receipts[-max_invocation_receipts:]}
    for item in raw_receipts:
        if not isinstance(item, Mapping) or item.get("state") != "reconciled":
            continue
        observed_effect_digest = item.get("effect_receipt_digest")
        if observed_effect_digest is not None and observed_effect_digest not in invocation_by_effect:
            lineage_findings.append(f"invocation_receipt_missing:{observed_effect_digest}")
        measurement = item.get("resource_specific_measurement")
        backend_observation = (measurement.get("backend_resource_observation")
            if isinstance(measurement, Mapping) else None)
        if backend_observation is None:
            continue
        linked_invocation = invocation_by_effect.get(str(observed_effect_digest))
        if not isinstance(linked_invocation, Mapping):
            lineage_findings.append(
                f"backend_observation_invocation_missing:{observed_effect_digest}"
            )
            continue
        completion = linked_invocation.get("backend_completion")
        metrics = (completion.get("invocation_resources")
            if isinstance(completion, Mapping)
            and completion.get("schema_version") ==
                "sentientos.llama_cpp_completion_observation:v3" else None)
        cancellation_observation = linked_invocation.get(
            "cancellation_resource_observation")
        expected_observation = (dict(cancellation_observation)
            if isinstance(cancellation_observation, Mapping) else ({
                "schema_version": (
                    "sentientos.governed_local_model_backend_resource_observation:v1"),
                "backend": "llama_cpp",
                "observation_source": "exact_runtime_worker_process",
                "user_cpu_seconds": metrics.get("user_cpu_seconds"),
                "system_cpu_seconds": metrics.get("system_cpu_seconds"),
                "wall_seconds": metrics.get("wall_seconds"),
                "process_peak_rss_bytes": metrics.get("process_peak_rss_bytes"),
            } if isinstance(metrics, Mapping) else None))
        if (not isinstance(backend_observation, Mapping)
                or dict(backend_observation) != expected_observation):
            lineage_findings.append(
                f"backend_resource_observation_receipt_mismatch:{item.get('attempt_id')}")
    receipt_states_by_attempt: dict[str, set[str]] = {}
    for item in raw_receipts:
        if isinstance(item, Mapping):
            receipt_states_by_attempt.setdefault(str(item.get("attempt_id")), set()).add(str(item.get("state")))
    incomplete_attempt_ids: list[str] = []
    for attempt in attempt_rows:
        if not isinstance(attempt, Mapping):
            continue
        attempt_id = str(attempt.get("attempt_id"))
        states = receipt_states_by_attempt.get(attempt_id, set())
        status = attempt.get("status")
        if (status == "provisional" or
                status == "begun" and "reconciled" not in states or
                status == "restored" and "attempted_not_begun" not in states):
            incomplete_attempt_ids.append(attempt_id)
    receipts = []
    for receipt in raw_receipts[-min(max_receipts, 16):]:
        item = dict(receipt)
        measurement = dict(item.get("resource_specific_measurement", {}))
        measurement_posture = {
            "call_units": "measured" if measurement.get("call_units_consumed") in (0, 1) else "unknown",
            "generated_output_size": "measured" if isinstance(measurement.get("generated_output_size_bytes"), int) else "unknown",
            "returned_output_size": "measured" if isinstance(measurement.get("returned_output_size_bytes"), int) else "unknown",
            "latency": "measured" if isinstance(measurement.get("latency_ms"), int) else "unknown",
            "backend_process_cpu_rss": ("backend_reported_measurement"
                if isinstance(measurement.get("backend_resource_observation"), Mapping)
                else "unknown"),
            "token_count": "unknown",
            "shared_host_cpu_gpu": "unknown_without_independent_observation",
        }
        receipts.append({key: item.get(key) for key in (
            "receipt_id", "receipt_digest", "allocation_digest", "principal_binding_digest", "attempt_id",
            "state", "observed_at", "previous_receipt_digest", "effect_receipt_digest",
            "resource_specific_measurement")})
        receipts[-1]["measurement_posture"] = measurement_posture
    all_allocations = tuple(snapshot["allocations"])
    all_attempts = tuple(snapshot["attempts"])
    selected_allocations = all_allocations[-16:]
    selected_attempts = all_attempts[-max_attempts:]
    selected_invocations = tuple(invocation_receipts[-min(max_invocation_receipts, 16):])

    def resource_admission_projection(invocation: Mapping[str, Any]
            ) -> Mapping[str, Any]:
        witness = admission_by_receipt.get(str(invocation.get("receipt_id")))
        binding = (witness.get("resource_allocation_binding")
            if isinstance(witness, Mapping) else None)
        allocation_digest = (binding.get("allocation_digest")
            if isinstance(binding, Mapping) else None)
        outcome = (witness.get("admission_outcome", "allow")
            if isinstance(witness, Mapping) else None)
        if (isinstance(witness, Mapping) and outcome == "defer"
                and invocation.get("resource_allocation_digest") is None
                and allocation_digest in allocation_by_digest):
            posture = "verified_deferred_before_attempt"
        elif (isinstance(witness, Mapping) and outcome == "deny"
                and invocation.get("resource_allocation_digest") is None
                and allocation_digest in allocation_by_digest):
            posture = "verified_denied_before_attempt"
        elif (invocation.get("status") == "resource_denied"
                and invocation.get("resource_allocation_digest") is None
                and allocation_digest in allocation_by_digest):
            posture = "verified_allocator_denial_before_attempt"
        elif invocation.get("resource_allocation_digest") is not None:
            posture = "attempt_linked"
        else:
            posture = "unlinked"
        return {
            "resource_admission_allocation_digest": allocation_digest,
            "resource_admission_outcome": outcome,
            "resource_admission_posture": posture,
        }

    compact_invocations = tuple({
        "receipt_id": invocation.get("receipt_id"),
        "receipt_digest": invocation.get("receipt_digest"),
        "request_id": (invocation.get("request", {}).get("request_id")
            if isinstance(invocation.get("request"), Mapping) else None),
        "request_digest": (invocation.get("request", {}).get("request_digest")
            if isinstance(invocation.get("request"), Mapping) else None),
        "status": invocation.get("status"), "purpose": invocation.get("purpose"),
        "local_model_inference": (
            invocation.get("effects", {}).get("local_model_inference")
            if isinstance(invocation.get("effects"), Mapping) else None),
        "authority_map_digest": (invocation.get("request", {}).get("authority_map_digest")
            if isinstance(invocation.get("request"), Mapping) else None),
        "model_id": (invocation.get("request", {}).get("model_id")
            if isinstance(invocation.get("request"), Mapping) else None),
        "model_artifact_digest": (invocation.get("request", {}).get("model_artifact_digest")
            if isinstance(invocation.get("request"), Mapping) else None),
        "observed_at": invocation.get("observed_at"),
        "resource_allocation_digest": invocation.get("resource_allocation_digest"),
        **resource_admission_projection(invocation),
        "resource_attempt_id": invocation.get("resource_attempt_id"),
        "resource_consumption_receipt_digests": invocation.get("resource_consumption_receipt_digests"),
        "resource_linkage_digest": invocation.get("resource_linkage_digest"),
        "admission_decision_ref": admission_by_receipt.get(
            str(invocation.get("receipt_id")), {}).get("admission_decision_ref"),
        "admission_decision_record": invocation.get("admission_decision_record"),
        "cancellation_admission_decision_ref": invocation.get(
            "cancellation_admission_decision_ref"),
        "cancellation_admission_decision": invocation.get(
            "cancellation_admission_decision"),
        "cancellation_admission_record": invocation.get(
            "cancellation_admission_record"),
        **({"cancellation_preemption_ref": dict(
                invocation["cancellation_preemption_ref"])}
            if isinstance(invocation.get("cancellation_preemption_ref"), Mapping)
            else {}),
        "workload_preemption_admission_posture":
            workload_preemption_admission_posture_by_receipt.get(
                str(invocation.get("receipt_id")), "not_required"),
        "host_resource_observation_binding_posture":
            host_observation_binding_posture_by_receipt.get(
                str(invocation.get("receipt_id")), "not_verified"),
        "host_resource_observation_admission_binding": admission_by_receipt.get(
            str(invocation.get("receipt_id")), {}).get(
                "host_resource_observation_binding"),
        "chat_process_handoff_digest": (
            generation_attribution_by_receipt.get(str(invocation.get("receipt_id")), {})
                .get("chat_process_handoff", {}).get("handoff_digest")
            if isinstance(generation_attribution_by_receipt.get(str(invocation.get("receipt_id")), {}).get(
                "chat_process_handoff"), Mapping) else None),
    } for invocation in selected_invocations)
    selected_generation_attributions = tuple(
        dict(generation_attribution_by_receipt[str(invocation.get("receipt_id"))])
        for invocation in selected_invocations
        if str(invocation.get("receipt_id")) in generation_attribution_by_receipt)
    retention_incomplete = (len(all_allocations) > 16 or len(all_attempts) > max_attempts
        or len(raw_receipts) > min(max_receipts, 16)
        or len(invocation_receipts) > min(max_invocation_receipts, 16)
        or len(release_receipt_summaries) > 16
        or len(incomplete_attempt_ids) > 64 or len(set(lineage_findings)) > 64)
    bounded_lineage_findings = tuple(sorted(set(lineage_findings)))
    bounded_incomplete_attempt_ids = tuple(sorted(incomplete_attempt_ids))
    payload = {"ledger_schema": snapshot["schema"], "ledger_digest": snapshot["ledger_digest"],
               "source_identity": selected_source_identity,
               "allocations": tuple(dict(item) for item in selected_allocations),
               "allocation_count": len(all_allocations),
               "attempts": tuple(dict(item) for item in selected_attempts),
               "attempt_count": len(all_attempts),
               "consumption_receipts": tuple(receipts),
               "consumption_receipt_count": len(raw_receipts),
               "invocation_receipts": compact_invocations,
               "invocation_receipt_count": len(invocation_receipts),
               "resource_release_receipts": tuple(release_receipt_summaries[-16:]),
               "resource_release_receipt_count": len(release_receipt_summaries),
               "resource_release_receipt_posture": (
                   "not_requested" if verified_resource_release_receipts is None
                   else "degraded" if release_lineage_findings
                   else "verified" if release_receipt_summaries
                   else "verified_no_release_receipts"),
               "game_resource_recovery_hold_count": (
                   0 if verified_game_resource_recovery_holds is None
                   else len(verified_game_resource_recovery_holds)),
               "game_resource_recovery_holds": tuple(game_recovery_hold_summaries),
               "game_resource_recovery_posture": (
                   "not_requested" if verified_game_resource_recovery_holds is None
                   else game_resource_recovery_posture),
               "game_resource_recovery_release_linkage_posture": (
                   "not_requested" if verified_game_resource_recovery_holds is None
                       or verified_resource_release_receipts is None else
                   "verified" if game_recovery_hold_summaries
                       and all(state == "verified"
                           for state in game_recovery_release_linkage_states) else
                   "verified_no_holds" if not game_recovery_hold_summaries
                       and game_recovery_custody_posture in {
                           "not_requested", "verified_no_recovery_holds",
                           "verified_recovery_cleared"} else
                   "degraded"),
               "inference_admission_decision_count": len(admission_by_receipt),
               "inference_admission_decision_posture": (
                   "not_requested" if verified_inference_admission_decisions is None
                   else "verified" if not any("inference_admission_linkage" in item for item in lineage_findings)
                   else "degraded"),
               "verified_chat_process_generation_attributions": selected_generation_attributions,
               "chat_process_generation_posture": (
                   "unknown_no_completed_invocations" if not any(
                       item.get("status") == "admitted_completed"
                       and isinstance(item.get("effects"), Mapping)
                       and item["effects"].get("local_model_inference") is True
                       for item in invocation_receipts)
                   else "verified" if len(generation_attribution_by_receipt) == sum(
                       1 for item in invocation_receipts
                       if item.get("status") == "admitted_completed"
                       and isinstance(item.get("effects"), Mapping)
                       and item["effects"].get("local_model_inference") is True)
                   else "partial_legacy_or_unavailable" if generation_attribution_by_receipt
                   else "unknown_legacy_or_unavailable"),
               "attribution_posture": "receipt_bound_only",
               "shared_host_usage_attribution": "unknown_without_independent_observation",
               "retention_posture": "bounded_tail_incomplete" if retention_incomplete else "complete",
               "recovery_posture": "incomplete_attempts_present" if incomplete_attempt_ids else "reconciled_or_restored",
               "incomplete_attempt_ids": bounded_incomplete_attempt_ids[:64],
               "incomplete_attempt_count": len(bounded_incomplete_attempt_ids),
               "lineage_posture": "verified" if not lineage_findings else "degraded",
               "lineage_findings": bounded_lineage_findings[:64],
               "lineage_finding_count": len(bounded_lineage_findings)}
    game_recovery_posture_complete = payload["game_resource_recovery_posture"] in {
        "not_requested", "verified_no_recovery_holds", "verified_recovery_cleared"}
    game_recovery_release_linkage_complete = (
        not game_recovery_hold_summaries
        or payload["game_resource_recovery_release_linkage_posture"] == "verified")
    resource_observation_complete = (
        not lineage_findings
        and not release_lineage_findings
        and payload["recovery_posture"] == "reconciled_or_restored"
        and game_recovery_posture_complete
        and game_recovery_release_linkage_complete)
    record = {"source_kind": WorldStateSourceKind.RESOURCE_GOVERNOR.value,
             "source_id": "governed_local_model_resource_consumption",
             "schema_version": RESOURCE_CONSUMPTION_WORLD_STATE_SCHEMA,
             "subject_kind": "causal_resource_consumption",
             "subject_id": str(snapshot["ledger_digest"]), "stage": "observation",
             "disposition": "recorded" if resource_observation_complete else "degraded",
             "evidence_strength": "receipt_bound" if resource_observation_complete else "incomplete",
             "effect_claimed": False, "effect_proven": False,
             # The ledger receipt's event time is historical custody. Do not
             # let a restart/reprojection timestamp make old consumption
             # appear to be a fresh observation to epistemic consumers.
             "observed_at": None, "retrieved_at": observed_at, "payload": payload}
    output = [{**record, "digest": record_digest(record)}]
    for attribution in selected_generation_attributions:
        handoff = attribution["chat_process_handoff"]
        invocation = invocation_by_id[str(attribution["invocation_receipt_id"])]
        request = invocation.get("request") if isinstance(invocation, Mapping) else {}
        payload = {
            "invocation_receipt_id": attribution["invocation_receipt_id"],
            "invocation_receipt_digest": attribution["invocation_receipt_digest"],
            "invocation_request_id": attribution["invocation_request_id"],
            "invocation_request_digest": attribution["invocation_request_digest"],
            "chat_process_handoff": dict(handoff),
            "verified_chat_process_generation_attributions": [dict(attribution)],
            "software_generation_digest": handoff.get("software_generation_digest"),
            "software_generation_scope": handoff.get("source_generation_scope"),
            "loaded_code_identity_posture": "not_independently_attested",
            "process_identity_scope": "installation_bound_launcher_handoff_process_identity",
            "process_instance_id": handoff.get("process_instance_id"),
            "process_startup_timestamp": handoff.get("startup_timestamp"),
            "invocation_observed_at": invocation.get("observed_at"),
            "invocation_time_posture": "receipt_custody_metadata_not_in_semantic_digest",
            "attribution_posture": attribution["attribution_posture"],
            "process_currentness": attribution["currentness_posture"],
            "invocation_status": invocation.get("status"),
            "resource_allocation_digest": invocation.get("resource_allocation_digest"),
            "resource_attempt_id": invocation.get("resource_attempt_id"),
            "resource_consumption_receipt_digests": list(
                invocation.get("resource_consumption_receipt_digests") or ()),
            "resource_effect_receipt_digest": invocation.get("receipt_digest"),
            "resource_lineage_posture": "invocation_bound_ledger_reconciliation_is_sibling_evidence",
            "model_id": request.get("model_id") if isinstance(request, Mapping) else None,
            "model_artifact_digest": request.get("model_artifact_digest") if isinstance(request, Mapping) else None,
            "active_model_identity": request.get("active_model_identity") if isinstance(request, Mapping) else None,
            "installation_identity": selected_source_identity.get("installation_identity"),
            "provisioning_id": selected_source_identity.get("provisioning_id"),
            "manifest_digest": selected_source_identity.get("manifest_digest"),
            "historical_only": True,
            "effect_authority": False,
        }
        source_id = ("chat_process_invocation:" + str(attribution["invocation_receipt_id"])
            + ":" + str(attribution["invocation_receipt_digest"])
            + ":" + str(handoff.get("handoff_digest", "")))
        request_linkage = request.get("linkage") if isinstance(request, Mapping) else None
        request_linkage = request_linkage if isinstance(request_linkage, Mapping) else {}
        caller_context = request_linkage.get("caller_context")
        caller_context = caller_context if isinstance(caller_context, Mapping) else None
        predecessor_reference = (caller_context.get("verified_predecessor_invocation")
            if isinstance(caller_context, Mapping) else None)
        predecessor_reference_posture = "no_verified_predecessor_reference"
        if predecessor_reference is not None:
            expected_predecessor_fields = {
                "receipt_id", "receipt_digest", "request_id", "source_user_turn_id"}
            if (not isinstance(predecessor_reference, Mapping)
                    or set(predecessor_reference) != expected_predecessor_fields
                    or not isinstance(predecessor_reference.get("receipt_id"), str)
                    or re.fullmatch(r"lmrec-[0-9a-f]{24}",
                        predecessor_reference["receipt_id"]) is None
                    or not isinstance(predecessor_reference.get("receipt_digest"), str)
                    or re.fullmatch(r"[0-9a-f]{64}",
                        predecessor_reference["receipt_digest"]) is None
                    or not isinstance(predecessor_reference.get("request_id"), str)
                    or re.fullmatch(r"lmreq-[0-9a-f]{24}",
                        predecessor_reference["request_id"]) is None
                    or not isinstance(predecessor_reference.get("source_user_turn_id"), str)
                    or re.fullmatch(r"turn-[0-9a-f]{24}",
                        predecessor_reference["source_user_turn_id"]) is None
                    or predecessor_reference.get("receipt_id") == invocation.get("receipt_id")):
                raise ValueError("chat_process_invocation_predecessor_reference_invalid")
            predecessor_receipt = (invocation_by_id.get(predecessor_reference["receipt_id"])
                or predecessor_invocation_by_id.get(predecessor_reference["receipt_id"]))
            if predecessor_receipt is None:
                predecessor_reference_posture = (
                    "receipt_bound_predecessor_not_in_bounded_projection")
            else:
                predecessor_request = predecessor_receipt.get("request")
                predecessor_linkage = (predecessor_request.get("linkage")
                    if isinstance(predecessor_request, Mapping) else None)
                predecessor_caller = (predecessor_linkage.get("caller_context")
                    if isinstance(predecessor_linkage, Mapping) else None)
                if not isinstance(caller_context, Mapping):
                    raise ValueError("resource_predecessor_caller_context_invalid")
                predecessor_session_id = caller_context.get("session_id")
                if (predecessor_receipt.get("receipt_digest")
                        != predecessor_reference["receipt_digest"]
                        or predecessor_receipt.get("status") != "admitted_completed"
                        or not isinstance(predecessor_receipt.get("effects"), Mapping)
                        or predecessor_receipt["effects"].get("local_model_inference") is not True
                        or not isinstance(predecessor_request, Mapping)
                        or predecessor_request.get("request_id")
                            != predecessor_reference["request_id"]
                        or not isinstance(predecessor_caller, Mapping)
                        or predecessor_caller.get("session_id") != predecessor_session_id
                        or predecessor_caller.get("user_turn_id")
                            != predecessor_reference["source_user_turn_id"]):
                    raise ValueError("chat_process_invocation_predecessor_receipt_mismatch")
                predecessor_reference_posture = (
                    "exact_predecessor_receipt_and_source_turn_reconciled")
        payload["predecessor_invocation_reference"] = (
            dict(predecessor_reference)
            if isinstance(predecessor_reference, Mapping) else None)
        payload["predecessor_invocation_reference_posture"] = predecessor_reference_posture
        serving_reference_fields = ("serving_receipt_id", "serving_receipt_semantic_digest",
            "serving_operation_attempt_id", "serving_operation_attempt_semantic_digest")
        serving_reference_values = [request_linkage.get(key) for key in serving_reference_fields]
        serving_lineage_posture = "historically_unbound"
        if any(value is not None for value in serving_reference_values):
            if any(not isinstance(value, str) or not value for value in serving_reference_values):
                raise ValueError("chat_process_invocation_serving_lineage_incomplete")
            receipt_id, receipt_digest, attempt_id, attempt_digest = serving_reference_values
            history_matches = []
            for history in verified_serving_operation_history:
                if (not isinstance(history, Mapping)
                        or history.get("history_semantic_digest") != semantic_digest({
                            key: value for key, value in history.items()
                            if key != "history_semantic_digest"})):
                    raise ValueError("chat_process_invocation_serving_history_invalid")
                receipt = history.get("receipt")
                if (isinstance(receipt, Mapping)
                        and receipt.get("receipt_id") == receipt_id
                        and receipt.get("receipt_semantic_digest") == receipt_digest):
                    history_matches.append(history)
            if len(history_matches) != 1:
                raise ValueError("chat_process_invocation_serving_history_missing_or_ambiguous")
            history = history_matches[0]
            receipt = history.get("receipt")
            if not isinstance(receipt, Mapping):
                raise ValueError("chat_process_invocation_serving_receipt_missing")
            attempt = history.get("attempt")
            binding = receipt.get("binding")
            serving_binding_fields = (
                "installation_identity", "serving_operation_id", "activation_state_semantic_digest",
                "activation_generation", "activation_predecessor_state_digest",
                "activation_receipt_id", "activation_receipt_semantic_digest",
                "model_serving_admission_ref", "authority_map_digest", "model_id",
                "artifact_id", "artifact_sha256", "runtime_id", "observed_loaded_model_identity",
            )
            if (history.get("status") != "serving_receipt_verified"
                    or history.get("attempt_semantic_digest") != attempt_digest
                    or not isinstance(attempt, Mapping) or attempt.get("attempt_id") != attempt_id
                    or not isinstance(binding, Mapping)
                    or any(request_linkage.get(key) != binding.get(key)
                        for key in serving_binding_fields)
                    or receipt.get("session_id") != request_linkage.get("serving_session_id")):
                raise ValueError("chat_process_invocation_serving_lineage_mismatch")
            serving_lineage_posture = "verified_receipt_and_reservation"
        upstream = request.get("upstream_evidence") if isinstance(request, Mapping) else None
        serving = (upstream.get("current_serving_lifetime")
            if isinstance(upstream, Mapping) else None)
        if (serving_lineage_posture == "verified_receipt_and_reservation"
                and (not isinstance(serving, Mapping) or dict(serving) != dict(request_linkage))):
            raise ValueError("chat_process_invocation_serving_lifetime_binding_mismatch")
        serving_fields = ("serving_session_id", "serving_operation_id", "installation_identity",
            "activation_state_semantic_digest", "activation_generation",
            "activation_predecessor_state_digest", "activation_receipt_id",
            "activation_receipt_semantic_digest", "serving_receipt_id",
            "serving_receipt_semantic_digest", "serving_operation_attempt_id",
            "serving_operation_attempt_semantic_digest", "model_serving_admission_ref",
            "authority_map_digest", "artifact_id", "artifact_sha256", "runtime_id")
        serving_binding = ({key: serving[key] for key in serving_fields if key in serving}
            if isinstance(serving, Mapping) else {})
        software_serving_operation_binding_posture = "serving_receipt_lineage_unavailable"
        if serving_lineage_posture == "verified_receipt_and_reservation":
            handoff_operation_id = handoff.get("configured_serving_operation_id")
            receipt_operation_id = (
                binding.get("serving_operation_id") if isinstance(binding, Mapping) else None)
            if isinstance(handoff_operation_id, str) and handoff_operation_id:
                if handoff_operation_id != receipt_operation_id:
                    raise ValueError("chat_process_handoff_serving_operation_substitution")
                software_serving_operation_binding_posture = "exact_handoff_serving_receipt_operation_match"
            else:
                # Historical handoff schemas can lack an operation reference;
                # retain the invocation, but do not claim the process served it.
                software_serving_operation_binding_posture = "legacy_handoff_serving_operation_unknown"
        invocation_event_time = invocation.get("observed_at")
        invocation_event_time = (invocation_event_time
            if isinstance(invocation_event_time, str) else None)
        payload["event_time"] = invocation_event_time
        payload["event_time_posture"] = (
            _invocation_receipt_event_time_posture(invocation))
        payload["chat_model_serving_lineage"] = {
            "event_time": invocation_event_time,
            "event_time_posture": payload["event_time_posture"],
            "invocation_receipt_id": attribution["invocation_receipt_id"],
            "invocation_receipt_digest": attribution["invocation_receipt_digest"],
            "invocation_request_id": attribution["invocation_request_id"],
            "invocation_request_digest": attribution["invocation_request_digest"],
            "installation_identity": selected_source_identity.get("installation_identity"),
            "provisioning_id": selected_source_identity.get("provisioning_id"),
            "resource_allocation_digest": invocation.get("resource_allocation_digest"),
            "resource_attempt_id": invocation.get("resource_attempt_id"),
            "resource_consumption_receipt_digests": list(
                invocation.get("resource_consumption_receipt_digests") or ()),
            "resource_linkage_digest": invocation.get("resource_linkage_digest"),
            "software_handoff_id": handoff.get("handoff_id"),
            "software_handoff_digest": handoff.get("handoff_digest"),
            "software_process_instance_id": handoff.get("process_instance_id"),
            "software_generation_digest": handoff.get("software_generation_digest"),
            "software_generation_startup_timestamp": handoff.get("startup_timestamp"),
            "serving_identity": serving_binding,
            "serving_receipt_lineage_posture": serving_lineage_posture,
            "software_serving_operation_binding_posture":
                software_serving_operation_binding_posture,
            "active_model_identity": (request.get("active_model_identity")
                if isinstance(request, Mapping) else None),
            "model_id": request.get("model_id") if isinstance(request, Mapping) else None,
            "model_artifact_digest": request.get("model_artifact_digest")
                if isinstance(request, Mapping) else None,
            "predecessor_invocation_reference": (
                dict(predecessor_reference)
                if isinstance(predecessor_reference, Mapping) else None),
            "predecessor_invocation_reference_posture": predecessor_reference_posture,
            "relation_posture": "co_bound_by_completed_invocation_request_and_receipt",
            "currentness": "historical_only",
            "effect_authority": False,
        }
        item = {
            "source_kind": WorldStateSourceKind.RESOURCE_GOVERNOR.value,
            "source_id": source_id,
            "subject_kind": "chat_process_software_generation_invocation",
            "subject_id": str(handoff.get("process_instance_id")),
            "stage": "observation", "disposition": "recorded",
            "evidence_strength": "child_handoff_bound_completed_invocation_receipt",
            "effect_claimed": False, "effect_proven": False,
            "observed_at": None, "retrieved_at": observed_at,
            "payload": payload,
        }
        output.append({**item, "digest": record_digest(item)})
    recovery_required_fields = {
        "request_id", "request_semantic_digest", "intent_id", "intent_semantic_digest",
        "approval_id", "approval_semantic_digest", "installation_identity",
        "runtime_supervisor_generation", "prior_serving_operation_id",
        "replacement_serving_operation_id", "prior_serving_receipt_id",
        "prior_serving_receipt_semantic_digest", "attempt_phase_digest", "readiness_phase_digest",
        "completion_phase_digest", "attempt_started_at", "readiness_observed_at",
        "snapshot_advanced_at", "advanced_snapshot_digest", "decision_outcome_claimed",
        "decision_reference_claimed", "decision_posture", "predecessor_chat_process_handoff",
        "successor_chat_process_handoff", "handoff_lineage_posture", "terminal_receipt_digest",
        "terminal_status", "successor_serving_receipt_id",
        "successor_serving_receipt_semantic_digest", "successor_serving_session_id",
        "successor_serving_receipt_posture", "predecessor_serving_operation_binding_posture",
        "successor_serving_operation_binding_posture", "successor_configured_serving_operation_id",
        "phase_posture", "phase_evidence_posture", "runtime_currentness", "effect_authority",
        "inference_performed",
    }
    seen_recovery: dict[str, Mapping[str, Any]] = {}
    for transition in verified_chat_process_recovery_transitions:
        if not isinstance(transition, Mapping) or set(transition) != recovery_required_fields:
            raise ValueError("chat_process_recovery_transition_shape_invalid")
        request_id = transition.get("request_id")
        attempt_digest = transition.get("attempt_phase_digest")
        if (not isinstance(request_id, str) or not request_id
                or not isinstance(attempt_digest, str) or re.fullmatch(r"[0-9a-f]{64}", attempt_digest) is None
                or transition.get("installation_identity") != selected_source_identity.get("installation_identity")
                or transition.get("decision_posture") != "phase_claim_not_reauthorized"
                or transition.get("phase_evidence_posture")
                    != "canonical_installation_custody_and_digest_chain_checked_not_independently_signed"
                or transition.get("runtime_currentness")
                    != "historical_process_identity_not_reobserved_during_recovery"
                or transition.get("successor_serving_receipt_posture") not in {
                    "verified_historical_custody", "verified_historical_custody_and_operation_binding",
                    "verified_receipt_legacy_handoff_operation_unknown", "legacy_or_missing"}
                or transition.get("predecessor_serving_operation_binding_posture") not in {
                    "exact_handoff_launch_operation_binding", "legacy_handoff_operation_unknown",
                    "handoff_unavailable"}
                or transition.get("successor_serving_operation_binding_posture") not in {
                    "exact_handoff_launch_operation_binding", "legacy_handoff_operation_unknown",
                    "handoff_unavailable"}
                or any(transition.get(key) is not None and (
                    not isinstance(transition.get(key), str) or not transition.get(key)
                    or len(transition[key]) > 128) for key in (
                        "prior_serving_operation_id", "replacement_serving_operation_id",
                        "successor_configured_serving_operation_id"))
                or (transition.get("predecessor_serving_operation_binding_posture")
                    == "exact_handoff_launch_operation_binding"
                    and (not isinstance(transition.get("predecessor_chat_process_handoff"), Mapping)
                        or transition["predecessor_chat_process_handoff"].get(
                            "configured_serving_operation_id")
                            != transition.get("prior_serving_operation_id")))
                or (transition.get("successor_serving_operation_binding_posture")
                    == "exact_handoff_launch_operation_binding"
                    and (not isinstance(transition.get("successor_chat_process_handoff"), Mapping)
                        or transition["successor_chat_process_handoff"].get(
                            "configured_serving_operation_id")
                            != transition.get("replacement_serving_operation_id")
                        or transition.get("successor_configured_serving_operation_id")
                            != transition.get("replacement_serving_operation_id")))
                or transition.get("effect_authority") is not False
                or transition.get("inference_performed") is not False):
            raise ValueError("chat_process_recovery_transition_binding_invalid")
        prior_transition = seen_recovery.get(request_id)
        if prior_transition is not None:
            if dict(prior_transition) != dict(transition):
                raise ValueError("chat_process_recovery_transition_identity_conflict")
            raise ValueError("chat_process_recovery_transition_duplicate")
        seen_recovery[request_id] = transition
    for transition in verified_chat_process_recovery_transitions:
        request_id = str(transition["request_id"])
        payload = {
            "installation_identity": selected_source_identity.get("installation_identity"),
            "provisioning_id": selected_source_identity.get("provisioning_id"),
            "manifest_digest": selected_source_identity.get("manifest_digest"),
            "chat_process_recovery_transition": dict(transition),
            "loaded_code_identity_posture": "not_independently_attested",
            "process_identity_scope":
                "installation_bound_handoff_and_digest_chained_recovery_receipts",
            "source_generation_evidence_scope":
                "source_bundle_handoff_identity_not_loaded_code_attestation",
            "phase_event_times": {
                "attempt_started_at": transition.get("attempt_started_at"),
                "readiness_observed_at": transition.get("readiness_observed_at"),
                "snapshot_advanced_at": transition.get("snapshot_advanced_at"),
            },
            "observation_time": None,
            "retrieval_time": observed_at,
            "historical_only": True,
            "phase_claim_is_not_reauthorization": True,
            "runtime_currentness": transition.get("runtime_currentness"),
            "effect_authority": False,
            "inference_performed": False,
        }
        terminal_present = isinstance(transition.get("terminal_receipt_digest"), str)
        transition_evidence_digest = (
            transition.get("terminal_receipt_digest")
            or transition.get("completion_phase_digest")
            or transition.get("readiness_phase_digest")
            or attempt_digest)
        if (not isinstance(transition_evidence_digest, str)
                or re.fullmatch(r"[0-9a-f]{64}", transition_evidence_digest) is None):
            raise ValueError("chat_process_recovery_transition_evidence_identity_invalid")
        item = {
            "source_kind": WorldStateSourceKind.RUNTIME_SUPERVISOR.value,
            "source_id": ("chat_process_recovery:" + str(selected_source_identity.get("installation_identity", ""))
                + ":" + request_id + ":" + transition_evidence_digest),
            "subject_kind": "chat_process_recovery_transition",
            "subject_id": request_id,
            "stage": "observation",
            "disposition": "recorded" if terminal_present else "incomplete",
            "evidence_strength": "phase_chain_with_terminal_receipt" if terminal_present
                else "phase_chain_terminal_receipt_missing",
            "effect_claimed": False,
            "effect_proven": False,
            "observed_at": None,
            "retrieved_at": observed_at,
            "payload": payload,
        }
        output.append({**item, "digest": record_digest(item)})
    if verified_chat_process_runtime_observation is not None:
        runtime = verified_chat_process_runtime_observation
        base_runtime_fields = {
            "schema_version", "installation_identity", "runtime_supervisor_generation", "observed_at",
            "runtime_status", "reason_code", "handoff_id", "handoff_digest", "process_instance_id",
            "process_id", "parent_process_id", "software_generation_digest", "source_generation_scope",
            "currentness_posture", "independent_signature", "effect_authority",
            "observation_semantic_digest",
        }
        runtime_schema = runtime.get("schema_version") if isinstance(runtime, Mapping) else None
        if runtime_schema == "sentientos.chat_process_runtime_observation:v1":
            runtime_fields = base_runtime_fields
        elif runtime_schema in {"sentientos.chat_process_runtime_observation:v2",
                "sentientos.chat_process_runtime_observation:v3",
                "sentientos.chat_process_runtime_observation:v4"}:
            runtime_fields = base_runtime_fields | {"configured_serving_receipt_posture", "serving_receipt"}
            if runtime_schema in {"sentientos.chat_process_runtime_observation:v3",
                    "sentientos.chat_process_runtime_observation:v4"}:
                runtime_fields = runtime_fields | {"configured_serving_operation_id"}
            if runtime_schema == "sentientos.chat_process_runtime_observation:v4":
                runtime_fields = runtime_fields | {"process_executable_observation"}
        else:
            runtime_fields = set()
        serving = runtime.get("serving_receipt") if isinstance(runtime, Mapping) else None
        serving_posture = runtime.get("configured_serving_receipt_posture") if isinstance(runtime, Mapping) else None
        serving_valid = (
            (runtime_schema == "sentientos.chat_process_runtime_observation:v1"
                and serving is None and serving_posture is None)
            or (runtime_schema in {"sentientos.chat_process_runtime_observation:v2",
                    "sentientos.chat_process_runtime_observation:v3",
                    "sentientos.chat_process_runtime_observation:v4"}
                and (
                    (serving_posture == "selected_receipt_for_configured_operation"
                        and isinstance(serving, Mapping)
                        and serving.get("selection_posture") == serving_posture
                        and serving.get("model_loaded_in_receipt") is True
                        and isinstance(serving.get("receipt_id"), str)
                        and isinstance(serving.get("receipt_semantic_digest"), str)
                        and isinstance(serving.get("serving_operation_id"), str)
                        and isinstance(serving.get("model_identity_in_receipt"), Mapping))
                    or (serving is None and serving_posture in {
                        "not_observed", "configured_operation_not_verified",
                        "configured_operation_receipt_unavailable",
                        "configured_operation_receipt_invalid", "runtime_not_verified"})
                ))
        )
        operation_binding_valid = (
            runtime_schema not in {"sentientos.chat_process_runtime_observation:v3",
                "sentientos.chat_process_runtime_observation:v4"}
            or (runtime.get("configured_serving_operation_id") is None
                or isinstance(runtime.get("configured_serving_operation_id"), str)
                and bool(runtime.get("configured_serving_operation_id"))
                and len(runtime["configured_serving_operation_id"]) <= 128)
            and (serving is None
                or runtime.get("configured_serving_operation_id")
                    == serving.get("serving_operation_id"))
        )
        executable_valid = runtime_schema != "sentientos.chat_process_runtime_observation:v4"
        if runtime_schema == "sentientos.chat_process_runtime_observation:v4":
            executable = runtime.get("process_executable_observation") if isinstance(runtime, Mapping) else None
            if (isinstance(executable, Mapping)
                    and set(executable) == {"schema_version", "observer", "observation_status",
                        "process_id", "expected_parent_process_id", "observed_parent_process_id",
                        "parent_process_matches", "process_start_time_ticks",
                        "expected_executable_path_sha256", "observed_executable_path_sha256",
                        "executable_path_matches_expected", "executable_image_sha256",
                        "executable_image_size_bytes", "observed_at", "reason_code",
                        "loaded_python_module_identity_posture", "effect_authority", "observation_digest"}):
                executable_semantic = {key: value for key, value in executable.items()
                    if key != "observation_digest"}
                observation_status = executable.get("observation_status")
                expected_path_digest = executable.get("expected_executable_path_sha256")
                executable_valid = (
                    executable.get("schema_version") == "sentientos.supervised_process_executable_observation:v1"
                    and executable.get("observer") == "supervising_parent_procfs_read"
                    and isinstance(expected_path_digest, str)
                    and re.fullmatch(r"[0-9a-f]{64}", expected_path_digest) is not None
                    and executable.get("process_id") == runtime.get("process_id")
                    and executable.get("expected_parent_process_id") == runtime.get("parent_process_id")
                    and type(executable.get("process_id")) is int
                    and type(executable.get("expected_parent_process_id")) is int
                    and executable.get("loaded_python_module_identity_posture") == "not_independently_attested"
                    and executable.get("effect_authority") is False
                    and isinstance(executable.get("observed_at"), str)
                    and executable.get("observation_digest") == hashlib.sha256(json.dumps(
                        executable_semantic, sort_keys=True, separators=(",", ":"),
                        ensure_ascii=False, allow_nan=False).encode("utf-8")).hexdigest())
                if observation_status == "observed":
                    executable_valid = executable_valid and (
                        type(executable.get("observed_parent_process_id")) is int
                        and executable.get("parent_process_matches") is (
                            executable.get("observed_parent_process_id")
                            == executable.get("expected_parent_process_id"))
                        and type(executable.get("process_start_time_ticks")) is int
                        and executable.get("process_start_time_ticks", 0) > 0
                        and type(executable.get("executable_path_matches_expected")) is bool
                        and type(executable.get("executable_image_size_bytes")) is int
                        and executable.get("executable_image_size_bytes", 0) > 0
                        and executable.get("executable_image_size_bytes", 0) <= 536_870_912
                        and all(isinstance(executable.get(key), str)
                            and re.fullmatch(r"[0-9a-f]{64}", executable[key])
                                for key in ("expected_executable_path_sha256",
                                    "observed_executable_path_sha256", "executable_image_sha256"))
                        and executable.get("reason_code") is None)
                elif observation_status == "unavailable":
                    executable_valid = executable_valid and (
                        all(executable.get(key) is None for key in (
                            "observed_parent_process_id", "parent_process_matches",
                            "process_start_time_ticks", "observed_executable_path_sha256",
                            "executable_path_matches_expected", "executable_image_sha256",
                            "executable_image_size_bytes"))
                        and isinstance(executable.get("reason_code"), str)
                        and re.fullmatch(r"[a-z0-9_]{1,80}", executable["reason_code"]) is not None)
                else:
                    executable_valid = False
                try:
                    executable_time = datetime.fromisoformat(
                        str(executable.get("observed_at", "")).replace("Z", "+00:00"))
                except (TypeError, ValueError):
                    executable_valid = False
                else:
                    executable_valid = executable_valid and executable_time.tzinfo is not None
            if runtime.get("runtime_status") == "running_observed":
                executable_valid = executable_valid and isinstance(executable, Mapping)
            else:
                executable_valid = executable_valid and executable is None
        if (not isinstance(runtime, Mapping) or set(runtime) != runtime_fields
                or not serving_valid or not operation_binding_valid
                or not executable_valid
                or runtime.get("installation_identity") != selected_source_identity.get("installation_identity")
                or runtime.get("runtime_status") not in {"running_observed", "not_verified"}
                or runtime.get("currentness_posture") != "runtime_owner_observed_at_recorded_event_time"
                or runtime.get("independent_signature") is not False
                or runtime.get("effect_authority") is not False
                or not isinstance(runtime.get("observation_semantic_digest"), str)
                or re.fullmatch(r"[0-9a-f]{64}", runtime["observation_semantic_digest"]) is None
                or not isinstance(runtime.get("handoff_digest"), str)
                or re.fullmatch(r"[0-9a-f]{64}", runtime["handoff_digest"]) is None
                or not isinstance(runtime.get("observed_at"), str)
                or runtime.get("observation_semantic_digest")
                    != semantic_digest({key: value for key, value in runtime.items()
                        if key != "observation_semantic_digest"})):
            raise ValueError("chat_process_runtime_observation_binding_invalid")
        linked_invocations: list[dict[str, Any]] = []
        for attribution in selected_generation_attributions:
            handoff = attribution.get("chat_process_handoff")
            if (not isinstance(handoff, Mapping)
                    or handoff.get("handoff_id") != runtime.get("handoff_id")
                    or handoff.get("handoff_digest") != runtime.get("handoff_digest")
                    or handoff.get("process_instance_id") != runtime.get("process_instance_id")):
                continue
            joined_invocation = invocation_by_id.get(str(attribution.get("invocation_receipt_id")))
            request = joined_invocation.get("request") if isinstance(joined_invocation, Mapping) else None
            if not isinstance(joined_invocation, Mapping) or not isinstance(request, Mapping):
                raise ValueError("chat_process_runtime_invocation_join_missing")
            request_linkage = request.get("linkage")
            request_linkage = request_linkage if isinstance(request_linkage, Mapping) else {}
            serving_reference_fields = (
                "serving_receipt_id", "serving_receipt_semantic_digest",
                "serving_operation_attempt_id", "serving_operation_attempt_semantic_digest")
            serving_references_complete = all(
                isinstance(request_linkage.get(key), str) and request_linkage.get(key)
                for key in serving_reference_fields)
            serving_references_absent = all(request_linkage.get(key) is None
                for key in serving_reference_fields)
            if not serving_references_complete and not serving_references_absent:
                raise ValueError("chat_process_runtime_invocation_serving_lineage_incomplete")
            handoff_operation_id = handoff.get("configured_serving_operation_id")
            invocation_serving_operation_id = request_linkage.get("serving_operation_id")
            if (isinstance(handoff_operation_id, str) and handoff_operation_id
                    and isinstance(invocation_serving_operation_id, str)
                    and invocation_serving_operation_id
                    and handoff_operation_id != invocation_serving_operation_id):
                raise ValueError("chat_process_runtime_invocation_serving_operation_substitution")
            if (isinstance(handoff_operation_id, str) and handoff_operation_id
                    and isinstance(invocation_serving_operation_id, str)
                    and invocation_serving_operation_id):
                operation_binding_posture = "exact_handoff_serving_operation_match"
            else:
                operation_binding_posture = "legacy_handoff_or_invocation_operation_unknown"
            linked_invocations.append({
                "invocation_receipt_id": invocation.get("receipt_id"),
                "invocation_receipt_digest": invocation.get("receipt_digest"),
                "invocation_request_id": request.get("request_id"),
                "invocation_request_digest": request.get("request_digest"),
                "serving_receipt_id": request_linkage.get("serving_receipt_id"),
                "serving_receipt_semantic_digest": request_linkage.get(
                    "serving_receipt_semantic_digest"),
                "serving_operation_attempt_id": request_linkage.get(
                    "serving_operation_attempt_id"),
                "serving_operation_attempt_semantic_digest": request_linkage.get(
                    "serving_operation_attempt_semantic_digest"),
                "serving_operation_id": request_linkage.get("serving_operation_id"),
                "serving_session_id": request_linkage.get("serving_session_id"),
                "serving_receipt_lineage_posture": (
                    "history_join_verified_by_projector" if serving_references_complete
                    else "historically_unbound"),
                "software_serving_operation_binding_posture": operation_binding_posture,
                "resource_allocation_digest": invocation.get("resource_allocation_digest"),
                "resource_attempt_id": invocation.get("resource_attempt_id"),
                "resource_consumption_receipt_digests": list(
                    invocation.get("resource_consumption_receipt_digests") or ()),
                "resource_effect_receipt_digest": invocation.get("receipt_digest"),
                "model_id": request.get("model_id"),
                "model_artifact_digest": request.get("model_artifact_digest"),
                "active_model_identity_at_invocation": request.get("active_model_identity"),
                "linkage_posture": "exact_shared_verified_chat_process_handoff",
                "current_model_claimed": False,
            })
        if len(linked_invocations) > 16:
            raise ValueError("chat_process_runtime_invocation_join_bound_exceeded")
        runtime_projection_digest = digest({
            "runtime_observation_semantic_digest": runtime["observation_semantic_digest"],
            "linked_invocation_receipts": linked_invocations,
        })
        item = {
            "source_kind": WorldStateSourceKind.RUNTIME_SUPERVISOR.value,
            "source_id": ("chat_process_runtime_observation:"
                + runtime["installation_identity"] + ":" + runtime_projection_digest),
            "subject_kind": "chat_process_runtime_generation_observation",
            "subject_id": str(runtime.get("process_instance_id", "")),
            "stage": "observation",
            "disposition": "recorded",
            "evidence_strength": "runtime_owner_child_handoff_checked_at_event_time"
                if runtime["runtime_status"] == "running_observed"
                else "runtime_owner_child_identity_not_verified_at_event_time",
            "effect_claimed": False, "effect_proven": False,
            "observed_at": None,
            "retrieved_at": observed_at,
            "payload": {
                "installation_identity": runtime["installation_identity"],
                "provisioning_id": selected_source_identity.get("provisioning_id"),
                "manifest_digest": selected_source_identity.get("manifest_digest"),
                "chat_process_runtime_observation": dict(runtime),
                "process_executable_observation": (
                    dict(runtime["process_executable_observation"])
                    if runtime_schema == "sentientos.chat_process_runtime_observation:v4"
                    and isinstance(runtime.get("process_executable_observation"), Mapping) else None),
                "software_generation_scope": runtime["source_generation_scope"],
                "loaded_code_identity_posture": "not_independently_attested",
                "process_identity_scope":
                    "installation_bound_launcher_handoff_checked_at_recorded_observation",
                "linked_invocation_receipts": linked_invocations,
                "invocation_linkage_posture": "exact_shared_chat_process_handoff"
                    if linked_invocations else "no_matching_retained_invocation_receipts",
                "event_time": runtime["observed_at"],
                "event_time_posture": "runtime_owner_observation_not_current_liveness",
                "currentness": "unknown_after_observation_time",
                "historical_only": True,
                "effect_authority": False,
            },
        }
        output.append({**item, "digest": record_digest(item)})
    seen_serving_attempts: dict[str, Mapping[str, Any]] = {}
    expected_attempt_fields = {
        "schema_version", "attempt_id", "installation_identity", "serving_operation_id",
        "activation_state_semantic_digest", "activation_generation", "model_id",
        "operation_intent_digest", "admission_decision_ref", "reserved_at", "attempt_posture",
        "current_model_claimed", "inference_performed", "effect_authority",
        "independent_signature", "attempt_semantic_digest",
    }
    for attempt in verified_serving_operation_attempts:
        if not isinstance(attempt, Mapping) or set(attempt) != expected_attempt_fields:
            raise ValueError("serving_operation_attempt_shape_invalid")
        attempt_id = attempt.get("attempt_id")
        attempt_digest = attempt.get("attempt_semantic_digest")
        if (attempt.get("schema_version") != "sentientos.local_model_serving_operation_attempt:v1"
                or not isinstance(attempt_id, str) or not attempt_id
                or not isinstance(attempt_digest, str)
                or re.fullmatch(r"[0-9a-f]{64}", attempt_digest) is None
                or attempt.get("installation_identity")
                    != selected_source_identity.get("installation_identity")
                or not isinstance(attempt.get("serving_operation_id"), str)
                or not attempt.get("serving_operation_id")
                or attempt.get("attempt_posture") != "durably_reserved_before_model_load"
                or attempt.get("current_model_claimed") is not False
                or attempt.get("inference_performed") is not False
                or attempt.get("effect_authority") is not False
                or attempt.get("independent_signature") is not False
                or attempt_digest != semantic_digest({
                    key: value for key, value in attempt.items()
                    if key != "attempt_semantic_digest"})):
            raise ValueError("serving_operation_attempt_binding_invalid")
        identity = {
            "installation_identity": attempt["installation_identity"],
            "serving_operation_id": attempt["serving_operation_id"],
            "activation_state_semantic_digest": attempt["activation_state_semantic_digest"],
        }
        if attempt_id != "serving-attempt-" + semantic_digest(identity)[:24]:
            raise ValueError("serving_operation_attempt_identity_mismatch")
        previous_attempt = seen_serving_attempts.get(attempt_id)
        if previous_attempt is not None:
            if dict(previous_attempt) != dict(attempt):
                raise ValueError("serving_operation_attempt_identity_conflict")
            raise ValueError("serving_operation_attempt_duplicate")
        seen_serving_attempts[attempt_id] = attempt
        item = {
            "source_kind": WorldStateSourceKind.RUNTIME_SUPERVISOR.value,
            "source_id": "serving_operation_attempt:" + attempt_id + ":" + attempt_digest,
            "subject_kind": "serving_operation_attempt",
            "subject_id": attempt_id,
            "stage": "attempt",
            "disposition": "recorded",
            "evidence_strength": "durable_reservation_model_load_outcome_unknown",
            "effect_claimed": False, "effect_proven": False,
            "observed_at": None, "retrieved_at": observed_at,
            "payload": {
                "installation_identity": attempt["installation_identity"],
                "provisioning_id": selected_source_identity.get("provisioning_id"),
                "manifest_digest": selected_source_identity.get("manifest_digest"),
                "serving_operation_attempt": dict(attempt),
                "event_time": attempt["reserved_at"],
                "event_time_posture": "reservation_time_not_model_load_time",
                "model_load_outcome": "unknown",
                "resource_consumption_measurements": "unknown",
                "current_model_claimed": False,
                "inference_performed": False,
                "effect_authority": False,
                "independent_signature": False,
                "historical_only": True,
            },
        }
        output.append({**item, "digest": record_digest(item)})
    for history in verified_serving_operation_history:
        if (not isinstance(history, Mapping)
                or set(history) != {"status", "attempt", "attempt_semantic_digest", "receipt",
                    "receipt_semantic_digest", "history_semantic_digest"}
                or history.get("history_semantic_digest") != semantic_digest({
                    key: value for key, value in history.items()
                    if key != "history_semantic_digest"})):
            raise ValueError("serving_operation_history_binding_invalid")
        attempt = history.get("attempt")
        receipt = history.get("receipt")
        status = history.get("status")
        if attempt is not None:
            if (not isinstance(attempt, Mapping)
                    or attempt.get("installation_identity")
                        != selected_source_identity.get("installation_identity")
                    or attempt.get("attempt_semantic_digest")
                        != history.get("attempt_semantic_digest")):
                raise ValueError("serving_operation_history_attempt_invalid")
            subject_id = str(attempt.get("attempt_id"))
            operation_id = str(attempt.get("serving_operation_id"))
        else:
            if not isinstance(receipt, Mapping) or status != "legacy_receipt_without_reservation":
                raise ValueError("serving_operation_history_legacy_invalid")
            binding = receipt.get("binding")
            if (not isinstance(binding, Mapping)
                    or binding.get("installation_identity")
                        != selected_source_identity.get("installation_identity")):
                raise ValueError("serving_operation_history_receipt_invalid")
            subject_id = str(receipt.get("receipt_id"))
            operation_id = str(binding.get("serving_operation_id"))
        if status not in {"serving_receipt_verified", "reservation_outcome_unknown",
                          "legacy_receipt_without_reservation"}:
            raise ValueError("serving_operation_history_status_invalid")
        if receipt is not None:
            if (not isinstance(receipt, Mapping)
                    or receipt.get("receipt_semantic_digest")
                        != history.get("receipt_semantic_digest")):
                raise ValueError("serving_operation_history_receipt_invalid")
            binding = receipt.get("binding")
            if not isinstance(binding, Mapping) or binding.get("serving_operation_id") != operation_id:
                raise ValueError("serving_operation_history_operation_mismatch")
            loaded_at = receipt.get("model_loaded_at")
            event_time_posture = "owner_observed_model_load_time"
            evidence_strength = "owner_receipt_model_loaded_historical"
            receipt_id = receipt.get("receipt_id")
            receipt_digest = receipt.get("receipt_semantic_digest")
            model_identity = receipt.get("binding", {}).get("observed_loaded_model_identity")
            serving_session_id = receipt.get("session_id")
        else:
            if status != "reservation_outcome_unknown" or attempt is None:
                raise ValueError("serving_operation_history_missing_receipt_invalid")
            loaded_at = attempt.get("reserved_at")
            event_time_posture = "reservation_time_model_load_outcome_unknown"
            evidence_strength = "durable_serving_operation_reservation_outcome_unknown"
            receipt_id = receipt_digest = serving_session_id = model_identity = None
            binding = {}
        payload = {
            "installation_identity": selected_source_identity.get("installation_identity"),
            "provisioning_id": selected_source_identity.get("provisioning_id"),
            "manifest_digest": selected_source_identity.get("manifest_digest"),
            "serving_operation_id": operation_id,
            "attempt_id": attempt.get("attempt_id") if isinstance(attempt, Mapping) else None,
            "attempt_semantic_digest": history.get("attempt_semantic_digest"),
            "receipt_id": receipt_id,
            "receipt_semantic_digest": receipt_digest,
            "serving_session_id": serving_session_id,
            "activation_state_semantic_digest": binding.get("activation_state_semantic_digest",
                attempt.get("activation_state_semantic_digest") if isinstance(attempt, Mapping) else None),
            "activation_generation": binding.get("activation_generation",
                attempt.get("activation_generation") if isinstance(attempt, Mapping) else None),
            "model_id": binding.get("model_id",
                attempt.get("model_id") if isinstance(attempt, Mapping) else None),
            "artifact_id": binding.get("artifact_id"),
            "runtime_id": binding.get("runtime_id"),
            "observed_loaded_model_identity": model_identity,
            "event_time": loaded_at,
            "event_time_posture": event_time_posture,
            "serving_history_status": status,
            "current_model_claimed": False,
            "inference_performed": False,
            "effect_authority": False,
            "resource_consumption_measurements": "unknown",
            "historical_only": True,
        }
        item = {
            "source_kind": WorldStateSourceKind.RUNTIME_SUPERVISOR.value,
            "source_id": "serving_operation_history:" + history["history_semantic_digest"],
            "subject_kind": "serving_operation_history",
            "subject_id": subject_id,
            "stage": "history",
            "disposition": "recorded",
            "evidence_strength": evidence_strength,
            "effect_claimed": False, "effect_proven": False,
            "observed_at": None, "retrieved_at": observed_at,
            "payload": payload,
        }
        output.append({**item, "digest": record_digest(item)})
    return output


RESOURCE_STRATEGY_OWNER_LEDGER_SNAPSHOT_SCHEMA = (
    "sentientos.resource_strategy_comparison_owner_ledger_snapshot:v1")


def resource_strategy_owner_ledger_snapshot(*,
        ledger: GovernedLocalModelResourceLedger) -> dict[str, Any]:
    """Export one bounded, validated resource-ledger image for campaign custody.

    This is read-only. It allows a later campaign loader to reconstruct the
    full ledger digest and invariants instead of trusting a digest-only claim.
    """
    snapshot = ledger.observation_snapshot()
    allocations = tuple(snapshot["allocations"])
    attempts = tuple(snapshot["attempts"])
    receipts = tuple(snapshot["receipts"])
    if (any(not isinstance(row, Mapping) for row in (*allocations, *attempts, *receipts))
            or any(not isinstance(row.get("allocation_id"), str) for row in allocations)
            or any(not isinstance(row.get("attempt_id"), str) for row in attempts)):
        raise ValueError("resource_owner_snapshot_shape_invalid")
    allocation_map = {str(row["allocation_id"]): dict(row) for row in allocations}
    attempt_map = {str(row["attempt_id"]): {
        key: value for key, value in row.items() if key != "attempt_id"}
        for row in attempts}
    if len(allocation_map) != len(allocations) or len(attempt_map) != len(attempts):
        raise ValueError("resource_owner_snapshot_identity_duplicated")
    return {"schema_version": RESOURCE_STRATEGY_OWNER_LEDGER_SNAPSHOT_SCHEMA,
        "ledger_schema": snapshot["schema"],
        "ledger_digest": snapshot["ledger_digest"],
        "allocations": allocation_map, "attempts": attempt_map,
        "receipts": [dict(row) for row in receipts]}


def exact_resource_invocation_scope_world_state_record(*,
        ledger: GovernedLocalModelResourceLedger,
        invocation_receipts: Sequence[Mapping[str, Any]],
        selected_invocation_receipt_ids: Sequence[str],
        observed_at: str | None = None) -> dict[str, Any]:
    """Project exact selected invocation chains from the owner ledger.

    Unlike the bounded recent-tail projection above, this read-only view is
    scoped to explicitly selected invocation receipt IDs and retains every
    ledger row for those attempts. The full ledger digest remains attached as
    context; unrelated ledger rows do not affect this scope's completeness.
    """
    if (len(selected_invocation_receipt_ids) < 1
            or len(selected_invocation_receipt_ids) > 16
            or len(invocation_receipts) > 256
            or any(not isinstance(value, str) or not value or len(value) > 256
                   for value in selected_invocation_receipt_ids)
            or len(set(selected_invocation_receipt_ids)) != len(selected_invocation_receipt_ids)):
        raise ValueError("resource_exact_scope_selection_invalid")
    from sentientos.governed_local_model_invocation import validate_receipt
    for invocation in invocation_receipts:
        if not isinstance(invocation, Mapping):
            raise ValueError("resource_exact_scope_invocation_invalid")
        try:
            valid, _findings = validate_receipt(invocation)
        except (KeyError, TypeError, ValueError, OverflowError):
            valid = False
        if not valid:
            raise ValueError("resource_exact_scope_invocation_invalid")
    by_id = {str(item.get("receipt_id")): item for item in invocation_receipts
             if isinstance(item, Mapping) and isinstance(item.get("receipt_id"), str)}
    if len(by_id) != len(invocation_receipts) or not set(selected_invocation_receipt_ids) <= set(by_id):
        raise ValueError("resource_exact_scope_invocation_missing_or_duplicated")
    snapshot = ledger.observation_snapshot()
    raw_allocations = tuple(snapshot["allocations"])
    raw_attempts = tuple(snapshot["attempts"])
    raw_receipts = tuple(snapshot["receipts"])
    if any(not isinstance(row, Mapping) for row in (*raw_allocations, *raw_attempts, *raw_receipts)):
        raise ValueError("resource_exact_scope_ledger_shape_invalid")
    allocations = {str(row.get("allocation_digest")): row for row in raw_allocations}
    attempts = {str(row.get("attempt_id")): row for row in raw_attempts}
    selected = [by_id[key] for key in selected_invocation_receipt_ids]
    selected_attempt_ids: set[str] = set()
    findings: list[str] = []
    chains: list[dict[str, Any]] = []
    for invocation in selected:
        attempt_id = invocation.get("resource_attempt_id")
        allocation_digest = invocation.get("resource_allocation_digest")
        effect_digest = invocation.get("receipt_digest")
        if not all(isinstance(value, str) and value for value in (attempt_id, allocation_digest, effect_digest)):
            findings.append(f"invocation_linkage_missing:{invocation.get('receipt_id')}")
            continue
        if attempt_id in selected_attempt_ids:
            findings.append(f"attempt_reused:{attempt_id}")
            continue
        selected_attempt_ids.add(attempt_id)
        allocation = allocations.get(allocation_digest)
        attempt = attempts.get(attempt_id)
        linked = [dict(row) for row in raw_receipts if row.get("attempt_id") == attempt_id]
        try:
            from sentientos.governed_local_model_resource_allocation import (
                GovernedLocalModelResourceConsumptionReceipt)
            for row in linked:
                GovernedLocalModelResourceConsumptionReceipt.from_mapping(row)
        except (KeyError, TypeError, ValueError):
            findings.append(f"attempt_receipt_digest_invalid:{attempt_id}")
        states = [row.get("state") for row in linked]
        linked.sort(key=lambda row: {"attempt_begun": 0,
            "measured_completed": 1, "reconciled": 2}.get(row.get("state"), 3))
        if allocation is None or attempt is None:
            findings.append(f"allocation_or_attempt_missing:{attempt_id}")
        if (attempt is not None and allocation is not None
                and attempt.get("allocation_id") != allocation.get("allocation_id")):
            findings.append(f"attempt_allocation_mismatch:{attempt_id}")
        measured = [row for row in linked if row.get("state") == "measured_completed"]
        reconciled = [row for row in linked if row.get("state") == "reconciled"]
        if (len(linked) != 3 or states.count("attempt_begun") != 1
                or len(measured) != 1 or len(reconciled) != 1
                or attempt is None or attempt.get("status") != "begun"):
            findings.append(f"attempt_chain_incomplete:{attempt_id}")
        elif (reconciled[0].get("effect_receipt_digest") != effect_digest
                or measured[0].get("resource_specific_measurement") !=
                    reconciled[0].get("resource_specific_measurement")):
            findings.append(f"attempt_effect_or_measurement_mismatch:{attempt_id}")
        if len(linked) == 3:
            begun, measured_row, reconciled_row = linked
            measurement = measured_row.get("resource_specific_measurement")
            if (begun.get("previous_receipt_digest") is not None
                    or begun.get("effect_receipt_digest") is not None
                    or measured_row.get("previous_receipt_digest") != begun.get("receipt_digest")
                    or measured_row.get("effect_receipt_digest") is not None
                    or reconciled_row.get("previous_receipt_digest") != measured_row.get("receipt_digest")
                    or not isinstance(measurement, Mapping)
                    or measurement.get("generation_attempted") is not True
                    or measurement.get("call_units_consumed") != 1
                    or any(row.get("allocation_digest") != allocation_digest
                        or row.get("principal_binding_digest") != begun.get(
                            "principal_binding_digest") for row in linked)):
                findings.append(f"attempt_chain_digest_or_cost_mismatch:{attempt_id}")
        reported = invocation.get("resource_consumption_receipt_digests")
        actual = {row.get("receipt_digest") for row in linked
                  if row.get("state") != "attempt_begun"}
        if not isinstance(reported, (list, tuple)) or set(reported) != actual or len(reported) != len(actual):
            findings.append(f"attempt_receipt_set_mismatch:{attempt_id}")
        chains.append({"invocation_receipt_id": invocation.get("receipt_id"),
            "invocation_receipt_digest": effect_digest,
            "allocation_digest": allocation_digest, "attempt_id": attempt_id,
            "allocation": dict(allocation) if allocation is not None else None,
            "attempt": dict(attempt) if attempt is not None else None,
            "consumption_receipts": linked,
            "measured_call_units": (measured[0].get("resource_specific_measurement", {}).get("call_units_consumed")
                if measured and isinstance(measured[0].get("resource_specific_measurement"), Mapping) else None)})
    findings = sorted(set(findings))
    complete = not findings and len(chains) == len(selected)
    payload = {"selection_scope": "exact_invocation_attempts",
        "selected_invocation_receipt_ids": list(selected_invocation_receipt_ids),
        "ledger_schema": snapshot["schema"], "ledger_digest": snapshot["ledger_digest"],
        "chains": chains, "lineage_posture": "verified" if complete else "degraded",
        "lineage_findings": findings, "retention_posture": "complete",
        "recovery_posture": "reconciled_or_restored" if complete else "incomplete_attempts_present",
        "observed_at": observed_at}
    record = {"source_kind": WorldStateSourceKind.RESOURCE_GOVERNOR.value,
        "source_id": "governed_local_model_resource_consumption",
        "schema_version": RESOURCE_CONSUMPTION_WORLD_STATE_SCHEMA,
        "subject_kind": "causal_resource_consumption",
        "subject_id": str(snapshot["ledger_digest"]), "stage": "observation",
        "disposition": "recorded" if complete else "degraded",
        "evidence_strength": "receipt_bound" if complete else "incomplete",
        "effect_claimed": False, "effect_proven": False, "observed_at": None,
        "retrieved_at": observed_at, "payload": payload}
    return {**record, "digest": record_digest(record)}


def resource_invocation_proposal_lineage_records(records: Sequence[Mapping[str, Any]],
        *, max_records: int = 16, include_model_replacement: bool = True) -> list[dict[str, Any]]:
    """Join selected strategy/model inference records to projected resource custody.

    This is a read-only cross-source reconciliation. It emits historical
    attribution only; the invocation receipt is not an external consequence,
    and missing or tail-truncated ledger evidence stays degraded.
    """
    if not 1 <= max_records <= 32:
        raise ValueError("resource_proposal_join_bound_invalid")
    from sentientos.local_model_authority import digest_payload
    from sentientos.governed_local_model_resource_allocation import (
        GovernedLocalModelResourceConsumptionReceipt)

    receipt_fields = frozenset(
        GovernedLocalModelResourceConsumptionReceipt.__dataclass_fields__)

    def projected_receipt_is_valid(value: object) -> bool:
        if (not isinstance(value, Mapping)
                or set(value) != receipt_fields | {"measurement_posture"}):
            return False
        try:
            GovernedLocalModelResourceConsumptionReceipt.from_mapping(
                {key: value[key] for key in receipt_fields})
        except (KeyError, OverflowError, TypeError, ValueError):
            return False
        return True

    def score_projection_is_consistent(score: Mapping[str, Any], *,
            expected_probe_count: int | None = None) -> bool:
        """Check the retained score summary's status/result semantics."""
        status = score.get("status")
        correct = score.get("correct")
        if status not in {"correct", "incorrect", "selective", "invalid_answer",
                "output_unavailable", "output_truncated"}:
            return False
        if ((status in {"correct"} and correct is not True)
                or (status in {"incorrect", "invalid_answer"} and correct is not False)
                or (status == "selective" and (correct is not None
                    or score.get("schema_version") != "sentientos.objective_task_score:v5"))
                or (status in {"output_unavailable", "output_truncated"}
                    and correct is not None)):
            return False
        correct_count, probe_count = score.get("correct_count"), score.get("probe_count")
        if correct_count is None and probe_count is None:
            requires_suite_counts = score.get("schema_version") in {
                "sentientos.objective_task_score:v3",
                "sentientos.objective_task_score:v4",
                "sentientos.objective_task_score:v5"}
            return expected_probe_count is None and not requires_suite_counts
        if (type(correct_count) is not int or type(probe_count) is not int
                or not 0 <= correct_count <= probe_count <= 16):
            return False
        if score.get("schema_version") in {
                "sentientos.objective_task_score:v4",
                "sentientos.objective_task_score:v5"}:
            answered = score.get("answered_count")
            abstained = score.get("abstained_count")
            if (type(answered) is not int or type(abstained) is not int
                    or answered + abstained != probe_count
                    or correct_count > answered):
                return False
            if (score.get("schema_version") == "sentientos.objective_task_score:v5"
                    and ((status == "selective") != (abstained > 0)
                        or (correct is None) != (abstained > 0))):
                return False
        if expected_probe_count is not None and probe_count != expected_probe_count:
            return False
        if status == "correct" and correct_count != probe_count:
            return False
        if status in {"incorrect", "invalid_answer"} and correct_count >= probe_count:
            return False
        if status == "selective" and correct_count >= probe_count:
            return False
        if status in {"output_unavailable", "output_truncated"} and correct_count != 0:
            return False
        return True

    resource_rows = [dict(item) for item in records
        if item.get("source_kind") == WorldStateSourceKind.RESOURCE_GOVERNOR.value
        and item.get("subject_kind") == "causal_resource_consumption"]
    def resource_rows_for(payload: Mapping[str, Any], field: str) -> tuple[Any, ...]:
        value = payload.get(field, ())
        return tuple(value) if isinstance(value, (list, tuple)) else ()

    proposal_rows = [dict(item) for item in records
        if item.get("source_kind") == "embodiment"
        and item.get("subject_kind") == "embodied_strategy_proposal"]
    model_replacement_candidates: dict[str, dict[str, Any]] = {}
    developmental_history_candidates: dict[str, dict[str, Any]] = {}
    for run in records:
        if (run.get("source_kind") != "embodiment"
                or run.get("subject_kind") != "developmental_history_intervention_experiment"
                or not isinstance(run.get("payload"), Mapping)):
            continue
        run_payload = run["payload"]
        conditions = run_payload.get("conditions", ())
        if not isinstance(conditions, (list, tuple)) or len(conditions) > 3:
            continue
        task_descriptor = run_payload.get("objective_task_descriptor")
        task_family_id = (task_descriptor.get("task_family_id")
            if isinstance(task_descriptor, Mapping) else None)
        family_probe_count = (task_descriptor.get("probe_count")
            if isinstance(task_descriptor, Mapping)
            and isinstance(task_descriptor.get("task_family_id"), str) else None)
        if (family_probe_count is not None
                and (type(family_probe_count) is not int or not 2 <= family_probe_count <= 16)):
            family_probe_count = -1
        raw_scores = run_payload.get("objective_scores")
        score_rows = (tuple(item for item in raw_scores if isinstance(item, Mapping))
            if isinstance(raw_scores, (list, tuple)) else ())
        for condition in conditions:
            if not isinstance(condition, Mapping):
                continue
            resource_linkage_digest = condition.get("resource_linkage_digest")
            if not any(condition.get(key) for key in (
                    "resource_allocation_digest", "resource_attempt_id",
                    "resource_consumption_receipt_digests", "resource_linkage_digest")):
                continue
            candidate_findings: list[str] = []
            if run.get("digest") != record_digest(run):
                candidate_findings.append("developmental_experiment_source_binding_invalid")
            consumption = condition.get("resource_consumption_receipt_digests")
            if not isinstance(consumption, (list, tuple)):
                candidate_findings.append("developmental_experiment_resource_linkage_shape_invalid")
                consumption = ()
            observation_id = str(condition.get("observation_id") or "")
            request_context = {"experiment_condition": condition.get("condition_id"),
                "experiment_protocol_id": run_payload.get("protocol_id"),
                "history_record_ids": list(run_payload.get("history_record_ids") or ()),
                "history_record_digests": list(run_payload.get("history_record_digests") or ()),
                "history_withheld": condition.get("condition_id") == "history_withheld",
                "task_family_id": task_family_id,
                **({"task_family_probe_count": family_probe_count}
                    if family_probe_count is not None else {})}
            condition_scores = [item for item in score_rows
                if item.get("condition_id") == condition.get("condition_id")]
            task_outcome: dict[str, Any] = {"posture": "not_scored_or_legacy"}
            if raw_scores is not None:
                if len(condition_scores) != 1:
                    candidate_findings.append(
                        "developmental_experiment_condition_score_missing_or_ambiguous")
                    task_outcome = {"posture": "score_binding_invalid"}
                else:
                    score = condition_scores[0]
                    correct_count = score.get("correct_count")
                    probe_count = score.get("probe_count")
                    valid_counts = (correct_count is None and probe_count is None
                        and family_probe_count is None) or (
                        type(correct_count) is int and type(probe_count) is int
                        and 0 <= correct_count <= probe_count <= 16
                        and (family_probe_count is None
                            or probe_count == family_probe_count))
                    if (not isinstance(score.get("score_digest"), str)
                            or re.fullmatch(r"sha256:[0-9a-f]{64}",
                                score["score_digest"]) is None
                            or not score_projection_is_consistent(
                                score, expected_probe_count=family_probe_count)
                            or not valid_counts):
                        candidate_findings.append(
                            "developmental_experiment_condition_score_invalid")
                        task_outcome = {"posture": "score_binding_invalid"}
                    else:
                        task_outcome = {"posture": "run_owner_score_bound_to_condition",
                            "condition_id": condition.get("condition_id"),
                            "inference_receipt_id": condition.get("inference_receipt_id"),
                            "inference_receipt_digest": condition.get("inference_receipt_digest"),
                            "output_digest": condition.get("output_digest"),
                            "score_digest": score["score_digest"],
                            "score_status": score["status"],
                            "correct": score.get("correct"),
                            "correct_count": correct_count, "probe_count": probe_count,
                            "oracle_answer_retained": False,
                            "causal_effect_established": False}
            history_linkage: dict[str, Any] = {
                "posture": "invocation_receipt_bound_ledger_corroboration_not_performed",
                "request_id": condition.get("request_id"),
                "request_digest": condition.get("request_digest"),
                "purpose": "resident_developmental_history_intervention_experiment",
                "model_id": condition.get("model_id") or run_payload.get("model_id"),
                "cognitive_model_id": run_payload.get("model_id"),
                "invocation_authority_map_digest": condition.get("authority_map_digest"),
                "model_artifact_digest": condition.get("model_artifact_digest")
                    or run_payload.get("model_artifact_digest"),
                "allocation_digest": condition.get("resource_allocation_digest"),
                "attempt_id": condition.get("resource_attempt_id"),
                "consumption_receipt_digests": list(consumption),
                "linkage_digest": resource_linkage_digest,
                "effect_receipt_id": condition.get("inference_receipt_id"),
                "effect_receipt_digest": condition.get("inference_receipt_digest"),
                "_lineage_findings": candidate_findings}
            history_candidate_payload: dict[str, Any] = {
                "resource_linkage": history_linkage,
                "invocation_request_context_linkage": request_context,
                "invocation_receipt_id": history_linkage["effect_receipt_id"],
                "invocation_receipt_digest": history_linkage["effect_receipt_digest"],
                "_developmental_history_task_outcome": task_outcome,
                "active_model_identity_digest": (digest(condition["active_model_identity"])
                    if isinstance(condition.get("active_model_identity"), Mapping) else None),
                "_lineage_findings": candidate_findings,
                "_developmental_history_run_id": run_payload.get("run_id"),
                "_developmental_history_run_digest": run_payload.get("run_digest"),
                "_developmental_history_source_record_id": run.get("source_id"),
                "_developmental_history_source_record_digest": run.get("digest"),
                "_developmental_history_condition": condition.get("condition_id"),
                "_developmental_history_observation_id": observation_id,
                "_developmental_history_observation_digest": condition.get("observation_digest"),
                "_developmental_history_protocol_id": run_payload.get("protocol_id"),
                "_developmental_history_protocol_digest": run_payload.get("protocol_digest"),
                "_developmental_history_task_family_id": task_family_id,
                "_developmental_history_model_identity": condition.get("active_model_identity")}
            synthetic: dict[str, Any] = {"source_kind": "embodiment",
                "source_id": "developmental-history-invocation-candidate:" + observation_id,
                "subject_id": observation_id,
                "subject_kind": "developmental_history_intervention_experiment",
                "payload": history_candidate_payload}
            synthetic["digest"] = record_digest(synthetic)
            developmental_history_candidates[str(synthetic["source_id"])] = synthetic["payload"]
            proposal_rows.append(synthetic)
    if include_model_replacement:
        for run in records:
            if (run.get("source_kind") != "embodiment"
                    or run.get("subject_kind") != "developmental_model_replacement_experiment"
                    or not isinstance(run.get("payload"), Mapping)):
                continue
            run_payload = run["payload"]
            observations = run_payload.get("observations", ())
            if not isinstance(observations, (list, tuple)):
                continue
            for observation in observations[:5]:
                if not isinstance(observation, Mapping) or observation.get(
                        "resource_attribution_posture") != "linkage_digest_bound_ledger_reconciliation_pending":
                    continue
                candidate_findings = []
                if run.get("digest") != record_digest(run):
                    candidate_findings.append("model_replacement_run_source_binding_invalid")
                observation_digest = observation.get("observation_digest")
                model_replacement_observation_id = observation.get("observation_id")
                if (not isinstance(observation_digest, str)
                        or len(observation_digest) != 71
                        or not observation_digest.startswith("sha256:")
                        or any(character not in "0123456789abcdef"
                            for character in observation_digest[7:])
                        or model_replacement_observation_id != "model-replacement-observation-"
                            + observation_digest[7:31]):
                    candidate_findings.append("model_replacement_observation_binding_invalid")
                consumption = observation.get("resource_consumption_receipt_digests")
                if not isinstance(consumption, (list, tuple)):
                    candidate_findings.append("model_replacement_resource_linkage_shape_invalid")
                    consumption = ()
                request_context = {"experiment_condition": observation.get("condition_id"),
                    "experiment_protocol_id": run_payload.get("protocol_id"),
                    "history_record_ids": list(observation.get("history_record_ids") or ()),
                    "history_record_digests": list(observation.get("history_record_digests") or ()),
                    "history_withheld": observation.get("history_withheld")}
                raw_score = observation.get("objective_task_score")
                if (isinstance(raw_score, Mapping)
                        and raw_score.get("schema_version") in {
                            "sentientos.objective_task_score:v3",
                        "sentientos.objective_task_score:v4",
                        "sentientos.objective_task_score:v5"}):
                    request_context["task_family_probe_count"] = raw_score.get("probe_count")
                model_task_outcome: dict[str, Any] = {"posture": "not_scored_or_legacy"}
                if raw_score is not None:
                    correct_count = raw_score.get("correct_count") if isinstance(raw_score, Mapping) else None
                    probe_count = raw_score.get("probe_count") if isinstance(raw_score, Mapping) else None
                    valid_counts = (correct_count is None and probe_count is None) or (
                        type(correct_count) is int and type(probe_count) is int
                        and 0 <= correct_count <= probe_count <= 16)
                    if (not isinstance(raw_score, Mapping)
                            or not isinstance(raw_score.get("score_digest"), str)
                            or re.fullmatch(r"sha256:[0-9a-f]{64}",
                                raw_score["score_digest"]) is None
                            or not score_projection_is_consistent(raw_score)
                            or not valid_counts):
                        candidate_findings.append(
                            "model_replacement_condition_score_invalid")
                        model_task_outcome = {"posture": "score_binding_invalid"}
                    else:
                        model_task_outcome = {"posture": "run_owner_score_bound_to_condition",
                            "condition_id": observation.get("condition_id"),
                            "inference_receipt_id": observation.get("inference_receipt_id"),
                            "inference_receipt_digest": observation.get("inference_receipt_digest"),
                            "output_digest": observation.get("output_digest"),
                            "score_digest": raw_score["score_digest"],
                            "score_status": raw_score["status"],
                            "correct": raw_score.get("correct"),
                            "correct_count": correct_count, "probe_count": probe_count,
                            "oracle_answer_retained": False,
                            "causal_effect_established": False}
                linkage = {"posture": "invocation_receipt_bound_ledger_corroboration_not_performed",
                    "request_id": observation.get("request_id"),
                    "request_digest": observation.get("request_digest"),
                    "purpose": "resident_developmental_model_replacement_experiment",
                    # Invocation receipts use the authority-map model record id;
                    # retain the separately governed cognitive/catalog model id
                    # as context rather than substituting it into the receipt join.
                    "model_id": observation.get("invocation_model_id") or observation.get("model_id"),
                    "cognitive_model_id": observation.get("model_id"),
                    "invocation_authority_map_digest": observation.get("invocation_authority_map_digest"),
                    "model_artifact_digest": observation.get("model_artifact_digest"),
                    "allocation_digest": observation.get("resource_allocation_digest"),
                    "attempt_id": observation.get("resource_attempt_id"),
                    "consumption_receipt_digests": list(consumption),
                    "linkage_digest": observation.get("resource_linkage_digest"),
                    "effect_receipt_id": observation.get("inference_receipt_id"),
                    "effect_receipt_digest": observation.get("inference_receipt_digest"),
                    "_lineage_findings": candidate_findings}
                candidate_id = str(observation.get("observation_id") or "")
                synthetic = {"source_kind": "embodiment",
                    "source_id": "model-replacement-invocation-candidate:" + candidate_id,
                    "subject_id": candidate_id, "subject_kind": "embodied_strategy_proposal",
                    "payload": {"resource_linkage": linkage,
                        "invocation_request_context_linkage": request_context,
                        "invocation_receipt_id": linkage["effect_receipt_id"],
                        "invocation_receipt_digest": linkage["effect_receipt_digest"],
                        "_model_replacement_task_outcome": model_task_outcome,
                        "active_model_identity_digest": observation.get("model_identity_digest"),
                        "declared_software_generation": run_payload.get("software_generation_identity"),
                        "software_generation_posture": run_payload.get("software_generation_posture"),
                        "software_execution_provenance_digest": None,
                        "_lineage_findings": candidate_findings,
                        "_model_replacement_run_id": run_payload.get("run_id"),
                        "_model_replacement_run_digest": run_payload.get("run_digest"),
                        "_model_replacement_source_record_id": run.get("source_id"),
                        "_model_replacement_source_record_digest": run.get("digest"),
                        "_model_replacement_condition": observation.get("condition_id"),
                        "_model_identity_digest": observation.get("model_identity_digest"),
                        "_model_provenance_digest": observation.get("model_provenance_manifest_digest"),
                        "_causal_context_id": observation.get("causal_context_id"),
                        "_causal_context_digest": observation.get("causal_context_digest")}}
                synthetic["digest"] = record_digest(synthetic)
                model_replacement_candidates[str(synthetic["source_id"])] = synthetic["payload"]
                proposal_rows.append(synthetic)
    linked_candidates = [item for item in proposal_rows
        if isinstance(item.get("payload"), Mapping)
        and isinstance(item["payload"].get("resource_linkage"), Mapping)
        and (item["payload"]["resource_linkage"].get("posture") != "legacy_or_unlinked_invocation"
            or any(item["payload"]["resource_linkage"].get(key) for key in (
                "allocation_digest", "attempt_id", "consumption_receipt_digests", "linkage_digest")))]
    receipt_event_times: dict[str, set[str]] = {}
    for resource in resource_rows:
        resource_payload = resource.get("payload")
        if (resource.get("digest") != record_digest(resource)
                or not isinstance(resource_payload, Mapping)
                or resource_payload.get("lineage_posture") != "verified"
                or resource_payload.get("recovery_posture") != "reconciled_or_restored"
                or resource_payload.get("retention_posture") != "complete"):
            continue
        for receipt in resource_rows_for(resource_payload, "consumption_receipts"):
            if (isinstance(receipt, Mapping) and isinstance(receipt.get("receipt_digest"), str)
                    and isinstance(receipt.get("observed_at"), str)):
                receipt_event_times.setdefault(str(receipt["receipt_digest"]), set()).add(
                    str(receipt["observed_at"]))

    def candidate_event_order(item: Mapping[str, Any]) -> tuple[int, datetime, str]:
        unknown_time = datetime.min.replace(tzinfo=timezone.utc)
        payload = item.get("payload")
        linkage = payload.get("resource_linkage") if isinstance(payload, Mapping) else None
        receipt_digests = linkage.get("consumption_receipt_digests") if isinstance(linkage, Mapping) else None
        if not isinstance(receipt_digests, (tuple, list)) or not receipt_digests:
            return (0, unknown_time, str(item.get("source_id", "")))
        instants: list[datetime] = []
        for receipt_digest in receipt_digests:
            candidates = receipt_event_times.get(str(receipt_digest), set())
            if len(candidates) != 1:
                return (0, unknown_time, str(item.get("source_id", "")))
            try:
                event_time = datetime.fromisoformat(next(iter(candidates)).replace("Z", "+00:00"))
                if event_time.tzinfo is None or event_time.utcoffset() is None:
                    return (0, unknown_time, str(item.get("source_id", "")))
                instants.append(event_time.astimezone(timezone.utc))
            except (OverflowError, OSError, ValueError):
                return (0, unknown_time, str(item.get("source_id", "")))
        return (1, max(instants), str(item.get("source_id", "")))

    # Keep the newest receipt-bound events inside the projection bound. Unknown
    # or conflicting timestamps sort before actual parsed event times; they do
    # not receive a synthetic current timestamp. Omission remains digest-bound.
    linked_candidates.sort(key=candidate_event_order)
    omitted_candidates = linked_candidates[:-max_records]
    proposal_rows = linked_candidates[-max_records:]
    output: list[dict[str, Any]] = []
    for proposal in proposal_rows[-max_records:]:
        payload = proposal.get("payload")
        if not isinstance(payload, Mapping):
            continue
        linkage_value = payload.get("resource_linkage")
        if not isinstance(linkage_value, Mapping):
            continue
        proposal_resource_linkage = linkage_value
        findings: list[str] = []
        raw_lineage_findings = proposal_resource_linkage.get("_lineage_findings", ())
        if not isinstance(raw_lineage_findings, (list, tuple)):
            raw_lineage_findings = ()
        findings.extend(str(item) for item in raw_lineage_findings
            if isinstance(item, str))
        if proposal_resource_linkage.get("posture") != "invocation_receipt_bound_ledger_corroboration_not_performed":
            findings.append("invocation_resource_linkage_posture_unrecognized")
        allocations: list[Mapping[str, Any]] = []
        ledger_receipts: list[Mapping[str, Any]] = []
        if proposal.get("digest") != record_digest(proposal):
            findings.append("strategy_proposal_record_digest_invalid")
        matches: list[tuple[Mapping[str, Any], Mapping[str, Any]]] = []
        for resource in resource_rows:
            resource_payload = resource.get("payload")
            if resource.get("digest") != record_digest(resource) or not isinstance(resource_payload, Mapping):
                continue
            for invocation in resource_rows_for(resource_payload, "invocation_receipts"):
                if (isinstance(invocation, Mapping)
                        and invocation.get("receipt_id") == proposal_resource_linkage.get("effect_receipt_id")
                        and invocation.get("receipt_digest") == proposal_resource_linkage.get("effect_receipt_digest")):
                    matches.append((resource, invocation))
        resource_record: Mapping[str, Any] | None = None
        invocation_row: Mapping[str, Any] | None = None
        if len(matches) != 1:
            findings.append("resource_invocation_projection_missing_or_ambiguous")
        else:
            resource_record, invocation_row = matches[0]
            resource_payload = resource_record["payload"]
            raw_expected_receipts = proposal_resource_linkage.get("consumption_receipt_digests", ())
            expected_receipts = tuple(str(item) for item in raw_expected_receipts) if isinstance(
                raw_expected_receipts, (list, tuple)) else ()
            if (invocation_row.get("request_id") != proposal_resource_linkage.get("request_id")
                    or invocation_row.get("request_digest") != proposal_resource_linkage.get("request_digest")
                    or invocation_row.get("purpose") != proposal_resource_linkage.get("purpose")
                    or invocation_row.get("model_id") != proposal_resource_linkage.get("model_id")
                    or invocation_row.get("model_artifact_digest") != proposal_resource_linkage.get("model_artifact_digest")
                    or (proposal_resource_linkage.get("invocation_authority_map_digest") is not None
                        and invocation_row.get("authority_map_digest")
                            != proposal_resource_linkage.get("invocation_authority_map_digest"))
                    or invocation_row.get("resource_allocation_digest") != proposal_resource_linkage.get("allocation_digest")
                    or invocation_row.get("resource_attempt_id") != proposal_resource_linkage.get("attempt_id")
                    or tuple(invocation_row.get("resource_consumption_receipt_digests") or ()) != expected_receipts
                    or invocation_row.get("resource_linkage_digest") != proposal_resource_linkage.get("linkage_digest")):
                findings.append("resource_invocation_linkage_substitution")
            if (resource_payload.get("lineage_posture") != "verified"
                    or resource_payload.get("recovery_posture") != "reconciled_or_restored"
                    or resource_payload.get("retention_posture") != "complete"
                    or resource_payload.get("incomplete_attempt_count") != 0):
                findings.append("resource_ledger_projection_incomplete")
            allocations = [item for item in resource_rows_for(resource_payload, "allocations")
                if isinstance(item, Mapping) and item.get("allocation_digest") == proposal_resource_linkage.get("allocation_digest")]
            if len(allocations) != 1:
                findings.append("resource_allocation_missing_or_ambiguous")
            attempts = [item for item in resource_rows_for(resource_payload, "attempts")
                if isinstance(item, Mapping) and item.get("attempt_id") == proposal_resource_linkage.get("attempt_id")]
            if len(attempts) != 1 or (allocations and attempts
                    and attempts[0].get("allocation_id") != allocations[0].get("allocation_id")):
                findings.append("resource_attempt_missing_or_substituted")
            raw_consumption_receipts = resource_payload.get("consumption_receipts", ())
            if not isinstance(raw_consumption_receipts, (list, tuple)):
                findings.append("resource_consumption_receipt_collection_invalid")
                raw_consumption_receipts = ()
            ledger_receipts = [item for item in raw_consumption_receipts
                if isinstance(item, Mapping) and item.get("receipt_digest") in expected_receipts]
            if (len(ledger_receipts) != len(expected_receipts)
                    or len({item.get("receipt_digest") for item in ledger_receipts}) != len(expected_receipts)
                    or any(item.get("attempt_id") != proposal_resource_linkage.get("attempt_id")
                        or item.get("allocation_digest") != proposal_resource_linkage.get("allocation_digest")
                        or (allocations and item.get("principal_binding_digest") != allocations[0].get("principal_binding_digest"))
                        for item in ledger_receipts)):
                findings.append("resource_consumption_receipt_missing_or_substituted")
            reconciled = [item for item in ledger_receipts if item.get("state") == "reconciled"
                and item.get("effect_receipt_digest") == proposal_resource_linkage.get("effect_receipt_digest")]
            if len(reconciled) != 1:
                findings.append("resource_effect_receipt_not_reconciled")
            begun = [item for item in raw_consumption_receipts
                if isinstance(item, Mapping)
                and item.get("attempt_id") == proposal_resource_linkage.get("attempt_id")
                and item.get("allocation_digest") ==
                    proposal_resource_linkage.get("allocation_digest")
                and item.get("state") == "attempt_begun"]
            measured = [item for item in ledger_receipts
                if item.get("state") in {"measured_completed", "measured_timeout",
                    "measured_backend_failure", "measured_cancelled"}]
            if (len(ledger_receipts) != 2 or len(begun) != 1 or len(measured) != 1
                    or len(reconciled) != 1):
                findings.append("resource_consumption_receipt_chain_incomplete")
            else:
                begun_row, measured_row, reconciled_row = (
                    begun[0], measured[0], reconciled[0])
                measured_values = measured_row.get("measured_values")
                reconciled_values = reconciled_row.get("measured_values")
                if (begun_row.get("previous_receipt_digest") is not None
                        or begun_row.get("effect_receipt_digest") is not None
                        or measured_row.get("previous_receipt_digest")
                            != begun_row.get("receipt_digest")
                        or measured_row.get("effect_receipt_digest") is not None
                        or reconciled_row.get("previous_receipt_digest")
                            != measured_row.get("receipt_digest")
                        or reconciled_row.get("effect_receipt_digest")
                            != proposal_resource_linkage.get("effect_receipt_digest")
                        or not isinstance(measured_values, Mapping)
                        or not isinstance(reconciled_values, Mapping)
                        or dict(measured_values) != dict(reconciled_values)
                        or any(not isinstance(item.get("measured_values"), Mapping)
                            or item["measured_values"].get("generation_attempted") is not True
                            or type(item["measured_values"].get(
                                "call_units_consumed")) is not int
                            or item["measured_values"].get("call_units_consumed") != 1
                            for item in (begun_row, measured_row, reconciled_row))
                        or any(not projected_receipt_is_valid(item)
                            for item in (begun_row, measured_row, reconciled_row))):
                    findings.append("resource_consumption_receipt_chain_invalid")
            if resource_record.get("digest") != record_digest(resource_record):
                findings.append("resource_world_state_record_digest_invalid")

        semantic_linkage = {key: proposal_resource_linkage.get(key) for key in (
            "request_id", "request_digest", "purpose", "model_id", "model_artifact_digest",
            "invocation_authority_map_digest",
            "allocation_digest", "attempt_id", "consumption_receipt_digests", "linkage_digest",
            "effect_receipt_id", "effect_receipt_digest")}
        if not isinstance(semantic_linkage["consumption_receipt_digests"], (list, tuple)):
            findings.append("invocation_consumption_linkage_shape_invalid")
            expected_receipt_digests: tuple[str, ...] = ()
        else:
            expected_receipt_digests = tuple(str(item)
                for item in semantic_linkage["consumption_receipt_digests"])
        authenticated_linkage = {"receipt_digest": semantic_linkage["effect_receipt_digest"],
            "allocation_digest": semantic_linkage["allocation_digest"],
            "attempt_id": semantic_linkage["attempt_id"],
            "consumption_receipt_digests": expected_receipt_digests}
        if (not semantic_linkage["effect_receipt_id"]
                or not semantic_linkage["effect_receipt_digest"]
                or not semantic_linkage["allocation_digest"]
                or not semantic_linkage["attempt_id"]
                or not expected_receipt_digests
                or semantic_linkage["linkage_digest"] != digest_payload(authenticated_linkage)):
            findings.append("invocation_resource_linkage_digest_invalid")
        measurement_fields = ("generation_attempted", "call_units_consumed",
            "generated_output_size_bytes", "returned_output_size_bytes",
            "output_truncated", "latency_ms")
        measurement_evidence = ([{
            "receipt_id": item.get("receipt_id"),
            "receipt_digest": item.get("receipt_digest"),
            "state": item.get("state"), "observed_at": item.get("observed_at"),
            "previous_receipt_digest": item.get("previous_receipt_digest"),
            "effect_receipt_digest": item.get("effect_receipt_digest"),
            "measured_values": ({key: item["resource_specific_measurement"].get(key)
                for key in measurement_fields}
                if isinstance(item.get("resource_specific_measurement"), Mapping) else {}),
            "measurement_posture": item.get("measurement_posture")}
            for item in ledger_receipts]
            if resource_record is not None and not findings else [])
        resource_ref = ({"source_id": resource_record.get("source_id"),
            "record_digest": resource_record.get("digest"),
            "ledger_digest": resource_record.get("payload", {}).get("ledger_digest")}
            if resource_record is not None else None)
        allocation_identity = None
        if resource_record is not None and len(allocations) == 1:
            allocation = allocations[0]
            allocation_identity = {key: allocation.get(key) for key in (
                "allocation_id", "allocation_digest", "principal_id", "principal_binding_digest",
                "principal_epoch", "resource_kind", "epoch", "policy_digest")}
        request_context_value = payload.get("invocation_request_context_linkage")
        task_context = ({key: request_context_value.get(key) for key in (
            "experiment_condition", "experiment_protocol_id", "history_record_ids",
            "history_record_digests")}
            if isinstance(request_context_value, Mapping) else None)
        join: dict[str, Any] = {"source_kind": WorldStateSourceKind.RESOURCE_GOVERNOR.value,
            "source_id": "strategy-resource-lineage:" + digest({
                "proposal_id": proposal.get("subject_id"),
                "invocation_receipt_digest": proposal_resource_linkage.get("effect_receipt_digest")})[:24],
            "schema_version": "sentientos.strategy_invocation_resource_lineage:v1",
            "subject_id": str(proposal.get("subject_id", "")),
            "subject_kind": "strategy_invocation_resource_lineage",
            "stage": "observation", "disposition": "verified" if not findings else "degraded",
            "evidence_strength": "reconciled_resource_lineage" if not findings else "incomplete_resource_lineage",
            "effect_claimed": False, "effect_proven": False,
            "observed_at": None, "retrieved_at": resource_record.get("retrieved_at") if resource_record else None,
            "payload": {"strategy_proposal_id": proposal.get("subject_id"),
                "strategy_proposal_record_digest": proposal.get("digest"),
                "invocation_receipt_id": payload.get("invocation_receipt_id"),
                "invocation_receipt_digest": proposal_resource_linkage.get("effect_receipt_digest"),
                "resource_linkage": semantic_linkage, "resource_record": resource_ref,
                "allocation_identity": allocation_identity,
                "principal_id": (allocation_identity.get("principal_id")
                    if allocation_identity is not None else None),
                "principal_binding_digest": (allocation_identity.get("principal_binding_digest")
                    if allocation_identity is not None else None),
                "model_attribution": {"model_id": proposal_resource_linkage.get("cognitive_model_id") or proposal_resource_linkage.get("model_id"),
                    "invocation_model_id": proposal_resource_linkage.get("model_id"),
                    "invocation_authority_map_digest": proposal_resource_linkage.get("invocation_authority_map_digest"),
                    "model_artifact_digest": proposal_resource_linkage.get("model_artifact_digest"),
                    "active_model_identity_digest": payload.get("active_model_identity_digest")},
                "software_attribution": {"declared_generation": payload.get("declared_software_generation"),
                    "generation_posture": payload.get("software_generation_posture"),
                    "execution_provenance_digest": payload.get("software_execution_provenance_digest")},
                "task_context": task_context,
                "event_times": sorted(str(item.get("observed_at")) for item in ledger_receipts
                    if isinstance(item.get("observed_at"), str)) if resource_record is not None else [],
                "resource_measurement_posture": ("verified_ledger_receipt_values"
                    if measurement_evidence else "unknown_unverified_or_missing_lineage"),
                "resource_consumption_evidence": measurement_evidence,
                "lineage_findings": sorted(set(findings)),
                "shared_host_cpu_gpu_attribution": "unknown_without_independent_observation",
                "interpretation": "resource_use_for_strategy_inference_not_external_consequence",
                "current_truth": False, "authority": False},
        }
        model_candidate = model_replacement_candidates.get(str(proposal.get("source_id", "")))
        if model_candidate is not None:
            join["source_id"] = "model-replacement-resource-lineage:" + digest({
                "observation_id": model_candidate.get("invocation_receipt_id"),
                "invocation_receipt_digest": proposal_resource_linkage.get("effect_receipt_digest")})[:24]
            join["schema_version"] = "sentientos.model_replacement_invocation_resource_lineage:v1"
            join["subject_kind"] = "model_replacement_invocation_resource_lineage"
            join["payload"].pop("strategy_proposal_id", None)
            join["payload"].pop("strategy_proposal_record_digest", None)
            join["payload"].update({
                "model_replacement_run_id": model_candidate.get("_model_replacement_run_id"),
                "model_replacement_run_digest": model_candidate.get("_model_replacement_run_digest"),
                "model_replacement_source_record_id": model_candidate.get("_model_replacement_source_record_id"),
                "model_replacement_source_record_digest": model_candidate.get(
                    "_model_replacement_source_record_digest"),
                "model_replacement_condition": model_candidate.get("_model_replacement_condition"),
                "model_identity_digest": model_candidate.get("_model_identity_digest"),
                "model_provenance_manifest_digest": model_candidate.get("_model_provenance_digest"),
                "causal_context_id": model_candidate.get("_causal_context_id"),
                "causal_context_digest": model_candidate.get("_causal_context_digest"),
                "task_outcome": model_candidate.get("_model_replacement_task_outcome")})
        history_candidate = developmental_history_candidates.get(str(proposal.get("source_id", "")))
        if history_candidate is not None:
            join["source_id"] = "developmental-history-resource-lineage:" + digest({
                "observation_id": history_candidate.get("_developmental_history_observation_id"),
                "invocation_receipt_digest": proposal_resource_linkage.get("effect_receipt_digest")})[:24]
            join["schema_version"] = "sentientos.developmental_history_invocation_resource_lineage:v1"
            join["subject_id"] = str(history_candidate.get("_developmental_history_observation_id") or "")
            join["subject_kind"] = "developmental_history_invocation_resource_lineage"
            join["payload"].pop("strategy_proposal_id", None)
            join["payload"].pop("strategy_proposal_record_digest", None)
            join["payload"]["interpretation"] = (
                "resource use for developmental experiment inference; not external consequence or capability proof")
            join["payload"].update({
                "developmental_history_run_id": history_candidate.get("_developmental_history_run_id"),
                "developmental_history_run_digest": history_candidate.get("_developmental_history_run_digest"),
                "developmental_history_source_record_id": history_candidate.get(
                    "_developmental_history_source_record_id"),
                "developmental_history_source_record_digest": history_candidate.get(
                    "_developmental_history_source_record_digest"),
                "developmental_history_condition": history_candidate.get("_developmental_history_condition"),
                "developmental_history_observation_id": history_candidate.get(
                    "_developmental_history_observation_id"),
                "developmental_history_observation_digest": history_candidate.get(
                    "_developmental_history_observation_digest"),
                "developmental_history_protocol_id": history_candidate.get(
                    "_developmental_history_protocol_id"),
                "developmental_history_protocol_digest": history_candidate.get(
                    "_developmental_history_protocol_digest"),
                "task_family_id": history_candidate.get("_developmental_history_task_family_id"),
                "active_model_identity": history_candidate.get("_developmental_history_model_identity"),
                "task_outcome": history_candidate.get("_developmental_history_task_outcome")})
        join["digest"] = record_digest(join)
        if len(json.dumps(join, sort_keys=True, separators=(",", ":")).encode("utf-8")) > 32_768:
            raise ValueError("resource_proposal_join_record_oversized")
        output.append(join)
    if omitted_candidates:
        retained_identity_digest = digest([(str(item.get("source_id", "")),
            str(item.get("digest", ""))) for item in linked_candidates])
        overflow = {"source_kind": WorldStateSourceKind.RESOURCE_GOVERNOR.value,
            "source_id": "resource-lineage-retention:" + retained_identity_digest[:24],
            "schema_version": "sentientos.resource_invocation_lineage_retention:v1",
            "subject_id": retained_identity_digest,
            "subject_kind": "resource_invocation_lineage_retention",
            "stage": "observation", "disposition": "degraded",
            "evidence_strength": "bounded_projection_omission",
            "effect_claimed": False, "effect_proven": False, "observed_at": None,
            "payload": {"selected_candidate_count": len(linked_candidates),
                "projected_candidate_count": len(proposal_rows),
                "omitted_candidate_count": len(omitted_candidates),
                "candidate_set_digest": retained_identity_digest,
                "omitted_candidate_identities": [{"source_id": str(item.get("source_id", "")),
                    "record_digest": str(item.get("digest", ""))} for item in omitted_candidates],
                "current_truth": False, "authority": False}}
        overflow["digest"] = record_digest(overflow)
        output.append(overflow)
    return output

def render_markdown(e: HostResourceRuntimeEvaluation) -> str:
    s=summary_for_evaluation(e)
    return "\n".join(["# Host Resource Observation Runtime", "", f"- Evaluation: `{e.evaluation_id}`", f"- Admission: `{e.epoch.admission_outcome}` / `{e.epoch.admission_decision_ref}`", f"- Collectors: `{s['collector_status_counts']}`", f"- Pressure: `{', '.join(e.pressure_report.pressure_labels)}`", f"- Policy: `{e.policy_decision.status}`", "- Effects: `none`; proposals are not fulfillment.", ""])

def persist_evidence_bundle(root: Path | str, e: HostResourceRuntimeEvaluation, *, tick_id: str) -> HostResourceRuntimeReceipt:
    root=Path(root) / "host_resource_runtime" / _id("tick_", {"tick": tick_id, "evaluation": e.evaluation_id})
    root.mkdir(parents=True, exist_ok=True)
    items={"plan":e.plan.to_dict(),"epoch":e.epoch.to_dict(),"collector_results":[r.to_dict() for r in e.epoch.results],"resource_snapshot":e.snapshot.to_dict(),"pressure_report":e.pressure_report.to_dict(),"policy_decision":e.policy_decision.to_dict(),"proposal_receipts":[r.to_dict() for r in e.proposal_receipts],"summary":summary_for_evaluation(e)}
    paths={}
    for name,obj in items.items():
        target=root/f"{name}.json"; tmp=target.with_suffix(".json.tmp"); tmp.write_text(json.dumps(redact_value(obj), sort_keys=True, indent=2), encoding="utf-8"); tmp.replace(target); paths[name]=target.as_posix()
    md=root/"summary.md"; tmp=md.with_suffix(".md.tmp"); tmp.write_text(render_markdown(e), encoding="utf-8"); tmp.replace(md); paths["markdown"]=md.as_posix()
    bdig=digest(items); latest=Path(root).parent/"latest.json"; t=latest.with_suffix(".json.tmp"); t.write_text(json.dumps(redact_value({"bundle_digest":bdig,"summary":items["summary"],"artifact_paths":paths}), sort_keys=True, indent=2), encoding="utf-8"); t.replace(latest)
    return HostResourceRuntimeReceipt(_id("hrrc_", {"evaluation":e.evaluation_id,"bundle":bdig}), e.evaluation_id, bdig, root.as_posix(), paths, e.semantic_digest)
