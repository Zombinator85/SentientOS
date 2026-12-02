"""Metadata-only identity and evidence contract for cognitive compute runs.

This module only validates and binds records supplied by other owners. It does
not inspect the host, invoke a runtime, execute a benchmark, or authorize a
backend or model change.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any, Mapping

SCHEMA = "sentientos.local_cognitive_compute_manifest:v1"
MAX_MANIFEST_BYTES = 2_097_152
MAX_SOURCE_REFERENCES = 64
MAX_KERNEL_ARTIFACTS = 128
MAX_JSON_DEPTH = 64
MAX_JSON_CONTAINER_ITEMS = 4096
MAX_JSON_NODES = 100_000
MAX_INTEGER_BITS = 4096
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

IDENTITY_FIELDS = frozenset({
    "model_id", "artifact_sha256", "artifact_size_bytes", "quantization",
    "runtime_id", "runtime_build_digest", "backend_id",
    "kernel_artifact_digests", "hardware_identity", "driver_version",
    "vendor_runtime_and_library_versions",
    "compiler_and_build_recipe_digest", "operating_system",
    "benchmark_fixture_digest",
})
RUNTIME_BUILD_FIELDS = frozenset({
    "schema", "runtime_id", "runtime_version", "runtime_source", "interpreter",
    "package_artifacts", "native_binary_artifacts", "backend", "compiler",
    "linked_vendor_libraries", "driver_runtime_stack",
})
CONFIGURATION_FIELDS = frozenset({
    "context_length", "prompt_tokens", "generated_tokens", "batch_size",
    "concurrency", "n_gpu_layers_or_offload_plan", "warmup_policy",
    "sampling_configuration", "power_mode",
})
MEASUREMENT_FIELDS = frozenset({
    "end_to_end_latency", "time_to_first_token", "inter_token_latency",
    "tokens_per_second", "throughput", "peak_vram", "peak_host_ram",
    "memory_bandwidth_pressure", "power_and_thermal_evidence",
    "crashes_faults_and_retries", "correctness_equivalence_result",
})
REQUIRED_MEASURED_FIELDS = frozenset({
    "end_to_end_latency", "time_to_first_token", "inter_token_latency",
    "tokens_per_second", "throughput", "peak_host_ram",
    "crashes_faults_and_retries", "correctness_equivalence_result",
})
LINEAGE_KINDS = frozenset({
    "model_identity", "model_artifact", "activation_receipt",
    "serving_session", "runtime_provisioning", "runtime_build",
    "backend_build", "hardware_observation", "benchmark_fixture",
})
MEASUREMENT_FIELDS_SCHEMA = frozenset({
    "status", "unit", "summary", "evidence_ref", "unavailable_reason",
})
MEASUREMENT_UNITS = {
    "end_to_end_latency": frozenset({"seconds", "milliseconds", "microseconds"}),
    "time_to_first_token": frozenset({"seconds", "milliseconds", "microseconds"}),
    "inter_token_latency": frozenset({"seconds", "milliseconds", "microseconds"}),
    "tokens_per_second": frozenset({"tokens_per_second"}),
    "throughput": frozenset({"requests_per_second", "tokens_per_second"}),
    "peak_vram": frozenset({"bytes"}),
    "peak_host_ram": frozenset({"bytes"}),
    "memory_bandwidth_pressure": frozenset({"bytes_per_second", "percent"}),
    "power_and_thermal_evidence": frozenset({"si_power_temperature"}),
    "crashes_faults_and_retries": frozenset({"count"}),
    "correctness_equivalence_result": frozenset({"classification"}),
}
MEASUREMENT_REF_FIELDS = frozenset({"reference_id", "reference_digest"})
LINEAGE_FIELDS = frozenset({"kind", "reference_id", "reference_digest", "source_owner"})
AUTHORITY = {
    "inference": False,
    "resource_allocation": False,
    "backend_selection": False,
    "adoption": False,
    "execution": False,
}


class ComputeManifestError(ValueError):
    """A supplied metadata record does not satisfy the closed manifest contract."""


def _validate_json_value(value: object, *, depth: int,
        remaining_nodes: list[int]) -> None:
    remaining_nodes[0] -= 1
    if remaining_nodes[0] < 0:
        raise ComputeManifestError("manifest_json_node_bound_exceeded")
    if depth > MAX_JSON_DEPTH:
        raise ComputeManifestError("manifest_json_depth_exceeded")
    if value is None or type(value) is bool:
        return
    if type(value) is str:
        if len(value) > MAX_MANIFEST_BYTES:
            raise ComputeManifestError("manifest_string_size_exceeded")
        return
    if type(value) is int:
        if value.bit_length() > MAX_INTEGER_BITS:
            raise ComputeManifestError("manifest_integer_size_exceeded")
        return
    if type(value) is float:
        if not math.isfinite(value):
            raise ComputeManifestError("manifest_non_finite_number")
        return
    if isinstance(value, Mapping):
        if len(value) > MAX_JSON_CONTAINER_ITEMS:
            raise ComputeManifestError("manifest_object_item_bound_exceeded")
        for key, item in value.items():
            if type(key) is not str:
                raise ComputeManifestError("manifest_object_key_not_string")
            _validate_json_value(item, depth=depth + 1,
                remaining_nodes=remaining_nodes)
        return
    if isinstance(value, (list, tuple)):
        if len(value) > MAX_JSON_CONTAINER_ITEMS:
            raise ComputeManifestError("manifest_array_item_bound_exceeded")
        for item in value:
            _validate_json_value(item, depth=depth + 1,
                remaining_nodes=remaining_nodes)
        return
    raise ComputeManifestError("manifest_value_not_json")


def _canonical(value: object) -> bytes:
    _validate_json_value(value, depth=0, remaining_nodes=[MAX_JSON_NODES])
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"),
            ensure_ascii=True, allow_nan=False).encode("ascii")
    except (TypeError, ValueError, UnicodeError, OverflowError) as exc:
        raise ComputeManifestError("manifest_not_canonical_json") from exc


def _digest(value: object) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def runtime_build_identity_digest(value: Mapping[str, Any]) -> str:
    """Return the content digest to place in the runtime build identity axis."""
    if not isinstance(value, Mapping):
        raise ComputeManifestError("runtime_build_identity_invalid")
    return _digest(dict(value))


def _sha256(value: object, field: str) -> str:
    if not isinstance(value, str) or SHA256_RE.fullmatch(value) is None:
        raise ComputeManifestError(f"{field}_invalid_sha256")
    return value


def _text(value: object, field: str, *, maximum: int = 256) -> str:
    if (not isinstance(value, str) or not value or value != value.strip()
            or len(value) > maximum or any(ord(char) < 32 for char in value)):
        raise ComputeManifestError(f"{field}_invalid_text")
    return value


def _nonnegative_int(value: object, field: str, *, positive: bool = False) -> int:
    if type(value) is not int or value < (1 if positive else 0):
        raise ComputeManifestError(f"{field}_invalid_integer")
    return value


def _json_mapping(value: object, field: str) -> dict[str, Any]:
    if not isinstance(value, Mapping) or any(not isinstance(key, str) for key in value):
        raise ComputeManifestError(f"{field}_invalid_mapping")
    result = dict(value)
    try:
        return json.loads(_canonical(result))
    except (TypeError, ValueError, UnicodeError, OverflowError) as exc:
        raise ComputeManifestError(f"{field}_not_json") from exc


def _validate_runtime_build(value: object, identity: Mapping[str, Any]) -> dict[str, Any]:
    runtime = _json_mapping(value, "runtime_build_identity")
    if set(runtime) != RUNTIME_BUILD_FIELDS:
        raise ComputeManifestError("runtime_build_identity_fields_mismatch")
    if runtime["schema"] != "sentientos.cognitive_runtime_build_identity:v1":
        raise ComputeManifestError("runtime_build_identity_schema_invalid")
    for field in ("runtime_id", "runtime_version"):
        _text(runtime[field], f"runtime_build_{field}")
    source = _json_mapping(runtime["runtime_source"], "runtime_source")
    if set(source) != {"project", "source_revision", "source_digest"}:
        raise ComputeManifestError("runtime_source_fields_mismatch")
    _text(source["project"], "runtime_source_project")
    _text(source["source_revision"], "runtime_source_revision")
    _sha256(source["source_digest"], "runtime_source")
    interpreter = _json_mapping(runtime["interpreter"], "runtime_interpreter")
    if set(interpreter) != {"implementation", "version", "executable_sha256"}:
        raise ComputeManifestError("runtime_interpreter_fields_mismatch")
    for field in ("implementation", "version"):
        _text(interpreter[field], f"runtime_interpreter_{field}")
    _sha256(interpreter["executable_sha256"], "runtime_interpreter_executable")
    packages = runtime["package_artifacts"]
    if not isinstance(packages, (list, tuple)) or not 1 <= len(packages) <= 64:
        raise ComputeManifestError("runtime_package_artifacts_invalid")
    package_names: set[str] = set()
    for item in packages:
        package = _json_mapping(item, "runtime_package_artifact")
        if set(package) != {"name", "version", "artifact_sha256"}:
            raise ComputeManifestError("runtime_package_artifact_fields_mismatch")
        name = _text(package["name"], "runtime_package_name")
        _text(package["version"], "runtime_package_version")
        _sha256(package["artifact_sha256"], "runtime_package_artifact")
        if name in package_names:
            raise ComputeManifestError("runtime_package_name_duplicate")
        package_names.add(name)
    native_binaries = runtime["native_binary_artifacts"]
    if not isinstance(native_binaries, (list, tuple)) or len(native_binaries) > 128:
        raise ComputeManifestError("runtime_native_binary_artifacts_invalid")
    native_names: set[str] = set()
    for item in native_binaries:
        binary = _json_mapping(item, "runtime_native_binary_artifact")
        if set(binary) != {"name", "artifact_sha256"}:
            raise ComputeManifestError("runtime_native_binary_fields_mismatch")
        name = _text(binary["name"], "runtime_native_binary_name")
        _sha256(binary["artifact_sha256"], "runtime_native_binary_artifact")
        if name in native_names:
            raise ComputeManifestError("runtime_native_binary_duplicate")
        native_names.add(name)
    backend = _json_mapping(runtime["backend"], "runtime_backend")
    if set(backend) != {"backend_id", "family", "version", "artifact_digests"}:
        raise ComputeManifestError("runtime_backend_fields_mismatch")
    for field in ("backend_id", "family", "version"):
        _text(backend[field], f"runtime_backend_{field}")
    if backend["family"] not in {"cpu", "cuda", "rocm", "metal"}:
        raise ComputeManifestError("runtime_backend_family_invalid")
    backend_artifacts = backend["artifact_digests"]
    if (not isinstance(backend_artifacts, (list, tuple))
            or len(backend_artifacts) > 64
            or any(not isinstance(item, str) or SHA256_RE.fullmatch(item) is None
                for item in backend_artifacts)
            or len(set(backend_artifacts)) != len(backend_artifacts)):
        raise ComputeManifestError("runtime_backend_artifacts_invalid")
    compiler = _json_mapping(runtime["compiler"], "runtime_compiler")
    if set(compiler) != {"name", "version", "build_recipe_digest"}:
        raise ComputeManifestError("runtime_compiler_fields_mismatch")
    _text(compiler["name"], "runtime_compiler_name")
    _text(compiler["version"], "runtime_compiler_version")
    _sha256(compiler["build_recipe_digest"], "compiler_build_recipe")
    libraries = runtime["linked_vendor_libraries"]
    if not isinstance(libraries, (list, tuple)) or len(libraries) > 128:
        raise ComputeManifestError("linked_vendor_libraries_invalid")
    library_names: set[str] = set()
    for item in libraries:
        library = _json_mapping(item, "linked_vendor_library")
        if set(library) != {"name", "vendor", "version", "artifact_sha256"}:
            raise ComputeManifestError("linked_vendor_library_fields_mismatch")
        name = _text(library["name"], "linked_vendor_library_name")
        _text(library["vendor"], "linked_vendor_library_vendor")
        _text(library["version"], "linked_vendor_library_version")
        _sha256(library["artifact_sha256"], "linked_vendor_library_artifact")
        if name in library_names:
            raise ComputeManifestError("linked_vendor_library_duplicate")
        library_names.add(name)
    driver = _json_mapping(runtime["driver_runtime_stack"], "driver_runtime_stack")
    if set(driver) != {"operating_system", "driver_version",
            "vendor_runtime_and_library_versions"}:
        raise ComputeManifestError("driver_runtime_stack_fields_mismatch")
    _text(driver["operating_system"], "operating_system")
    _text(driver["driver_version"], "driver_version")
    versions = _json_mapping(driver["vendor_runtime_and_library_versions"],
        "vendor_runtime_and_library_versions")
    if len(versions) > 128:
        raise ComputeManifestError("vendor_runtime_library_count_bound_exceeded")
    for name, version in versions.items():
        _text(name, "vendor_runtime_library_name")
        _text(version, "vendor_runtime_library_version")
    if any(versions.get(library["name"]) != library["version"]
            for library in libraries):
        raise ComputeManifestError(
            "linked_vendor_library_version_cross_binding_mismatch")
    cross_bindings = {
        "runtime_id": runtime["runtime_id"],
        "backend_id": backend["backend_id"],
        "driver_version": driver["driver_version"],
        "operating_system": driver["operating_system"],
        "vendor_runtime_and_library_versions": versions,
        "compiler_and_build_recipe_digest": compiler["build_recipe_digest"],
    }
    if any(identity.get(field) != expected for field, expected in cross_bindings.items()):
        raise ComputeManifestError("runtime_build_identity_cross_binding_mismatch")
    if identity.get("runtime_build_digest") != _digest(runtime):
        raise ComputeManifestError("runtime_build_digest_mismatch")
    return runtime


def _validate_identity(value: object) -> dict[str, Any]:
    identity = _json_mapping(value, "identity")
    if set(identity) != IDENTITY_FIELDS:
        raise ComputeManifestError("identity_fields_mismatch")
    for field in ("model_id", "quantization", "runtime_id", "backend_id",
            "driver_version", "operating_system"):
        _text(identity[field], f"identity_{field}")
    _sha256(identity["artifact_sha256"], "artifact")
    _sha256(identity["runtime_build_digest"], "runtime_build")
    _sha256(identity["compiler_and_build_recipe_digest"], "compiler_build_recipe")
    _sha256(identity["benchmark_fixture_digest"], "benchmark_fixture")
    _nonnegative_int(identity["artifact_size_bytes"], "artifact_size_bytes", positive=True)
    kernels = identity["kernel_artifact_digests"]
    if (not isinstance(kernels, (list, tuple)) or len(kernels) > MAX_KERNEL_ARTIFACTS
            or any(not isinstance(item, str) or SHA256_RE.fullmatch(item) is None
                for item in kernels)
            or len(set(kernels)) != len(kernels)):
        raise ComputeManifestError("kernel_artifact_digests_invalid")
    hardware = _json_mapping(identity["hardware_identity"], "hardware_identity")
    if set(hardware) != {"schema", "identity_digest", "observation_reference"}:
        raise ComputeManifestError("hardware_identity_fields_mismatch")
    if hardware["schema"] != "sentientos.cognitive_compute_hardware_identity:v1":
        raise ComputeManifestError("hardware_identity_schema_invalid")
    _sha256(hardware["identity_digest"], "hardware_identity")
    _validate_reference(hardware["observation_reference"], "hardware_observation")
    libraries = _json_mapping(identity["vendor_runtime_and_library_versions"],
        "vendor_runtime_and_library_versions")
    if len(libraries) > 128:
        raise ComputeManifestError("vendor_library_count_bound_exceeded")
    for name, version in libraries.items():
        _text(name, "vendor_library_name")
        _text(version, "vendor_library_version")
    return identity


def _validate_configuration(value: object) -> dict[str, Any]:
    configuration = _json_mapping(value, "configuration")
    if set(configuration) != CONFIGURATION_FIELDS:
        raise ComputeManifestError("configuration_fields_mismatch")
    for field in ("context_length", "batch_size", "concurrency"):
        _nonnegative_int(configuration[field], field, positive=True)
    _nonnegative_int(configuration["prompt_tokens"], "prompt_tokens", positive=True)
    _nonnegative_int(configuration["generated_tokens"], "generated_tokens", positive=True)
    if (configuration["prompt_tokens"] + configuration["generated_tokens"]
            > configuration["context_length"]):
        raise ComputeManifestError("configuration_tokens_exceed_context_length")
    offload = configuration["n_gpu_layers_or_offload_plan"]
    if type(offload) is int:
        if offload < 0:
            raise ComputeManifestError("offload_plan_invalid")
    elif not isinstance(offload, Mapping):
        raise ComputeManifestError("offload_plan_invalid")
    _json_mapping(configuration["warmup_policy"], "warmup_policy")
    _json_mapping(configuration["sampling_configuration"], "sampling_configuration")
    if not configuration["warmup_policy"] or not configuration["sampling_configuration"]:
        raise ComputeManifestError("configuration_policy_details_missing")
    _text(configuration["power_mode"], "power_mode")
    return configuration


def _validate_reference(value: object, expected_kind: str | None = None) -> dict[str, str]:
    reference = _json_mapping(value, "reference")
    if set(reference) != MEASUREMENT_REF_FIELDS | {"kind", "source_owner"}:
        raise ComputeManifestError("reference_fields_mismatch")
    if expected_kind is not None and reference["kind"] != expected_kind:
        raise ComputeManifestError("reference_kind_mismatch")
    _text(reference["kind"], "reference_kind")
    _text(reference["reference_id"], "reference_id")
    _sha256(reference["reference_digest"], "reference_digest")
    _text(reference["source_owner"], "reference_source_owner")
    return {key: reference[key] for key in reference}


def _validate_lineage(value: object, identity: Mapping[str, Any],
        runtime_build: Mapping[str, Any]) -> list[dict[str, str]]:
    if not isinstance(value, (list, tuple)) or not 1 <= len(value) <= MAX_SOURCE_REFERENCES:
        raise ComputeManifestError("lineage_reference_count_invalid")
    result: list[dict[str, str]] = []
    seen: set[str] = set()
    seen_ids: set[str] = set()
    by_kind: dict[str, dict[str, str]] = {}
    for item in value:
        reference = _json_mapping(item, "lineage_reference")
        if set(reference) != LINEAGE_FIELDS:
            raise ComputeManifestError("lineage_reference_fields_mismatch")
        kind = _text(reference["kind"], "lineage_kind")
        reference_id = _text(reference["reference_id"], "lineage_reference_id")
        if (kind not in LINEAGE_KINDS or kind in seen
                or reference_id in seen_ids):
            raise ComputeManifestError("lineage_kind_invalid_or_duplicate")
        normalized = _validate_reference({
            **reference,
            "kind": kind,
        }, kind)
        seen.add(kind)
        seen_ids.add(reference_id)
        by_kind[kind] = normalized
        result.append(normalized)
    if not LINEAGE_KINDS <= seen:
        raise ComputeManifestError("lineage_reference_missing")
    cross_bindings = {
        "model_artifact": identity["artifact_sha256"],
        "runtime_build": identity["runtime_build_digest"],
        "backend_build": _digest(runtime_build["backend"]),
        "benchmark_fixture": identity["benchmark_fixture_digest"],
    }
    for kind, expected in cross_bindings.items():
        if by_kind[kind]["reference_digest"] != expected:
            raise ComputeManifestError(f"lineage_{kind}_digest_mismatch")
    if by_kind["model_identity"]["reference_id"] != identity["model_id"]:
        raise ComputeManifestError("lineage_model_identity_mismatch")
    hardware_ref = identity["hardware_identity"]["observation_reference"]
    if (by_kind["hardware_observation"]["reference_id"] != hardware_ref["reference_id"]
            or by_kind["hardware_observation"]["reference_digest"] !=
                hardware_ref["reference_digest"]):
        raise ComputeManifestError("lineage_hardware_observation_mismatch")
    return sorted(result, key=lambda item: item["kind"])


def derive_local_model_lineage_references(
    *,
    current_activation: Mapping[str, Any],
    serving_receipt: Mapping[str, Any],
    runtime_provisioning_plan: Mapping[str, Any],
    identity: Mapping[str, Any],
    runtime_build_identity: Mapping[str, Any],
    benchmark_fixture_reference: Mapping[str, Any],
) -> list[dict[str, str]]:
    """Derive cross-bound source references from supplied owner records.

    This checks record self-consistency and joins their identities. It does not
    authenticate who produced the records or read them from owner custody.
    """
    normalized_identity = _validate_identity(identity)
    runtime = _validate_runtime_build(runtime_build_identity, normalized_identity)
    activation = _json_mapping(current_activation, "current_activation")
    if (activation.get("status") != "current_local_model_activation_verified"
            or activation.get("model_loaded") is not False
            or activation.get("serving_started") is not False
            or activation.get("inference_performed") is not False):
        raise ComputeManifestError("current_activation_not_verified_or_inert")
    active_state = _json_mapping(activation.get("active_state"), "active_activation_state")
    activation_receipt = _json_mapping(activation.get("activation_receipt"),
        "activation_receipt")
    if (activation_receipt.get("schema_version") !=
            "sentientos.local_model_activation_receipt:v1"
            or activation_receipt.get("status") != "activation_state_transition_committed"
            or activation_receipt.get("model_loaded") is not False
            or activation_receipt.get("serving_started") is not False
            or activation_receipt.get("inference_performed") is not False):
        raise ComputeManifestError("activation_receipt_invalid")
    activation_digest = activation_receipt.get("receipt_semantic_digest")
    activation_id = activation_receipt.get("receipt_id")
    if (not isinstance(activation_digest, str)
            or activation_digest != _digest({key: value for key, value in
                activation_receipt.items() if key != "receipt_semantic_digest"})
            or not isinstance(activation_id, str)
            or activation_id != "activation-receipt-" + _digest({key: value
                for key, value in activation_receipt.items()
                if key not in {"receipt_id", "receipt_semantic_digest"}})[:24]
            or active_state.get("state_semantic_digest") !=
                activation_receipt.get("resulting_state_digest")):
        raise ComputeManifestError("activation_receipt_digest_or_state_mismatch")
    state_body = {key: value for key, value in active_state.items()
        if key not in {"state_semantic_digest", "activation_intent_id",
            "activation_intent_semantic_digest"}}
    if active_state.get("state_semantic_digest") != _digest(state_body):
        raise ComputeManifestError("activation_state_digest_mismatch")
    for field in ("model_id", "artifact_id", "artifact_sha256",
            "artifact_size_bytes", "route_id", "runtime_id"):
        if active_state.get(field) != activation_receipt.get(field):
            raise ComputeManifestError(f"activation_{field}_mismatch")
    if (activation_receipt.get("model_id") != normalized_identity["model_id"]
            or activation_receipt.get("artifact_sha256") != normalized_identity["artifact_sha256"]
            or activation_receipt.get("artifact_size_bytes") !=
                normalized_identity["artifact_size_bytes"]
            or activation_receipt.get("runtime_id") != normalized_identity["runtime_id"]):
        raise ComputeManifestError("activation_compute_identity_mismatch")
    model_identity = _json_mapping(activation.get("commissioning_active_model_identity"),
        "commissioning_model_identity")
    if (model_identity.get("model_content_sha256") !=
            normalized_identity["artifact_sha256"]
            or model_identity.get("artifact_size_bytes") !=
                normalized_identity["artifact_size_bytes"]):
        raise ComputeManifestError("commissioning_model_identity_artifact_mismatch")

    serving = _json_mapping(serving_receipt, "serving_receipt")
    if (serving.get("schema_version") != "sentientos.local_model_serving_session_receipt:v1"
            or serving.get("status") not in {"production_current", "serving_session_bound"}
            or serving.get("model_loaded") is not True
            or serving.get("serving_session_bound") is not True
            or serving.get("inference_performed") is not False
            or serving.get("local_model_inference_authority_granted") is not False
            or serving.get("adjacent_authority_granted") is not False):
        raise ComputeManifestError("serving_receipt_not_inert_and_bound")
    serving_digest = serving.get("receipt_semantic_digest")
    serving_id = serving.get("receipt_id")
    if (not isinstance(serving_digest, str)
            or serving_digest != _digest({key: value for key, value in
                serving.items() if key != "receipt_semantic_digest"})
            or not isinstance(serving_id, str)
            or serving_id != "serving-receipt-" + _digest({key: value
                for key, value in serving.items()
                if key not in {"receipt_id", "receipt_semantic_digest"}})[:24]):
        raise ComputeManifestError("serving_receipt_digest_mismatch")
    binding = _json_mapping(serving.get("binding"), "serving_binding")
    if (serving.get("session_id") != "serving-session-" + _digest(binding)[:24]
            or binding.get("activation_state_semantic_digest") !=
                active_state.get("state_semantic_digest")
            or binding.get("installation_identity") !=
                active_state.get("installation_identity")
            or binding.get("activation_receipt_id") != activation_id
            or binding.get("activation_receipt_semantic_digest") != activation_digest):
        raise ComputeManifestError("serving_activation_lineage_mismatch")
    for field in ("model_id", "artifact_id", "artifact_sha256", "artifact_size_bytes", "runtime_id"):
        if binding.get(field) != activation_receipt.get(field):
            raise ComputeManifestError(f"serving_{field}_mismatch")

    plan = _json_mapping(runtime_provisioning_plan, "runtime_provisioning_plan")
    plan_digest = plan.get("provisioning_plan_digest")
    if (plan.get("status") != "selected" or not isinstance(plan_digest, str)
            or plan_digest != _digest({key: value for key, value in
                plan.items() if key != "provisioning_plan_digest"})):
        raise ComputeManifestError("runtime_provisioning_plan_unverified")
    backend = runtime["backend"]
    package_match = any(
        package.get("name") == plan.get("package_name")
        and package.get("version") == plan.get("package_version")
        and package.get("artifact_sha256") == plan.get("artifact_sha256")
        for package in runtime["package_artifacts"]
    )
    if (plan.get("runtime_id") != normalized_identity["runtime_id"]
            or plan.get("runtime_id") != runtime["runtime_id"]
            or plan.get("backend_family") != backend["family"]
            or plan.get("selected_model_id") != activation_receipt.get("model_id")
            or plan.get("selected_model_artifact_sha256") !=
                activation_receipt.get("artifact_sha256")
            or plan.get("selected_route_id") != activation_receipt.get("route_id")
            or not package_match):
        raise ComputeManifestError("runtime_provisioning_lineage_mismatch")

    fixture = _validate_reference(benchmark_fixture_reference, "benchmark_fixture")
    if fixture["reference_digest"] != normalized_identity["benchmark_fixture_digest"]:
        raise ComputeManifestError("benchmark_fixture_reference_mismatch")
    hardware_ref = _validate_reference(
        normalized_identity["hardware_identity"]["observation_reference"],
        "hardware_observation")
    references = [
        {"kind": "model_identity", "reference_id": activation_receipt["model_id"],
            "reference_digest": _digest(model_identity),
            "source_owner": "sentientos.local_model_production_activation"},
        {"kind": "model_artifact", "reference_id": activation_receipt["artifact_id"],
            "reference_digest": activation_receipt["artifact_sha256"],
            "source_owner": "sentientos.local_model_production_activation"},
        {"kind": "activation_receipt", "reference_id": activation_id,
            "reference_digest": activation_digest,
            "source_owner": "sentientos.local_model_production_activation"},
        {"kind": "serving_session", "reference_id": serving["session_id"],
            "reference_digest": serving_digest,
            "source_owner": "sentientos.local_model_production_serving"},
        {"kind": "runtime_provisioning",
            "reference_id": f"runtime-provisioning:{plan_digest[:24]}",
            "reference_digest": plan_digest,
            "source_owner": "sentientos.local_runtime_provisioning"},
        {"kind": "runtime_build",
            "reference_id": f"runtime-build:{runtime['runtime_id']}",
            "reference_digest": normalized_identity["runtime_build_digest"],
            "source_owner": "sentientos.local_cognitive_compute_manifest"},
        {"kind": "backend_build",
            "reference_id": f"backend-build:{backend['backend_id']}",
            "reference_digest": _digest(backend),
            "source_owner": "sentientos.local_cognitive_compute_manifest"},
        {"kind": "hardware_observation", **hardware_ref},
        {"kind": "benchmark_fixture", **fixture},
    ]
    return _validate_lineage(references, normalized_identity, runtime)


def _validate_measurements(value: object, *, backend_family: str) -> dict[str, dict[str, Any]]:
    measurements = _json_mapping(value, "measurements")
    if set(measurements) != MEASUREMENT_FIELDS:
        raise ComputeManifestError("measurement_fields_mismatch")
    normalized: dict[str, dict[str, Any]] = {}
    for name, raw in measurements.items():
        item = _json_mapping(raw, f"measurement_{name}")
        if set(item) != MEASUREMENT_FIELDS_SCHEMA:
            raise ComputeManifestError(f"measurement_{name}_fields_mismatch")
        status = item["status"]
        if status == "observed":
            unit = _text(item["unit"], f"measurement_{name}_unit")
            if unit not in MEASUREMENT_UNITS[name]:
                raise ComputeManifestError(f"measurement_{name}_unit_invalid")
            if item["summary"] is None or item["unavailable_reason"] is not None:
                raise ComputeManifestError(f"measurement_{name}_observed_shape_invalid")
            expected_kind = ("correctness_result" if name ==
                "correctness_equivalence_result" else "raw_benchmark_samples")
            evidence = _validate_reference(item["evidence_ref"], expected_kind)
            if name in {"crashes_faults_and_retries"}:
                summary = _json_mapping(item["summary"], f"measurement_{name}_summary")
                if (set(summary) != {"crashes", "faults", "retries"}
                        or any(type(count) is not int or count < 0
                            for count in summary.values())):
                    raise ComputeManifestError(f"measurement_{name}_summary_invalid")
            elif name == "correctness_equivalence_result":
                summary = _json_mapping(item["summary"], f"measurement_{name}_summary")
                if (set(summary) != {"result", "criteria_digest"}
                        or not isinstance(summary["result"], str)
                        or summary["result"] not in {"passed", "failed", "inconclusive"}):
                    raise ComputeManifestError("correctness_result_summary_invalid")
                _sha256(summary["criteria_digest"], "correctness_criteria")
            elif name == "power_and_thermal_evidence":
                summary = _json_mapping(item["summary"], f"measurement_{name}_summary")
                if (set(summary) != {"power_watts", "temperature_celsius"}
                        or not any(value is not None for value in summary.values())):
                    raise ComputeManifestError("power_thermal_summary_invalid")
                for field, number in summary.items():
                    if number is None:
                        continue
                    try:
                        finite = (not isinstance(number, bool)
                            and isinstance(number, (int, float))
                            and math.isfinite(float(number)))
                    except (OverflowError, TypeError, ValueError):
                        finite = False
                    if not finite or (field == "power_watts" and number < 0):
                        raise ComputeManifestError("power_thermal_value_invalid")
            else:
                number = item["summary"]
                try:
                    finite_nonnegative = (not isinstance(number, bool)
                        and isinstance(number, (int, float))
                        and math.isfinite(float(number)) and number >= 0)
                except (OverflowError, TypeError, ValueError):
                    finite_nonnegative = False
                if not finite_nonnegative:
                    raise ComputeManifestError(f"measurement_{name}_summary_invalid")
            normalized[name] = {**item, "evidence_ref": evidence}
        elif status == "unavailable":
            if (item["unit"] is not None or item["summary"] is not None
                    or item["evidence_ref"] is not None):
                raise ComputeManifestError(f"measurement_{name}_unavailable_shape_invalid")
            _text(item["unavailable_reason"], f"measurement_{name}_unavailable_reason")
            normalized[name] = dict(item)
        else:
            raise ComputeManifestError(f"measurement_{name}_status_invalid")
    if any(measurements[name]["status"] != "observed"
            for name in REQUIRED_MEASURED_FIELDS):
        raise ComputeManifestError("required_measurement_unavailable")
    vram_status = measurements["peak_vram"]["status"]
    if backend_family == "cpu":
        if (vram_status != "unavailable"
                or measurements["peak_vram"]["unavailable_reason"] !=
                    "not_applicable_cpu_backend"):
            raise ComputeManifestError("cpu_backend_vram_must_be_not_applicable")
    elif vram_status != "observed":
        raise ComputeManifestError("accelerator_vram_measurement_required")
    return normalized


def _validate_reproducibility(value: object) -> dict[str, Any]:
    reproducibility = _json_mapping(value, "reproducibility")
    expected = {
        "monotonic_started_ns", "monotonic_finished_ns", "repetition_count",
        "aggregation_method", "cold_and_warm_runs_separated",
        "environment_notes_digest", "background_load_notes_digest",
        "attributable_principal", "invocation_receipt_ref",
    }
    if set(reproducibility) != expected:
        raise ComputeManifestError("reproducibility_fields_mismatch")
    started = _nonnegative_int(reproducibility["monotonic_started_ns"],
        "monotonic_started_ns")
    finished = _nonnegative_int(reproducibility["monotonic_finished_ns"],
        "monotonic_finished_ns")
    if finished < started:
        raise ComputeManifestError("monotonic_interval_invalid")
    _nonnegative_int(reproducibility["repetition_count"], "repetition_count", positive=True)
    if (not isinstance(reproducibility["aggregation_method"], str)
            or reproducibility["aggregation_method"] not in {
                "mean", "median", "min", "max", "p95", "p99", "none"}):
        raise ComputeManifestError("aggregation_method_invalid")
    if reproducibility["cold_and_warm_runs_separated"] is not True:
        raise ComputeManifestError("cold_warm_separation_required")
    for field in ("environment_notes_digest", "background_load_notes_digest"):
        _sha256(reproducibility[field], field)
    principal = reproducibility["attributable_principal"]
    if principal is not None:
        _text(principal, "attributable_principal")
    receipt = reproducibility["invocation_receipt_ref"]
    if receipt is not None:
        receipt = _validate_reference(receipt, "invocation_receipt")
        reproducibility["invocation_receipt_ref"] = receipt
    if (principal is None) != (receipt is None):
        raise ComputeManifestError("principal_invocation_receipt_pair_incomplete")
    return reproducibility


def build_local_cognitive_compute_manifest(
    *,
    identity: Mapping[str, Any],
    runtime_build_identity: Mapping[str, Any],
    configuration: Mapping[str, Any],
    measurements: Mapping[str, Any],
    reproducibility: Mapping[str, Any],
    lineage_references: list[Mapping[str, Any]] | tuple[Mapping[str, Any], ...],
) -> dict[str, Any]:
    """Build a deterministic manifest from already observed metadata only."""
    normalized_identity = _validate_identity(identity)
    normalized_runtime_build = _validate_runtime_build(
        runtime_build_identity, normalized_identity)
    normalized_configuration = _validate_configuration(configuration)
    normalized_measurements = _validate_measurements(measurements,
        backend_family=normalized_runtime_build["backend"]["family"])
    normalized_reproducibility = _validate_reproducibility(reproducibility)
    normalized_lineage = _validate_lineage(lineage_references,
        normalized_identity, normalized_runtime_build)
    body: dict[str, Any] = {
        "schema": SCHEMA,
        "identity": normalized_identity,
        "runtime_build_identity": normalized_runtime_build,
        "configuration": normalized_configuration,
        "measurements": normalized_measurements,
        "reproducibility": normalized_reproducibility,
        "lineage_references": normalized_lineage,
        "authority": dict(AUTHORITY),
        "metadata_only": True,
        "runtime_effects_performed": False,
    }
    manifest_digest = _digest(body)
    manifest = {
        **body,
        "manifest_id": f"compute-manifest:{manifest_digest[:32]}",
        "manifest_digest": manifest_digest,
    }
    if len(_canonical(manifest)) > MAX_MANIFEST_BYTES:
        raise ComputeManifestError("manifest_size_bound_exceeded")
    return manifest


def verify_local_cognitive_compute_manifest(value: Mapping[str, Any]) -> bool:
    """Verify manifest shape, all field bindings, and its content digest."""
    try:
        if not isinstance(value, Mapping):
            return False
        fields = {
            "schema", "identity", "runtime_build_identity", "configuration", "measurements",
            "reproducibility", "lineage_references", "authority",
            "metadata_only", "runtime_effects_performed", "manifest_id",
            "manifest_digest",
        }
        if (set(value) != fields or value.get("schema") != SCHEMA
                or value.get("authority") != AUTHORITY
                or value.get("metadata_only") is not True
                or value.get("runtime_effects_performed") is not False):
            return False
        rebuilt = build_local_cognitive_compute_manifest(
            identity=value["identity"],
            runtime_build_identity=value["runtime_build_identity"],
            configuration=value["configuration"],
            measurements=value["measurements"],
            reproducibility=value["reproducibility"],
            lineage_references=value["lineage_references"],
        )
        return rebuilt == dict(value)
    except (ComputeManifestError, KeyError, TypeError, ValueError, OverflowError,
            UnicodeError, RecursionError):
        return False

