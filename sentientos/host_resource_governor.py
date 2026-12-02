"""Read-only host resource pressure governor scaffold for SentientOS Phase 1.

This module classifies supplied telemetry and emits proposal-only candidate
summaries for later governance. It never cools hardware, changes power profiles,
kills processes, restarts services, installs packages, modifies drivers, opens
network authority, invokes providers, assembles prompts, or mutates host state.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass, field
from typing import Any, Mapping, Sequence

PRESSURE_LABELS = frozenset(
    {
        "nominal",
        "cpu_pressure",
        "memory_pressure",
        "gpu_pressure",
        "disk_pressure",
        "network_pressure",
        "thermal_pressure",
        "fan_signal_present",
        "battery_pressure",
        "service_degraded",
        "telemetry_incomplete",
        "sensor_unavailable",
        "unknown",
    }
)
ACTIONABLE_RESOURCE_PRESSURE_LABELS = frozenset({
    "cpu_pressure", "memory_pressure", "gpu_pressure", "thermal_pressure",
})
CANDIDATE_KINDS = frozenset(
    {
        "reduce_model_load_candidate",
        "defer_heavy_task_candidate",
        "request_operator_review_candidate",
        "inspect_thermal_state_candidate",
        "inspect_disk_pressure_candidate",
        "inspect_service_health_candidate",
        "future_cooling_policy_candidate",
    }
)
FORBIDDEN_MARKER_KEYS = frozenset(
    {
        "actuation_claimed",
        "host_mutation_claimed",
        "fan_pwm_write_marker",
        "thermal_write_marker",
        "process_kill_marker",
        "service_restart_marker",
        "package_install_marker",
        "driver_install_marker",
        "provider_invocation_marker",
        "network_egress_marker",
        "prompt_assembly_marker",
    }
)


@dataclass(frozen=True)
class HostResourceTelemetrySnapshot:
    snapshot_id: str
    cpu_utilization_percent: float | None = None
    ram_utilization_percent: float | None = None
    gpu_utilization_percent: float | None = None
    vram_utilization_percent: float | None = None
    disk_utilization_percent: float | None = None
    disk_free_bytes: int | None = None
    network_rx_bytes_per_second: float | None = None
    network_tx_bytes_per_second: float | None = None
    process_count: int | None = None
    thermal_zone_temperatures_c: Mapping[str, float] = field(default_factory=dict)
    fan_rpm_observations: Mapping[str, float] = field(default_factory=dict)
    battery_percent: float | None = None
    battery_charging: bool | None = None
    power_profile_label: str | None = None
    model_runtime_pressure_labels: tuple[str, ...] = ()
    service_health_labels: tuple[str, ...] = ()
    unavailable_sensor_labels: tuple[str, ...] = ()
    observed_at: str | None = None
    forbidden_markers: Mapping[str, bool] = field(default_factory=dict)
    metadata_only: bool = True
    no_host_actuation: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class HostResourceProposalCandidate:
    candidate_id: str
    kind: str
    reason_labels: tuple[str, ...]
    summary: str
    proposal_only: bool = True
    does_not_execute: bool = True
    does_not_mutate_host: bool = True
    requires_privilege_broker_for_future_action: bool = True
    requires_control_plane_admission_for_future_action: bool = True
    requires_operator_or_policy_approval_for_future_action: bool = True
    requires_audit_receipt_for_future_action: bool = True
    requires_rollback_receipt_for_future_action: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class HostResourcePressureReport:
    report_id: str
    snapshot_id: str
    pressure_labels: tuple[str, ...]
    findings: tuple[str, ...]
    proposal_candidates: tuple[HostResourceProposalCandidate, ...]
    threshold_policy: Mapping[str, Any] = field(default_factory=dict)
    metadata_only: bool = True
    observe_model_propose_only: bool = True
    no_host_actuation: bool = True
    no_fan_pwm_writes: bool = True
    no_process_kill_restart_install: bool = True
    no_provider_network_prompt_authority: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class HostResourceGovernorValidationResult:
    ok: bool
    findings: tuple[str, ...] = ()


def _tuple_str(value: Sequence[str] | None) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, str):
        items = (value,)
    elif isinstance(value, Sequence) and not isinstance(value, (bytes, bytearray)):
        items = tuple(value)
    else:
        raise ValueError("host_resource_labels_invalid")
    if any(not isinstance(item, str) or not item.strip() for item in items):
        raise ValueError("host_resource_labels_invalid")
    return tuple(items)


def build_host_resource_telemetry_snapshot(
    *,
    snapshot_id: str,
    cpu_utilization_percent: float | None = None,
    ram_utilization_percent: float | None = None,
    gpu_utilization_percent: float | None = None,
    vram_utilization_percent: float | None = None,
    disk_utilization_percent: float | None = None,
    disk_free_bytes: int | None = None,
    network_rx_bytes_per_second: float | None = None,
    network_tx_bytes_per_second: float | None = None,
    process_count: int | None = None,
    thermal_zone_temperatures_c: Mapping[str, float] | None = None,
    fan_rpm_observations: Mapping[str, float] | None = None,
    battery_percent: float | None = None,
    battery_charging: bool | None = None,
    power_profile_label: str | None = None,
    model_runtime_pressure_labels: Sequence[str] | None = None,
    service_health_labels: Sequence[str] | None = None,
    unavailable_sensor_labels: Sequence[str] | None = None,
    observed_at: str | None = None,
    forbidden_markers: Mapping[str, bool] | None = None,
) -> HostResourceTelemetrySnapshot:
    return HostResourceTelemetrySnapshot(
        snapshot_id=snapshot_id,
        cpu_utilization_percent=cpu_utilization_percent,
        ram_utilization_percent=ram_utilization_percent,
        gpu_utilization_percent=gpu_utilization_percent,
        vram_utilization_percent=vram_utilization_percent,
        disk_utilization_percent=disk_utilization_percent,
        disk_free_bytes=disk_free_bytes,
        network_rx_bytes_per_second=network_rx_bytes_per_second,
        network_tx_bytes_per_second=network_tx_bytes_per_second,
        process_count=process_count,
        thermal_zone_temperatures_c=dict(thermal_zone_temperatures_c or {}),
        fan_rpm_observations=dict(fan_rpm_observations or {}),
        battery_percent=battery_percent,
        battery_charging=battery_charging,
        power_profile_label=power_profile_label,
        model_runtime_pressure_labels=_tuple_str(model_runtime_pressure_labels),
        service_health_labels=_tuple_str(service_health_labels),
        unavailable_sensor_labels=_tuple_str(unavailable_sensor_labels),
        observed_at=observed_at,
        forbidden_markers=dict(forbidden_markers or {}),
    )


def _candidate(snapshot_id: str, kind: str, reason_labels: Sequence[str], summary: str) -> HostResourceProposalCandidate:
    material = {"snapshot_id": snapshot_id, "kind": kind, "reason_labels": sorted(str(label) for label in reason_labels), "summary": summary}
    candidate_id = "hrc_" + hashlib.sha256(json.dumps(material, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()[:24]
    return HostResourceProposalCandidate(candidate_id=candidate_id, kind=kind, reason_labels=tuple(material["reason_labels"]), summary=summary)


def evaluate_host_resource_pressure(
    snapshot: HostResourceTelemetrySnapshot,
    *,
    cpu_pressure_percent: float = 90.0,
    ram_pressure_percent: float = 90.0,
    gpu_pressure_percent: float = 90.0,
    vram_pressure_percent: float = 85.0,
    disk_pressure_percent: float = 90.0,
    thermal_pressure_c: float = 85.0,
    battery_low_percent: float = 15.0,
    network_pressure_bytes_per_second: float | None = None,
) -> HostResourcePressureReport:
    def finite_numeric(value: Any) -> bool:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return False
        try:
            return math.isfinite(float(value))
        except OverflowError:
            return False

    percentage_thresholds = {
        "cpu_pressure_percent": cpu_pressure_percent,
        "ram_pressure_percent": ram_pressure_percent,
        "gpu_pressure_percent": gpu_pressure_percent,
        "vram_pressure_percent": vram_pressure_percent,
        "disk_pressure_percent": disk_pressure_percent,
        "battery_low_percent": battery_low_percent,
    }
    for name, value in percentage_thresholds.items():
        if not finite_numeric(value) or not 0 <= value <= 100:
            raise ValueError(f"{name}_invalid")
    if not finite_numeric(thermal_pressure_c) or not -100 <= thermal_pressure_c <= 150:
        raise ValueError("thermal_pressure_c_invalid")
    if network_pressure_bytes_per_second is not None and (
            not finite_numeric(network_pressure_bytes_per_second)
            or network_pressure_bytes_per_second < 0):
        raise ValueError("network_pressure_bytes_per_second_invalid")

    labels: set[str] = set()
    findings: list[str] = []
    candidates: list[HostResourceProposalCandidate] = []
    invalid_measurements: list[str] = []

    def bounded_measurement(name: str, value: Any, *,
            minimum: float | None = None,
            maximum: float | None = None) -> float | None:
        if value is None:
            return None
        if not finite_numeric(value):
            invalid_measurements.append(name + "_invalid")
            return None
        number = float(value)
        if ((minimum is not None and number < minimum)
                or (maximum is not None and number > maximum)):
            invalid_measurements.append(name + "_out_of_range")
            return None
        return number

    measurements = {
        "cpu": bounded_measurement("cpu_utilization_percent",
            snapshot.cpu_utilization_percent, minimum=0, maximum=100),
        "ram": bounded_measurement("ram_utilization_percent",
            snapshot.ram_utilization_percent, minimum=0, maximum=100),
        "gpu": bounded_measurement("gpu_utilization_percent",
            snapshot.gpu_utilization_percent, minimum=0, maximum=100),
        "vram": bounded_measurement("vram_utilization_percent",
            snapshot.vram_utilization_percent, minimum=0, maximum=100),
        "disk": bounded_measurement("disk_utilization_percent",
            snapshot.disk_utilization_percent, minimum=0, maximum=100),
        "battery": bounded_measurement("battery_percent",
            snapshot.battery_percent, minimum=0, maximum=100),
        "network_rx": bounded_measurement("network_rx_bytes_per_second",
            snapshot.network_rx_bytes_per_second, minimum=0),
        "network_tx": bounded_measurement("network_tx_bytes_per_second",
            snapshot.network_tx_bytes_per_second, minimum=0),
    }
    if (network_pressure_bytes_per_second is not None
            and (measurements["network_rx"] is None
                or measurements["network_tx"] is None)):
        invalid_measurements.append("network_pressure_telemetry_missing")
    for name, value in (("disk_free_bytes", snapshot.disk_free_bytes),
            ("process_count", snapshot.process_count)):
        if value is not None and (type(value) is not int or value < 0):
            invalid_measurements.append(name + "_invalid")
    if (snapshot.battery_charging is not None
            and type(snapshot.battery_charging) is not bool):
        invalid_measurements.append("battery_charging_invalid")
    if not isinstance(snapshot.thermal_zone_temperatures_c, Mapping):
        invalid_measurements.append("thermal_zone_temperatures_invalid")
        thermal_zones: dict[str, float] = {}
    else:
        thermal_zones = {}
        for zone, temperature in snapshot.thermal_zone_temperatures_c.items():
            if not isinstance(zone, str) or not zone:
                invalid_measurements.append("thermal_zone_identity_invalid")
                continue
            number = bounded_measurement("thermal_zone_temperature_c",
                temperature, minimum=-100, maximum=150)
            if number is not None:
                thermal_zones[zone] = number
    if not isinstance(snapshot.fan_rpm_observations, Mapping):
        invalid_measurements.append("fan_rpm_observations_invalid")
        fan_observations: Mapping[str, Any] = {}
    else:
        fan_observations = snapshot.fan_rpm_observations
        for fan, rpm in fan_observations.items():
            if not isinstance(fan, str) or not fan:
                invalid_measurements.append("fan_identity_invalid")
                continue
            bounded_measurement("fan_rpm", rpm, minimum=0)
    if invalid_measurements:
        labels.add("telemetry_incomplete")
        findings.extend("invalid_measurement:" + item
            for item in sorted(set(invalid_measurements)))
    threshold_policy = {
        "schema_version": "sentientos.host_resource_pressure_threshold_policy:v1",
        "cpu_pressure_percent": cpu_pressure_percent,
        "ram_pressure_percent": ram_pressure_percent,
        "gpu_pressure_percent": gpu_pressure_percent,
        "vram_pressure_percent": vram_pressure_percent,
        "disk_pressure_percent": disk_pressure_percent,
        "thermal_pressure_c": thermal_pressure_c,
        "battery_low_percent": battery_low_percent,
        "network_pressure_bytes_per_second": network_pressure_bytes_per_second,
    }
    if (measurements["cpu"] is None and measurements["ram"] is None
            and measurements["disk"] is None):
        labels.add("telemetry_incomplete")
        findings.append("core_cpu_ram_disk_telemetry_incomplete")
    if snapshot.unavailable_sensor_labels:
        labels.add("sensor_unavailable")
        findings.append("sensor_unavailable:" + ",".join(sorted(snapshot.unavailable_sensor_labels)))
    if measurements["cpu"] is not None and measurements["cpu"] >= cpu_pressure_percent:
        labels.add("cpu_pressure")
        candidates.append(_candidate(snapshot.snapshot_id, "reduce_model_load_candidate", ("cpu_pressure",), "CPU pressure observed; future governance may reduce model load."))
    if measurements["ram"] is not None and measurements["ram"] >= ram_pressure_percent:
        labels.add("memory_pressure")
        candidates.append(_candidate(snapshot.snapshot_id, "defer_heavy_task_candidate", ("memory_pressure",), "Memory pressure observed; future governance may defer heavy work."))
    if ((measurements["gpu"] is not None
            and measurements["gpu"] >= gpu_pressure_percent)
            or (measurements["vram"] is not None
                and measurements["vram"] >= vram_pressure_percent)):
        labels.add("gpu_pressure")
        candidates.append(_candidate(snapshot.snapshot_id, "reduce_model_load_candidate", ("gpu_pressure",), "GPU/VRAM pressure observed; future governance may reduce model load."))
    if measurements["disk"] is not None and measurements["disk"] >= disk_pressure_percent:
        labels.add("disk_pressure")
        candidates.append(_candidate(snapshot.snapshot_id, "inspect_disk_pressure_candidate", ("disk_pressure",), "Disk pressure observed; future governance may inspect storage posture."))
    if network_pressure_bytes_per_second is not None:
        rx, tx = measurements["network_rx"], measurements["network_tx"]
        if ((rx is not None and rx >= network_pressure_bytes_per_second)
                or (tx is not None and tx >= network_pressure_bytes_per_second)):
            labels.add("network_pressure")
            candidates.append(_candidate(snapshot.snapshot_id, "request_operator_review_candidate", ("network_pressure",), "Network pressure observed; future governance may request operator review."))
    hot_zones = [zone for zone, temp in thermal_zones.items()
        if temp >= thermal_pressure_c]
    if hot_zones:
        labels.add("thermal_pressure")
        candidates.append(_candidate(snapshot.snapshot_id, "inspect_thermal_state_candidate", ("thermal_pressure",), "Thermal pressure observed; inspect-only candidate, not cooling action."))
        candidates.append(_candidate(snapshot.snapshot_id, "future_cooling_policy_candidate", ("thermal_pressure", "future_only"), "Future cooling policy candidate only; no fan/PWM or thermal writes are performed."))
    if fan_observations:
        labels.add("fan_signal_present")
        findings.append("fan_rpm_observation_is_telemetry_only")
    if (measurements["battery"] is not None
            and measurements["battery"] <= battery_low_percent
            and snapshot.battery_charging is not True):
        labels.add("battery_pressure")
        candidates.append(_candidate(snapshot.snapshot_id, "request_operator_review_candidate", ("battery_pressure",), "Battery pressure observed; future governance may ask operator to review."))
    degraded = [label for label in snapshot.service_health_labels if "degraded" in label or "failed" in label or "unhealthy" in label]
    if degraded:
        labels.add("service_degraded")
        candidates.append(_candidate(snapshot.snapshot_id, "inspect_service_health_candidate", ("service_degraded",), "Service degradation label observed; inspect-only candidate."))
    if not labels:
        labels.add("nominal")
    report_id = "hrr_" + hashlib.sha256(json.dumps({
        "snapshot_id": snapshot.snapshot_id,
        "labels": sorted(labels),
        "findings": sorted(findings),
        "threshold_policy": threshold_policy,
    }, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()[:24]
    return HostResourcePressureReport(
        report_id=report_id,
        snapshot_id=snapshot.snapshot_id,
        pressure_labels=tuple(sorted(labels)),
        findings=tuple(sorted(findings)),
        proposal_candidates=tuple(sorted(candidates, key=lambda candidate: candidate.candidate_id)),
        threshold_policy=threshold_policy,
    )



def build_host_resource_telemetry_from_collector_results(
    results: Sequence[Any],
    *,
    snapshot_id: str = "collector-backed-host-resource-telemetry",
) -> HostResourceTelemetrySnapshot:
    """Build read-only resource telemetry from Phase 2 collector results."""

    from sentientos.host_collectors import HostCollectorResult, validate_host_collector_result

    supplied_result_count = len(results)
    collector_results = [result for result in results
        if isinstance(result, HostCollectorResult)]
    malformed_result_present = len(collector_results) != supplied_result_count
    by_id: dict[str, HostCollectorResult] = {}
    ambiguous_collector_ids: set[str] = set()
    for result in collector_results:
        collector_id = str(result.collector_id)
        if collector_id in ambiguous_collector_ids:
            continue
        if collector_id in by_id:
            # A collector identity must designate one telemetry result. Do
            # not silently let input ordering choose which duplicate wins.
            del by_id[collector_id]
            ambiguous_collector_ids.add(collector_id)
            continue
        by_id[collector_id] = result
    unavailable: list[str] = []
    if ambiguous_collector_ids:
        unavailable.append("collector_identity_ambiguous")
    if malformed_result_present:
        unavailable.append("collector_result_malformed")
    service_labels: list[str] = []
    model_labels: list[str] = []
    forbidden_markers: dict[str, bool] = {}
    observed_values = [result.observed_at for result in by_id.values() if result.observed_at]
    observed_at = min(observed_values) if observed_values else None

    # Preserve validation findings and forbidden-effect markers from every
    # supplied record, including duplicates excluded from telemetry selection.
    for result in collector_results:
        if result.status in {"unavailable", "partial", "error"}:
            unavailable.append(result.collector_id)
        for finding in validate_host_collector_result(result).findings:
            unavailable.append(f"collector_validation:{finding}")
        for warning in result.warnings:
            if "sensor_unavailable" in warning:
                unavailable.append(warning)
        for key, value in result.forbidden_markers.items():
            if value:
                forbidden_markers[key] = True

    def _collector_values(collector_id: str) -> dict[str, Any]:
        result = by_id.get(collector_id)
        return dict(result.values) if result is not None else {}

    cpu_values = _collector_values("cpu")
    memory_values = _collector_values("memory")
    disk_values = _collector_values("disk")
    process_values = _collector_values("process")
    gpu_values = _collector_values("nvidia_gpu")
    thermal_values = _collector_values("thermal_sensors")
    fan_values = _collector_values("fan_pwm")
    service_values = _collector_values("service_manager")

    def _percentage(values: Mapping[str, Any], key: str,
            sensor_label: str) -> float | None:
        raw = values.get(key)
        if raw is None:
            return None
        if isinstance(raw, bool) or not isinstance(raw, (int, float)):
            unavailable.append(f"{sensor_label}_malformed")
            return None
        try:
            number = float(raw)
        except OverflowError:
            unavailable.append(f"{sensor_label}_malformed")
            return None
        if not math.isfinite(number) or not 0.0 <= number <= 100.0:
            unavailable.append(f"{sensor_label}_malformed")
            return None
        return number

    def _nonnegative_integer(values: Mapping[str, Any], key: str,
            sensor_label: str) -> int | None:
        raw = values.get(key)
        if raw is None:
            return None
        if type(raw) is not int or raw < 0:
            unavailable.append(f"{sensor_label}_malformed")
            return None
        return raw

    cpu_utilization_percent = _percentage(cpu_values,
        "utilization_percent", "cpu_utilization")
    if cpu_utilization_percent is None and any(key in cpu_values for key in ("load_average_1m", "load_average_5m", "load_average_15m")):
        model_labels.append("cpu_load_average_observed_utilization_unavailable")

    memory_percent_key = ("used_percent" if memory_values.get("used_percent")
        is not None else "utilization_percent")
    ram_utilization_percent = _percentage(memory_values, memory_percent_key,
        "memory_utilization")
    disk_utilization_percent = _percentage(disk_values, "used_percent",
        "disk_utilization")
    disk_free_bytes = _nonnegative_integer(disk_values, "free_bytes",
        "disk_free_bytes")
    process_count = _nonnegative_integer(process_values, "process_count",
        "process_count")

    # NVML reports one sample per device. Use the highest device-wide sample
    # for pressure admission so a busy/near-full accelerator cannot be hidden
    # by averaging it with an idle adapter. These values are not attributed to
    # the inference process and must not be described as per-process usage.
    thermal_zone_temperatures_c: dict[str, float] = {}
    gpu_devices = gpu_values.get("devices")
    gpu_samples: list[float] = []
    vram_samples: list[float] = []
    if isinstance(gpu_devices, (list, tuple)):
        for index, device in enumerate(gpu_devices):
            if not isinstance(device, Mapping):
                unavailable.append(f"nvidia_gpu_device_{index}_malformed")
                continue
            for key, samples in (
                ("gpu_utilization_percent", gpu_samples),
                ("vram_utilization_percent", vram_samples),
            ):
                raw_sample = device.get(key)
                if raw_sample is None:
                    continue
                if isinstance(raw_sample, bool):
                    unavailable.append(f"nvidia_gpu_{key}_malformed")
                    continue
                try:
                    gpu_sample = float(raw_sample)
                except (TypeError, ValueError, OverflowError):
                    unavailable.append(f"nvidia_gpu_{key}_malformed")
                    continue
                if not 0.0 <= gpu_sample <= 100.0:
                    unavailable.append(f"nvidia_gpu_{key}_malformed")
                    continue
                samples.append(gpu_sample)
            # NVML temperature is a real device thermal observation. Preserve
            # its source in the key so it can contribute to the existing
            # inspect-only thermal pressure signal even when the host thermal
            # zone collector is unavailable (common in WSL).
            raw_temperature = device.get("temperature_c")
            if raw_temperature is not None:
                if isinstance(raw_temperature, bool):
                    unavailable.append(f"nvidia_gpu_temperature_c_malformed:{index}")
                else:
                    try:
                        temperature = float(raw_temperature)
                    except (TypeError, ValueError, OverflowError):
                        unavailable.append(f"nvidia_gpu_temperature_c_malformed:{index}")
                    else:
                        if not 0.0 <= temperature <= 150.0:
                            unavailable.append(f"nvidia_gpu_temperature_c_malformed:{index}")
                        else:
                            thermal_zone_temperatures_c[f"nvidia_gpu_{index}"] = temperature
    elif ("nvidia_gpu" in by_id and (gpu_devices is not None
            or gpu_values.get("device_count", 0))):
        unavailable.append("nvidia_gpu_devices_malformed")

    gpu_utilization_percent = max(gpu_samples) if gpu_samples else None
    vram_utilization_percent = max(vram_samples) if vram_samples else None

    thermal_zones = thermal_values.get("zones")
    if thermal_zones is None:
        thermal_zones = ()
    elif not isinstance(thermal_zones, (list, tuple)):
        unavailable.append("thermal_zones_malformed")
        thermal_zones = ()
    for index, zone in enumerate(thermal_zones):
        if not isinstance(zone, Mapping):
            unavailable.append("thermal_zone_malformed")
            continue
        raw_temperature = zone.get("temperature_c")
        if raw_temperature is None:
            continue
        try:
            temperature = float(raw_temperature)
        except (TypeError, ValueError, OverflowError):
            unavailable.append("thermal_temperature_malformed")
            continue
        if (isinstance(raw_temperature, bool) or not math.isfinite(temperature)
                or not 0.0 <= temperature <= 150.0):
            unavailable.append("thermal_temperature_malformed")
            continue
        thermal_zone_temperatures_c[str(zone.get("id") or zone.get("label") or index)] = temperature

    fan_rpm_observations: dict[str, float] = {}
    fan_rows = fan_values.get("fans")
    if fan_rows is None:
        fan_rows = ()
    elif not isinstance(fan_rows, (list, tuple)):
        unavailable.append("fan_inventory_malformed")
        fan_rows = ()
    for index, fan in enumerate(fan_rows):
        if not isinstance(fan, Mapping):
            unavailable.append("fan_observation_malformed")
            continue
        raw_rpm = fan.get("rpm")
        if raw_rpm is None:
            continue
        try:
            rpm = float(raw_rpm)
        except (TypeError, ValueError, OverflowError):
            unavailable.append("fan_rpm_malformed")
            continue
        if isinstance(raw_rpm, bool) or not math.isfinite(rpm) or rpm < 0.0:
            unavailable.append("fan_rpm_malformed")
            continue
        fan_rpm_observations[str(fan.get("id") or index)] = rpm
    if fan_values.get("pwm_signal_observed"):
        model_labels.append("pwm_signal_observed_not_control_authority")

    if service_values:
        service_labels.append(str(service_values.get("service_manager_label") or "service_manager_observed"))
        if not service_values.get("live_services_queried", False):
            unavailable.append("service_health_not_queried")

    return build_host_resource_telemetry_snapshot(
        snapshot_id=snapshot_id,
        cpu_utilization_percent=float(cpu_utilization_percent) if cpu_utilization_percent is not None else None,
        ram_utilization_percent=float(ram_utilization_percent) if ram_utilization_percent is not None else None,
        gpu_utilization_percent=gpu_utilization_percent,
        vram_utilization_percent=vram_utilization_percent,
        disk_utilization_percent=float(disk_utilization_percent) if disk_utilization_percent is not None else None,
        disk_free_bytes=int(disk_free_bytes) if disk_free_bytes is not None else None,
        process_count=int(process_count) if process_count is not None else None,
        thermal_zone_temperatures_c=thermal_zone_temperatures_c,
        fan_rpm_observations=fan_rpm_observations,
        model_runtime_pressure_labels=tuple(sorted(set(model_labels))),
        service_health_labels=tuple(sorted(set(service_labels))),
        unavailable_sensor_labels=tuple(sorted(set(unavailable))),
        observed_at=observed_at,
        forbidden_markers=forbidden_markers,
    )


def evaluate_current_host_resource_pressure(
    results: Sequence[Any] | None = None,
    *,
    snapshot_id: str = "collector-backed-host-resource-telemetry",
    thermal_pressure_c: float = 85.0,
) -> tuple[HostResourceTelemetrySnapshot, HostResourcePressureReport]:
    """Collect or consume read-only telemetry and evaluate proposal-only pressure."""

    if results is None:
        from sentientos.host_collectors import collect_basic_host_observations

        results = collect_basic_host_observations()
    snapshot = build_host_resource_telemetry_from_collector_results(results, snapshot_id=snapshot_id)
    return snapshot, evaluate_host_resource_pressure(snapshot, thermal_pressure_c=thermal_pressure_c)


def _canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, default=str)


def host_resource_report_digest(report: HostResourcePressureReport) -> str:
    return hashlib.sha256(_canonical_json(report.to_dict()).encode("utf-8")).hexdigest()


def summarize_host_resource_pressure(report: HostResourcePressureReport) -> dict[str, Any]:
    return {
        "report_id": report.report_id,
        "snapshot_id": report.snapshot_id,
        "pressure_labels": report.pressure_labels,
        "threshold_policy": dict(report.threshold_policy),
        "finding_count": len(report.findings),
        "proposal_candidate_count": len(report.proposal_candidates),
        "candidate_kinds": tuple(sorted(candidate.kind for candidate in report.proposal_candidates)),
        "metadata_only": report.metadata_only,
        "observe_model_propose_only": report.observe_model_propose_only,
        "no_host_actuation": report.no_host_actuation,
        "no_fan_pwm_writes": report.no_fan_pwm_writes,
        "no_process_kill_restart_install": report.no_process_kill_restart_install,
        "no_provider_network_prompt_authority": report.no_provider_network_prompt_authority,
        "digest": host_resource_report_digest(report),
    }


def validate_host_resource_pressure_report(
    report: HostResourcePressureReport,
    snapshot: HostResourceTelemetrySnapshot,
    *,
    min_temperature_c: float = -100.0,
    max_temperature_c: float = 150.0,
) -> HostResourceGovernorValidationResult:
    findings: list[str] = []

    def finite_number(value: Any) -> float | None:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        try:
            number = float(value)
        except OverflowError:
            return None
        return number if math.isfinite(number) else None

    if not snapshot.snapshot_id:
        findings.append("missing_snapshot_id")
    if report.snapshot_id != snapshot.snapshot_id:
        findings.append("report_snapshot_mismatch")
    expected_threshold_fields = {
        "schema_version", "cpu_pressure_percent", "ram_pressure_percent",
        "gpu_pressure_percent", "vram_pressure_percent",
        "disk_pressure_percent", "thermal_pressure_c", "battery_low_percent",
        "network_pressure_bytes_per_second",
    }
    if (not isinstance(report.threshold_policy, Mapping)
            or set(report.threshold_policy) != expected_threshold_fields
            or report.threshold_policy.get("schema_version") !=
                "sentientos.host_resource_pressure_threshold_policy:v1"):
        findings.append("threshold_policy_shape_invalid")
    else:
        threshold_arguments = {key: value for key, value in
            report.threshold_policy.items() if key != "schema_version"}
        try:
            expected_report = evaluate_host_resource_pressure(
                snapshot, **threshold_arguments)
            if report != expected_report:
                findings.append("pressure_report_not_derived_from_threshold_policy")
        except (AttributeError, TypeError, ValueError, OverflowError):
            findings.append("threshold_policy_values_invalid")
    percentage_fields = {
        "cpu_utilization_percent": snapshot.cpu_utilization_percent,
        "ram_utilization_percent": snapshot.ram_utilization_percent,
        "gpu_utilization_percent": snapshot.gpu_utilization_percent,
        "vram_utilization_percent": snapshot.vram_utilization_percent,
        "disk_utilization_percent": snapshot.disk_utilization_percent,
        "battery_percent": snapshot.battery_percent,
    }
    for name, value in percentage_fields.items():
        if value is not None:
            number = finite_number(value)
            if number is None:
                findings.append(f"{name}:invalid_numeric_value")
            elif not 0 <= number <= 100:
                findings.append(f"{name}:percent_out_of_range")
    integer_fields = {
        "disk_free_bytes": snapshot.disk_free_bytes,
        "process_count": snapshot.process_count,
    }
    for name, value in integer_fields.items():
        if value is not None:
            if type(value) is not int:
                findings.append(f"{name}:invalid_integer_value")
            elif value < 0:
                findings.append(f"{name}:negative_value")
    for name, value in {
        "network_rx_bytes_per_second": snapshot.network_rx_bytes_per_second,
        "network_tx_bytes_per_second": snapshot.network_tx_bytes_per_second,
    }.items():
        if value is not None:
            number = finite_number(value)
            if number is None:
                findings.append(f"{name}:invalid_numeric_value")
            elif number < 0:
                findings.append(f"{name}:negative_value")
    minimum_temperature = finite_number(min_temperature_c)
    maximum_temperature = finite_number(max_temperature_c)
    if (minimum_temperature is None or maximum_temperature is None
            or minimum_temperature > maximum_temperature):
        findings.append("temperature_bounds_invalid")
    if isinstance(snapshot.thermal_zone_temperatures_c, Mapping):
        for zone, temp in snapshot.thermal_zone_temperatures_c.items():
            number = finite_number(temp)
            if number is None:
                findings.append(f"thermal_zone:{zone}:invalid_numeric_value")
            elif (minimum_temperature is not None and maximum_temperature is not None
                    and (number < minimum_temperature or number > maximum_temperature)):
                findings.append(f"thermal_zone:{zone}:temperature_out_of_range")
    else:
        findings.append("thermal_zones_invalid_mapping")
    if isinstance(snapshot.fan_rpm_observations, Mapping):
        for label, rpm in snapshot.fan_rpm_observations.items():
            number = finite_number(rpm)
            if number is None:
                findings.append(f"fan_rpm:{label}:invalid_numeric_value")
            elif number < 0:
                findings.append(f"fan_rpm:{label}:negative_value")
    else:
        findings.append("fan_observations_invalid_mapping")
    if isinstance(snapshot.forbidden_markers, Mapping):
        for key, value in snapshot.forbidden_markers.items():
            if key in FORBIDDEN_MARKER_KEYS and bool(value):
                findings.append(f"forbidden_marker:{key}")
    else:
        findings.append("forbidden_markers_invalid_mapping")
    for label in report.pressure_labels:
        if label not in PRESSURE_LABELS:
            findings.append(f"unknown_pressure_label:{label}")
    if not report.metadata_only:
        findings.append("report_not_metadata_only")
    if not report.observe_model_propose_only or not report.no_host_actuation or not report.no_fan_pwm_writes or not report.no_process_kill_restart_install or not report.no_provider_network_prompt_authority:
        findings.append("report_claims_forbidden_authority")
    for candidate in report.proposal_candidates:
        prefix = f"candidate:{candidate.candidate_id or '<missing>'}"
        if not candidate.candidate_id:
            findings.append(prefix + ":missing_id")
        if candidate.kind not in CANDIDATE_KINDS:
            findings.append(prefix + ":unknown_kind")
        required = (
            candidate.proposal_only,
            candidate.does_not_execute,
            candidate.does_not_mutate_host,
            candidate.requires_privilege_broker_for_future_action,
            candidate.requires_control_plane_admission_for_future_action,
            candidate.requires_operator_or_policy_approval_for_future_action,
            candidate.requires_audit_receipt_for_future_action,
            candidate.requires_rollback_receipt_for_future_action,
        )
        if not all(required):
            findings.append(prefix + ":candidate_claims_execution_or_missing_future_gate")
    return HostResourceGovernorValidationResult(ok=not findings, findings=tuple(findings))


def evaluate_host_resource_policy_from_telemetry(
    snapshot: HostResourceTelemetrySnapshot,
    *,
    host_id: str | None = None,
    node_id: str | None = None,
    thermal_pressure_c: float = 85.0,
) -> tuple[Any, tuple[Any, ...]]:
    """Evaluate Phase 3 policy receipts from supplied read-only telemetry.

    The returned decision and receipts are proposal-only metadata. This helper
    does not authorize or fulfill host action.
    """

    from sentientos.host_resource_policy import build_host_resource_proposal_receipts, evaluate_host_resource_policy

    report = evaluate_host_resource_pressure(snapshot, thermal_pressure_c=thermal_pressure_c)
    decision = evaluate_host_resource_policy(report, host_id=host_id, node_id=node_id)
    return decision, build_host_resource_proposal_receipts(decision)
