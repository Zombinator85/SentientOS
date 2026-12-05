"""Standalone custody for governed local-model call entitlements.

This module deliberately has no dependency on model invocation, serving, or the
control plane.  A future composition layer may call :meth:`final_gate` only after
independent effect admission and immediately before the serving-currentness guard.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import copy
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import tempfile
import threading
from types import MappingProxyType
from typing import Any, Mapping

from sentientos.causal_resource_principal import CausalResourcePrincipal, CausalResourcePrincipalVerifier
from sentientos.causal_resource_principal_authentication import AuthenticatedRootPrincipalEvidence
from sentientos.causal_resource_principal_currentness import CurrentAuthenticatedRootPrincipalEvidence
from sentientos.private_file_custody import (
    PrivateFileCustodyError, open_private_directory, read_private_file_at,
    replace_private_bytes_with_status,
)

RESOURCE_KIND = "governed_local_model_invocation_call_entitlement.v1"
ALLOCATOR_ID = "sentientos.governed_local_model_resource_allocator.v1"
POLICY_SCHEMA = "sentientos.governed_local_model_resource_policy:v1"
LEDGER_SCHEMA = "sentientos.governed_local_model_resource_ledger:v1"
MAX_LEDGER_BYTES = 8 * 1024 * 1024
MAX_RESOURCE_RECEIPT_BYTES = 16 * 1024
ALLOCATION_SCHEMA = "sentientos.governed_local_model_resource_allocation:v1"
RECEIPT_SCHEMA = "sentientos.governed_local_model_resource_consumption_receipt:v1"
_HEX = re.compile(r"[0-9a-f]{64}")
_ATTEMPT_ID = re.compile(r"lmattempt-[0-9a-f]{32}")


class GovernedLocalModelResourceError(ValueError):
    """A closed resource record or custody transition failed verification."""


def _canonical(value: object) -> bytes:
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                          allow_nan=False).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise GovernedLocalModelResourceError("noncanonical_json") from exc


def _digest(value: object) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def _closed(value: Mapping[str, object], fields: set[str], label: str) -> None:
    if set(value) != fields:
        raise GovernedLocalModelResourceError(f"{label}_fields_not_exact")


def _object_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise GovernedLocalModelResourceError("duplicate_json_key")
        result[key] = value
    return result


def _load_json(path: Path) -> Mapping[str, object]:
    if os.name == "nt":
        try:
            with path.open("rb") as stream:
                raw = stream.read(MAX_LEDGER_BYTES + 1)
        except OSError as exc:
            raise GovernedLocalModelResourceError("malformed_json") from exc
    else:
        directory_fd: int | None = None
        try:
            parent_before = path.parent.lstat()
            if not stat.S_ISDIR(parent_before.st_mode):
                raise GovernedLocalModelResourceError("ledger_parent_invalid")
            directory_fd = open_private_directory(path.parent, create=False)
            parent_opened = os.fstat(directory_fd)
            if (parent_opened.st_dev != parent_before.st_dev
                    or parent_opened.st_ino != parent_before.st_ino):
                raise GovernedLocalModelResourceError("ledger_parent_changed_during_open")
            raw = read_private_file_at(
                directory_fd, path.name, max_bytes=MAX_LEDGER_BYTES,
                require_private_mode=True)
        except GovernedLocalModelResourceError:
            raise
        except PrivateFileCustodyError as exc:
            raise GovernedLocalModelResourceError("ledger_file_custody_invalid") from exc
        except OSError as exc:
            raise GovernedLocalModelResourceError("ledger_file_custody_invalid") from exc
        finally:
            if directory_fd is not None:
                os.close(directory_fd)
    if len(raw) > MAX_LEDGER_BYTES:
        raise GovernedLocalModelResourceError("ledger_size_bound_exceeded")
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_object_pairs,
                           parse_constant=lambda _: (_ for _ in ()).throw(GovernedLocalModelResourceError("nonfinite_json")))
    except GovernedLocalModelResourceError:
        raise
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise GovernedLocalModelResourceError("malformed_json") from exc
    if not isinstance(value, dict):
        raise GovernedLocalModelResourceError("json_object_required")
    return value


def _time(value: object, label: str) -> datetime:
    if not isinstance(value, str) or not value.endswith("Z"):
        raise GovernedLocalModelResourceError(f"invalid_{label}")
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as exc:
        raise GovernedLocalModelResourceError(f"invalid_{label}") from exc
    if parsed.utcoffset() != timezone.utc.utcoffset(parsed) or parsed.isoformat(timespec="seconds").replace("+00:00", "Z") != value:
        raise GovernedLocalModelResourceError(f"noncanonical_{label}")
    return parsed


def _sha(value: object, label: str) -> str:
    if not isinstance(value, str) or _HEX.fullmatch(value) is None:
        raise GovernedLocalModelResourceError(f"invalid_{label}")
    return value


@dataclass(frozen=True, slots=True)
class GovernedLocalModelResourceBounds:
    max_input_chars: int
    max_output_chars: int
    max_new_tokens: int
    timeout_seconds: float
    max_calls_per_correlation: int
    max_cpu_seconds_per_allocation: float | None = None
    max_gpu_layers: int | None = None

    def __post_init__(self) -> None:
        for name in ("max_input_chars", "max_output_chars", "max_new_tokens", "max_calls_per_correlation"):
            value = getattr(self, name)
            if type(value) is not int or value <= 0:
                raise GovernedLocalModelResourceError(f"invalid_{name}")
        if type(self.timeout_seconds) not in (int, float) or isinstance(self.timeout_seconds, bool) or not math.isfinite(self.timeout_seconds) or self.timeout_seconds <= 0:
            raise GovernedLocalModelResourceError("invalid_timeout_seconds")
        if (self.max_cpu_seconds_per_allocation is not None
                and (type(self.max_cpu_seconds_per_allocation) not in (int, float)
                    or isinstance(self.max_cpu_seconds_per_allocation, bool)
                    or not math.isfinite(self.max_cpu_seconds_per_allocation)
                    or self.max_cpu_seconds_per_allocation <= 0)):
            raise GovernedLocalModelResourceError("invalid_max_cpu_seconds_per_allocation")
        if (self.max_gpu_layers is not None
                and (type(self.max_gpu_layers) is not int
                    or not 0 <= self.max_gpu_layers <= 256)):
            raise GovernedLocalModelResourceError("invalid_max_gpu_layers")

    @classmethod
    def from_mapping(cls, value: Mapping[str, object]) -> "GovernedLocalModelResourceBounds":
        optional = {"max_cpu_seconds_per_allocation", "max_gpu_layers"}
        required = set(cls.__dataclass_fields__) - optional
        if (not required <= set(value)
                or set(value) - set(cls.__dataclass_fields__)):
            raise GovernedLocalModelResourceError("bounds_fields_not_exact")
        return cls(**dict(value))  # type: ignore[arg-type]

    def to_dict(self) -> dict[str, object]:
        result = asdict(self)
        if self.max_cpu_seconds_per_allocation is None:
            result.pop("max_cpu_seconds_per_allocation")
        if self.max_gpu_layers is None:
            result.pop("max_gpu_layers")
        return result

    def is_within(self, maximum: "GovernedLocalModelResourceBounds") -> bool:
        for name in self.__dataclass_fields__:
            requested = getattr(self, name)
            limit = getattr(maximum, name)
            if limit is not None and (requested is None or requested > limit):
                return False
        return True


@dataclass(frozen=True, slots=True)
class GovernedLocalModelResourcePolicy:
    schema: str
    allocator_id: str
    epoch: int
    resource_kind: str
    max_resource_specific_bounds: GovernedLocalModelResourceBounds
    not_before: str
    valid_until: str
    policy_digest: str

    @classmethod
    def create(cls, *, epoch: int, max_resource_specific_bounds: GovernedLocalModelResourceBounds,
               not_before: str, valid_until: str) -> "GovernedLocalModelResourcePolicy":
        body: dict[str, object] = {"schema": POLICY_SCHEMA, "allocator_id": ALLOCATOR_ID, "epoch": epoch,
            "resource_kind": RESOURCE_KIND, "max_resource_specific_bounds": max_resource_specific_bounds.to_dict(),
            "not_before": not_before, "valid_until": valid_until}
        return cls.from_mapping({**body, "policy_digest": _digest(body)})

    @classmethod
    def from_mapping(cls, value: Mapping[str, object]) -> "GovernedLocalModelResourcePolicy":
        _closed(value, set(cls.__dataclass_fields__), "policy")
        if value["schema"] != POLICY_SCHEMA or value["allocator_id"] != ALLOCATOR_ID or value["resource_kind"] != RESOURCE_KIND:
            raise GovernedLocalModelResourceError("policy_identity_mismatch")
        if type(value["epoch"]) is not int or value["epoch"] < 1:
            raise GovernedLocalModelResourceError("invalid_policy_epoch")
        bounds_value = value["max_resource_specific_bounds"]
        if not isinstance(bounds_value, Mapping):
            raise GovernedLocalModelResourceError("invalid_policy_bounds")
        before, until = _time(value["not_before"], "policy_not_before"), _time(value["valid_until"], "policy_valid_until")
        if until <= before:
            raise GovernedLocalModelResourceError("invalid_policy_validity")
        claimed = _sha(value["policy_digest"], "policy_digest")
        body = dict(value); body.pop("policy_digest")
        if claimed != _digest(body):
            raise GovernedLocalModelResourceError("policy_digest_mismatch")
        return cls(schema=POLICY_SCHEMA, allocator_id=ALLOCATOR_ID, epoch=value["epoch"], resource_kind=RESOURCE_KIND,
                   max_resource_specific_bounds=GovernedLocalModelResourceBounds.from_mapping(bounds_value),
                   not_before=value["not_before"], valid_until=value["valid_until"], policy_digest=claimed)  # type: ignore[arg-type]

    @classmethod
    def load(cls, path: str | Path, *, expected_policy_digest: str) -> "GovernedLocalModelResourcePolicy":
        policy = cls.from_mapping(_load_json(Path(path)))
        if policy.policy_digest != _sha(expected_policy_digest, "expected_policy_digest"):
            raise GovernedLocalModelResourceError("unexpected_policy_digest")
        return policy

    def to_dict(self) -> dict[str, object]:
        result = asdict(self); result["max_resource_specific_bounds"] = self.max_resource_specific_bounds.to_dict(); return result


@dataclass(frozen=True, slots=True)
class GovernedLocalModelAllocationValidity:
    not_before: str
    not_after: str
    principal_currentness_checked_at: str
    principal_currentness_valid_until: str
    allocator_policy_valid_until: str

    @classmethod
    def from_mapping(cls, value: Mapping[str, object]) -> "GovernedLocalModelAllocationValidity":
        _closed(value, set(cls.__dataclass_fields__), "validity")
        times = {field: _time(value[field], field)
            for field in cls.__dataclass_fields__}
        if times["not_before"] >= times["not_after"]:
            raise GovernedLocalModelResourceError("invalid_allocation_validity_order")
        if (times["principal_currentness_checked_at"] >=
                times["principal_currentness_valid_until"]):
            raise GovernedLocalModelResourceError(
                "invalid_principal_currentness_window")
        if (times["not_after"] > times["principal_currentness_valid_until"]
                or times["not_after"] > times["allocator_policy_valid_until"]):
            raise GovernedLocalModelResourceError(
                "allocation_exceeds_evidence_validity")
        return cls(**dict(value))  # type: ignore[arg-type]


@dataclass(frozen=True, slots=True)
class GovernedLocalModelResourceAllocation:
    allocation_id: str
    principal_binding_digest: str
    principal_id: str
    principal_epoch: int
    resource_kind: str
    resource_specific_bounds: GovernedLocalModelResourceBounds
    validity: GovernedLocalModelAllocationValidity
    allocator_id: str
    epoch: int
    policy_digest: str
    allocation_digest: str

    @classmethod
    def from_mapping(cls, value: Mapping[str, object]) -> "GovernedLocalModelResourceAllocation":
        _closed(value, set(cls.__dataclass_fields__), "allocation")
        bounds, validity = value["resource_specific_bounds"], value["validity"]
        if not isinstance(bounds, Mapping) or not isinstance(validity, Mapping):
            raise GovernedLocalModelResourceError("malformed_allocation")
        if value["resource_kind"] != RESOURCE_KIND or value["allocator_id"] != ALLOCATOR_ID:
            raise GovernedLocalModelResourceError("allocation_identity_mismatch")
        if type(value["principal_epoch"]) is not int or value["principal_epoch"] < 1 or type(value["epoch"]) is not int or value["epoch"] < 1:
            raise GovernedLocalModelResourceError("invalid_allocation_epoch")
        _sha(value["principal_binding_digest"].removeprefix("sha256:") if isinstance(value["principal_binding_digest"], str) else value["principal_binding_digest"], "principal_binding_digest")
        claimed = _sha(value["allocation_digest"], "allocation_digest")
        body = dict(value); body.pop("allocation_id"); body.pop("allocation_digest")
        if claimed != _digest(body): raise GovernedLocalModelResourceError("allocation_digest_mismatch")
        if value["allocation_id"] != "lmalloc-" + claimed[:24]: raise GovernedLocalModelResourceError("allocation_id_mismatch")
        if not isinstance(value["allocation_id"], str) or not isinstance(value["principal_binding_digest"], str) or not isinstance(value["principal_id"], str):
            raise GovernedLocalModelResourceError("malformed_allocation_identity")
        return cls(allocation_id=value["allocation_id"], principal_binding_digest=value["principal_binding_digest"],
                   principal_id=value["principal_id"], principal_epoch=value["principal_epoch"], resource_kind=RESOURCE_KIND,
                   resource_specific_bounds=GovernedLocalModelResourceBounds.from_mapping(bounds),
                   validity=GovernedLocalModelAllocationValidity.from_mapping(validity), allocator_id=ALLOCATOR_ID,
                   epoch=value["epoch"], policy_digest=_sha(value["policy_digest"], "policy_digest"), allocation_digest=claimed)

    def to_dict(self) -> dict[str, object]:
        result = asdict(self)
        result["resource_specific_bounds"] = self.resource_specific_bounds.to_dict()
        return result


_MEASUREMENT_FIELDS = {"generation_attempted", "call_units_consumed", "generated_output_size_bytes",
 "returned_output_size_bytes", "output_truncated", "latency_ms", "configured_bounds", "invocation_outcome", "actual_token_count"}
_BACKEND_RESOURCE_OBSERVATION_SCHEMA = (
    "sentientos.governed_local_model_backend_resource_observation:v1")
_BACKEND_RESOURCE_OBSERVATION_FIELDS = {
    "schema_version", "backend", "observation_source", "user_cpu_seconds",
    "system_cpu_seconds", "wall_seconds", "process_peak_rss_bytes"}


def _valid_backend_resource_seconds(value: object) -> bool:
    try:
        return (value is None or (not isinstance(value, bool)
            and isinstance(value, (int, float))
            and math.isfinite(float(value)) and 0 <= float(value) <= 3600))
    except (OverflowError, TypeError, ValueError):
        return False
_MEASURED_STATES = frozenset({"measured_completed", "measured_timeout",
    "measured_backend_failure", "measured_cancelled"})
_STATES = {"attempted_not_begun", "attempt_begun", *_MEASURED_STATES,
    "reconciled"}


@dataclass(frozen=True, slots=True)
class GovernedLocalModelResourceConsumptionReceipt:
    receipt_id: str
    allocation_digest: str
    principal_binding_digest: str
    attempt_id: str
    resource_specific_measurement: Mapping[str, object]
    state: str
    observed_at: str
    previous_receipt_digest: str | None
    effect_receipt_digest: str | None
    receipt_digest: str

    @classmethod
    def from_mapping(cls, value: Mapping[str, object]) -> "GovernedLocalModelResourceConsumptionReceipt":
        _closed(value, set(cls.__dataclass_fields__), "receipt")
        measurement = value["resource_specific_measurement"]
        if not isinstance(measurement, Mapping): raise GovernedLocalModelResourceError("malformed_measurement")
        measurement_fields = frozenset(measurement)
        if measurement_fields not in {
                frozenset(_MEASUREMENT_FIELDS),
                frozenset(_MEASUREMENT_FIELDS | {"backend_resource_observation"})}:
            raise GovernedLocalModelResourceError("measurement_fields_not_exact")
        state = value["state"]
        if not isinstance(state, str) or state not in _STATES:
            raise GovernedLocalModelResourceError("invalid_receipt_state")
        if measurement["actual_token_count"] is not None: raise GovernedLocalModelResourceError("actual_token_count_untrusted")
        generation_attempted = measurement["generation_attempted"]
        call_units_consumed = measurement["call_units_consumed"]
        if (type(generation_attempted) is not bool
                or type(call_units_consumed) is not int
                or call_units_consumed not in (0, 1)
                or call_units_consumed != int(generation_attempted)):
            raise GovernedLocalModelResourceError("invalid_measurement")
        for name in ("generated_output_size_bytes", "returned_output_size_bytes",
                "latency_ms"):
            metric = measurement[name]
            if (metric is not None and (type(metric) is not int or metric < 0)):
                raise GovernedLocalModelResourceError("invalid_measurement")
        if (type(measurement["output_truncated"]) is not bool
                or not isinstance(measurement["invocation_outcome"], str)
                or not measurement["invocation_outcome"].strip()
                or len(measurement["invocation_outcome"]) > 128):
            raise GovernedLocalModelResourceError("invalid_measurement")
        if (not generation_attempted
                and (measurement["generated_output_size_bytes"] is not None
                    or measurement["returned_output_size_bytes"] is not None
                    or measurement["output_truncated"])):
            raise GovernedLocalModelResourceError("invalid_measurement")
        configured = measurement["configured_bounds"]
        if not isinstance(configured, Mapping): raise GovernedLocalModelResourceError("invalid_configured_bounds")
        bounds = GovernedLocalModelResourceBounds.from_mapping(configured)
        generated_size = measurement["generated_output_size_bytes"]
        returned_size = measurement["returned_output_size_bytes"]
        truncated = measurement["output_truncated"]
        if (returned_size is not None
                and returned_size > bounds.max_output_chars):
            raise GovernedLocalModelResourceError("invalid_measurement")
        if (generated_size is not None and returned_size is not None
                and (returned_size > generated_size
                    or not truncated and returned_size != generated_size)):
            raise GovernedLocalModelResourceError("invalid_measurement")
        backend_observation = measurement.get("backend_resource_observation")
        if (state in {"attempt_begun", "attempted_not_begun"}
                and (measurement["generated_output_size_bytes"] is not None
                    or measurement["returned_output_size_bytes"] is not None
                    or measurement["output_truncated"]
                    or measurement["latency_ms"] is not None
                    or backend_observation is not None)):
            raise GovernedLocalModelResourceError("invalid_measurement")
        if backend_observation is not None:
            if (not isinstance(backend_observation, Mapping)
                    or set(backend_observation) != _BACKEND_RESOURCE_OBSERVATION_FIELDS
                    or backend_observation.get("schema_version") !=
                        _BACKEND_RESOURCE_OBSERVATION_SCHEMA
                    or backend_observation.get("backend") != "llama_cpp"
                    or backend_observation.get("observation_source") not in {
                        "exact_runtime_worker_process",
                        "parent_sampled_exact_runtime_worker"}):
                raise GovernedLocalModelResourceError("backend_resource_observation_invalid")
            for name in ("user_cpu_seconds", "system_cpu_seconds", "wall_seconds"):
                metric = backend_observation.get(name)
                if not _valid_backend_resource_seconds(metric):
                    raise GovernedLocalModelResourceError("backend_resource_observation_invalid")
            rss = backend_observation.get("process_peak_rss_bytes")
            if rss is not None and (type(rss) is not int
                    or not 0 <= rss <= 1_099_511_627_776):
                raise GovernedLocalModelResourceError("backend_resource_observation_invalid")
        _time(value["observed_at"], "observed_at")
        for field in ("allocation_digest", "receipt_digest"):
            _sha(value[field], field)
        for field in ("previous_receipt_digest", "effect_receipt_digest"):
            if value[field] is not None: _sha(value[field], field)
        body = dict(value); body.pop("receipt_id"); body.pop("receipt_digest")
        claimed = value["receipt_digest"]
        if claimed != _digest(body): raise GovernedLocalModelResourceError("receipt_digest_mismatch")
        if value["receipt_id"] != "lmresrec-" + claimed[:24]: raise GovernedLocalModelResourceError("receipt_id_mismatch")
        return cls(**dict(value))  # type: ignore[arg-type]

    def to_dict(self) -> dict[str, object]: return asdict(self)


def _freeze_observation_value(value: Any) -> Any:
    if isinstance(value, Mapping):
        return MappingProxyType({key: _freeze_observation_value(item)
            for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_freeze_observation_value(item) for item in value)
    return copy.deepcopy(value)


def _copy_observation_value(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {key: _copy_observation_value(item)
            for key, item in value.items()}
    if isinstance(value, tuple):
        return tuple(_copy_observation_value(item) for item in value)
    return copy.deepcopy(value)


@dataclass(frozen=True, slots=True)
class GovernedLocalModelResourceLedgerObservation:
    """Validated immutable view of ledger bytes; it owns no allocation or write capability."""

    _snapshot: Mapping[str, object]

    def __post_init__(self) -> None:
        if not isinstance(self._snapshot, Mapping):
            raise GovernedLocalModelResourceError(
                "invalid_read_only_ledger_snapshot")
        object.__setattr__(self, "_snapshot",
            _freeze_observation_value(self._snapshot))

    def observation_snapshot(self) -> Mapping[str, object]:
        snapshot = _copy_observation_value(self._snapshot)
        if (not isinstance(snapshot, dict)
                or set(snapshot) != {"schema", "ledger_digest", "allocations",
                    "attempts", "receipts"}):
            raise GovernedLocalModelResourceError(
                "invalid_read_only_ledger_snapshot")
        allocations = snapshot["allocations"]
        attempts = snapshot["attempts"]
        receipts = snapshot["receipts"]
        if (not isinstance(allocations, (list, tuple))
                or not isinstance(attempts, (list, tuple))
                or not isinstance(receipts, (list, tuple))
                or any(not isinstance(item, Mapping) for item in (*allocations, *attempts, *receipts))):
            raise GovernedLocalModelResourceError("invalid_read_only_ledger_snapshot")
        allocations_by_id: dict[str, dict[str, object]] = {}
        for allocation in allocations:
            allocation_id = allocation.get("allocation_id")
            if not isinstance(allocation_id, str) or allocation_id in allocations_by_id:
                raise GovernedLocalModelResourceError(
                    "invalid_read_only_ledger_snapshot")
            allocations_by_id[allocation_id] = dict(allocation)
        attempts_by_id: dict[str, dict[str, object]] = {}
        for attempt in attempts:
            attempt_id = attempt.get("attempt_id")
            if not isinstance(attempt_id, str) or attempt_id in attempts_by_id:
                raise GovernedLocalModelResourceError(
                    "invalid_read_only_ledger_snapshot")
            attempts_by_id[attempt_id] = {key: value for key, value in attempt.items()
                if key != "attempt_id"}
        body = {"schema": snapshot["schema"],
            "allocations": allocations_by_id, "attempts": attempts_by_id,
            "receipts": [dict(receipt) for receipt in receipts]}
        if (snapshot["schema"] != LEDGER_SCHEMA
                or snapshot["ledger_digest"] != _digest(body)):
            raise GovernedLocalModelResourceError(
                "ledger_digest_mismatch")
        try:
            GovernedLocalModelResourceLedger._verify_invariants(body)
        except (AssertionError, KeyError, TypeError, ValueError) as exc:
            raise GovernedLocalModelResourceError(
                "invalid_read_only_ledger_snapshot") from exc
        return {
            "schema": snapshot["schema"],
            "ledger_digest": snapshot["ledger_digest"],
            "allocations": tuple(allocations_by_id.values()),
            "attempts": tuple({"attempt_id": key, **value}
                for key, value in attempts_by_id.items()),
            "receipts": tuple(dict(item) for item in receipts),
        }


class GovernedLocalModelResourceLedger:
    """Single-process, digest-sealed, atomically replaced ledger custody."""
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path); self._lock = threading.RLock()
        try:
            metadata = self.path.lstat()
        except FileNotFoundError:
            metadata = None
        except OSError as exc:
            raise GovernedLocalModelResourceError("ledger_path_unavailable") from exc
        if metadata is not None:
            if not stat.S_ISREG(metadata.st_mode):
                raise GovernedLocalModelResourceError("ledger_file_not_regular")
            self._state = self._read()
        else:
            self._state = {"schema": LEDGER_SCHEMA, "allocations": {}, "attempts": {}, "receipts": []}
            self._persist()

    def _body(self) -> dict[str, object]: return dict(self._state)
    def _read(self) -> dict[str, Any]:
        raw = _load_json(self.path); _closed(raw, {"schema", "allocations", "attempts", "receipts", "ledger_digest"}, "ledger")
        body = dict(raw); claimed = body.pop("ledger_digest")
        if raw["schema"] != LEDGER_SCHEMA or claimed != _digest(body): raise GovernedLocalModelResourceError("ledger_digest_mismatch")
        if not isinstance(raw["allocations"], dict) or not isinstance(raw["attempts"], dict) or not isinstance(raw["receipts"], list): raise GovernedLocalModelResourceError("malformed_ledger")
        for key, item in raw["allocations"].items():
            if not isinstance(item, Mapping) or GovernedLocalModelResourceAllocation.from_mapping(item).allocation_id != key: raise GovernedLocalModelResourceError("malformed_ledger_allocation")
        state = body
        self._verify_invariants(state)
        return state

    @classmethod
    def read_only_snapshot(cls, raw_bytes: bytes, *, max_bytes: int = MAX_LEDGER_BYTES) -> GovernedLocalModelResourceLedgerObservation:
        """Validate one bounded atomic ledger image without opening mutable ledger custody."""
        if type(raw_bytes) is not bytes or type(max_bytes) is not int or max_bytes < 1:
            raise GovernedLocalModelResourceError("invalid_read_only_ledger_input")
        if len(raw_bytes) > max_bytes:
            raise GovernedLocalModelResourceError("ledger_size_bound_exceeded")
        try:
            raw = json.loads(raw_bytes.decode("utf-8"), object_pairs_hook=_object_pairs,
                             parse_constant=lambda _: (_ for _ in ()).throw(GovernedLocalModelResourceError("nonfinite_json")))
        except GovernedLocalModelResourceError:
            raise
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise GovernedLocalModelResourceError("malformed_json") from exc
        if not isinstance(raw, dict):
            raise GovernedLocalModelResourceError("json_object_required")
        _closed(raw, {"schema", "allocations", "attempts", "receipts", "ledger_digest"}, "ledger")
        body = dict(raw)
        claimed = body.pop("ledger_digest")
        if raw["schema"] != LEDGER_SCHEMA or claimed != _digest(body):
            raise GovernedLocalModelResourceError("ledger_digest_mismatch")
        allocations, attempts, receipts = raw["allocations"], raw["attempts"], raw["receipts"]
        if not isinstance(allocations, dict) or not isinstance(attempts, dict) or not isinstance(receipts, list):
            raise GovernedLocalModelResourceError("malformed_ledger")
        for key, item in allocations.items():
            if not isinstance(item, Mapping) or GovernedLocalModelResourceAllocation.from_mapping(item).allocation_id != key:
                raise GovernedLocalModelResourceError("malformed_ledger_allocation")
        cls._verify_invariants(body)
        snapshot = {
            "schema": LEDGER_SCHEMA, "ledger_digest": claimed,
            "allocations": tuple(dict(item) for item in allocations.values()),
            "attempts": tuple({"attempt_id": key, **dict(value)} for key, value in sorted(attempts.items())),
            "receipts": tuple(dict(item) for item in receipts),
        }
        return GovernedLocalModelResourceLedgerObservation(snapshot)

    @staticmethod
    def _verify_invariants(state: Mapping[str, object]) -> None:
        allocations = state["allocations"]; attempts = state["attempts"]; receipts = state["receipts"]
        assert isinstance(allocations, dict) and isinstance(attempts, dict) and isinstance(receipts, list)
        allocation_values: dict[str, GovernedLocalModelResourceAllocation] = {}
        for allocation_id, item in allocations.items():
            if not isinstance(allocation_id, str) or not isinstance(item, Mapping):
                raise GovernedLocalModelResourceError("malformed_ledger_allocation")
            allocation = GovernedLocalModelResourceAllocation.from_mapping(item)
            if allocation.allocation_id != allocation_id:
                raise GovernedLocalModelResourceError("malformed_ledger_allocation")
            allocation_values[allocation_id] = allocation

        attempt_allocations: dict[str, GovernedLocalModelResourceAllocation] = {}
        for attempt_id, attempt in attempts.items():
            if (not isinstance(attempt_id, str)
                    or _ATTEMPT_ID.fullmatch(attempt_id) is None
                    or not isinstance(attempt, dict)
                    or set(attempt) not in ({"allocation_id", "status"},
                        {"allocation_id", "status", "cpu_budget_reservation_seconds"})
                    or attempt.get("allocation_id") not in allocation_values
                    or attempt.get("status") not in {"provisional", "begun", "restored"}):
                raise GovernedLocalModelResourceError("malformed_ledger_attempt")
            reservation = attempt.get("cpu_budget_reservation_seconds")
            if (reservation is not None and (type(reservation) not in (int, float)
                    or isinstance(reservation, bool) or not math.isfinite(reservation)
                    or reservation <= 0)):
                raise GovernedLocalModelResourceError("malformed_ledger_cpu_reservation")
            attempt_allocation = allocation_values[attempt["allocation_id"]]
            if reservation is not None:
                cpu_ceiling = (attempt_allocation.resource_specific_bounds
                    .max_cpu_seconds_per_allocation)
                if cpu_ceiling is None or reservation > cpu_ceiling:
                    raise GovernedLocalModelResourceError(
                        "malformed_ledger_cpu_reservation")
            attempt_allocations[attempt_id] = attempt_allocation

        seen: dict[str, str] = {}
        histories: dict[str, list[GovernedLocalModelResourceConsumptionReceipt]] = {}
        for item in receipts:
            if not isinstance(item, Mapping):
                raise GovernedLocalModelResourceError("malformed_ledger_receipt")
            receipt = GovernedLocalModelResourceConsumptionReceipt.from_mapping(item)
            if len(_canonical(receipt.to_dict())) > MAX_RESOURCE_RECEIPT_BYTES:
                raise GovernedLocalModelResourceError("receipt_size_bound_exceeded")
            outcome = receipt.resource_specific_measurement["invocation_outcome"]
            if receipt.state == "attempt_begun":
                outcome_matches = outcome == "backend_entry"
            elif receipt.state == "attempted_not_begun":
                outcome_matches = outcome in {"serving_guard_rejected",
                    "recovered_before_backend_entry"}
            elif receipt.state == "measured_timeout":
                outcome_matches = outcome == "timeout"
            elif receipt.state == "measured_backend_failure":
                outcome_matches = outcome == "backend_failure"
            elif receipt.state == "measured_cancelled":
                outcome_matches = outcome == "cancelled"
            elif receipt.state == "measured_completed":
                outcome_matches = outcome not in {"backend_entry",
                    "serving_guard_rejected", "recovered_before_backend_entry",
                    "timeout", "backend_failure", "cancelled"}
            else:
                # A reconciliation receipt must repeat its measured predecessor.
                outcome_matches = True
            if not outcome_matches:
                raise GovernedLocalModelResourceError(
                    "receipt_outcome_state_mismatch")
            expected = seen.get(receipt.attempt_id)
            if receipt.previous_receipt_digest != expected:
                raise GovernedLocalModelResourceError("broken_receipt_predecessor")
            attempt_allocation = attempt_allocations.get(receipt.attempt_id)
            if attempt_allocation is None:
                raise GovernedLocalModelResourceError("receipt_attempt_missing")
            if (receipt.allocation_digest != attempt_allocation.allocation_digest
                    or receipt.principal_binding_digest != attempt_allocation.principal_binding_digest):
                raise GovernedLocalModelResourceError("receipt_allocation_or_principal_substitution")
            if (receipt.resource_specific_measurement.get("configured_bounds")
                    != attempt_allocation.resource_specific_bounds.to_dict()):
                raise GovernedLocalModelResourceError(
                    "receipt_resource_bounds_mismatch")
            seen[receipt.attempt_id] = receipt.receipt_digest
            histories.setdefault(receipt.attempt_id, []).append(receipt)

        for attempt_id, allocation in attempt_allocations.items():
            attempt = attempts[attempt_id]
            history = histories.get(attempt_id, [])
            states = [receipt.state for receipt in history]
            attempt_begun = [receipt for receipt in history if receipt.state == "attempt_begun"]
            not_begun = [receipt for receipt in history if receipt.state == "attempted_not_begun"]
            measured = [receipt for receipt in history if receipt.state in _MEASURED_STATES]
            reconciled = [receipt for receipt in history if receipt.state == "reconciled"]
            if len(attempt_begun) > 1 or len(not_begun) > 1 or len(measured) > 1 or len(reconciled) > 1:
                raise GovernedLocalModelResourceError("attempt_receipt_transition_duplicate")
            if attempt["status"] == "provisional":
                if history:
                    raise GovernedLocalModelResourceError("provisional_attempt_has_receipt")
                continue
            if attempt["status"] == "restored":
                # Earlier versions published the restored status and its
                # zero-call receipt separately. A crash between those atomic
                # writes leaves truthful but incomplete custody; keep the
                # allocation readable and let the observer mark it incomplete.
                if not history:
                    continue
                if (states != ["attempted_not_begun"]
                        or history[0].effect_receipt_digest is not None
                        or history[0].resource_specific_measurement.get("generation_attempted") is not False
                        or history[0].resource_specific_measurement.get("call_units_consumed") != 0):
                    raise GovernedLocalModelResourceError("restored_attempt_receipt_invalid")
                continue
            # A begun attempt with no receipt is retained as an incomplete
            # publication boundary. Every later state must extend the exact
            # attempt_begun -> one measurement -> optional reconciliation chain.
            if not history:
                continue
            expected_prefix = ["attempt_begun"]
            if states[0] != "attempt_begun" or not attempt_begun:
                raise GovernedLocalModelResourceError("begun_attempt_receipt_missing")
            if (history[0].effect_receipt_digest is not None
                    or history[0].resource_specific_measurement.get("generation_attempted") is not True
                    or history[0].resource_specific_measurement.get("call_units_consumed") != 1):
                raise GovernedLocalModelResourceError("attempt_begun_measurement_invalid")
            if len(states) > 1:
                expected_prefix.append(states[1])
                if states[1] not in _MEASURED_STATES:
                    raise GovernedLocalModelResourceError("attempt_measurement_transition_invalid")
                measured_receipt = history[1]
                if (measured_receipt.effect_receipt_digest is not None
                        or measured_receipt.resource_specific_measurement.get("generation_attempted") is not True
                        or measured_receipt.resource_specific_measurement.get("call_units_consumed") != 1):
                    raise GovernedLocalModelResourceError("attempt_measurement_receipt_invalid")
            if len(states) > 2:
                expected_prefix.append("reconciled")
                if states[2] != "reconciled" or history[2].effect_receipt_digest is None:
                    raise GovernedLocalModelResourceError("attempt_reconciliation_receipt_invalid")
                if (len(states) > 3
                        or history[2].resource_specific_measurement
                            != history[1].resource_specific_measurement):
                    raise GovernedLocalModelResourceError("attempt_reconciliation_lineage_invalid")
            if states != expected_prefix:
                raise GovernedLocalModelResourceError("attempt_receipt_transition_order_invalid")

        for allocation_id, allocation in allocation_values.items():
            debits = sum(1 for attempt in attempts.values()
                if isinstance(attempt, dict)
                and attempt.get("allocation_id") == allocation_id
                and attempt.get("status") in {"provisional", "begun"})
            if debits > allocation.resource_specific_bounds.max_calls_per_correlation:
                raise GovernedLocalModelResourceError("negative_remaining_calls")

    @staticmethod
    def _unpublished_receipt_slots(state: Mapping[str, object]) -> int:
        attempts = state.get("attempts")
        receipts = state.get("receipts")
        if not isinstance(attempts, dict) or not isinstance(receipts, list):
            raise GovernedLocalModelResourceError("malformed_ledger")
        states_by_attempt: dict[str, list[str]] = {}
        for item in receipts:
            if isinstance(item, Mapping):
                states_by_attempt.setdefault(str(item.get("attempt_id")), []).append(
                    str(item.get("state")))
        slots = 0
        measured_states = _MEASURED_STATES
        for attempt_id, attempt in attempts.items():
            if not isinstance(attempt, Mapping):
                continue
            states = states_by_attempt.get(str(attempt_id), [])
            if attempt.get("status") == "provisional":
                slots += 3
            elif attempt.get("status") == "begun":
                if states == ["attempt_begun"]:
                    slots += 2
                elif len(states) == 2 and states[0] == "attempt_begun" and states[1] in measured_states:
                    slots += 1
        return slots

    def _persist_candidate(self, candidate: dict[str, Any]) -> None:
        """Publish a candidate before making it the process-local ledger state.

        If staging fails, the previous state remains active. Once atomic replace
        succeeds, retain the candidate even if directory fsync reports an error:
        publication durability is then uncertain, so rolling back in memory
        could replenish an entitlement already visible on disk.
        """
        self._verify_invariants(candidate)
        data = _canonical({**candidate, "ledger_digest": _digest(candidate)}) + b"\n"
        if len(data) > MAX_LEDGER_BYTES:
            raise GovernedLocalModelResourceError("ledger_size_bound_exceeded")
        reserved_receipts = self._unpublished_receipt_slots(candidate)
        if len(data) + reserved_receipts * MAX_RESOURCE_RECEIPT_BYTES > MAX_LEDGER_BYTES:
            raise GovernedLocalModelResourceError("ledger_future_receipt_capacity_exhausted")
        if os.name == "nt":
            # Preserve the ledger's existing Windows single-process writer
            # behavior; the descriptor-bound custody helper is POSIX-only.
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, name = tempfile.mkstemp(prefix=f".{self.path.name}.", dir=self.path.parent)
            try:
                with os.fdopen(fd, "wb") as stream:
                    stream.write(data); stream.flush(); os.fsync(stream.fileno())
                os.replace(name, self.path)
                self._state = candidate
                # Windows does not support opening a directory with os.open
                # for the POSIX directory-fsync step. The replacement is
                # atomic and the candidate file itself was flushed before it
                # became visible; keep the Windows single-process writer on
                # that platform's supported durability boundary.
            finally:
                if os.path.exists(name):
                    os.unlink(name)
            return
        try:
            durable = replace_private_bytes_with_status(
                self.path, data, max_bytes=MAX_LEDGER_BYTES)
        except PrivateFileCustodyError as exc:
            raise GovernedLocalModelResourceError("ledger_publication_failed") from exc
        # The descriptor-safe replace is the consumption commit point. Keep
        # candidate state even when directory fsync is uncertain so an error
        # cannot roll back an entitlement already visible to recovery.
        self._state = candidate
        if not durable:
            raise GovernedLocalModelResourceError("ledger_durability_uncertain")

    def _persist(self) -> None:
        self._persist_candidate(self._state)

    def _candidate(self) -> dict[str, Any]:
        return copy.deepcopy(self._state)

    def store_allocation(self, allocation: GovernedLocalModelResourceAllocation) -> None:
        with self._lock:
            if allocation.allocation_id in self._state["allocations"]: raise GovernedLocalModelResourceError("duplicate_allocation_id")
            candidate = self._candidate()
            candidate["allocations"][allocation.allocation_id] = allocation.to_dict()
            self._persist_candidate(candidate)

    def allocation(self, allocation_id: str) -> GovernedLocalModelResourceAllocation:
        try: value = self._state["allocations"][allocation_id]
        except KeyError as exc: raise GovernedLocalModelResourceError("allocation_not_stored") from exc
        return GovernedLocalModelResourceAllocation.from_mapping(value)

    def remaining_calls(self, allocation_id: str) -> int:
        with self._lock:
            allocation = self.allocation(allocation_id)
            used = sum(1 for value in self._state["attempts"].values()
                if value["allocation_id"] == allocation_id
                and value["status"] in {"provisional", "begun"})
            return allocation.resource_specific_bounds.max_calls_per_correlation - used

    def cpu_seconds_used(self, allocation_id: str) -> float:
        """Return measured CPU use plus reservations for unresolved attempts."""
        with self._lock:
            return self._cpu_seconds_used_locked(allocation_id)

    def _cpu_seconds_used_locked(self, allocation_id: str) -> float:
        allocation = self.allocation(allocation_id)
        ceiling = allocation.resource_specific_bounds.max_cpu_seconds_per_allocation
        if ceiling is None:
            return 0.0
        attempts = self._state["attempts"]
        receipts = self._state["receipts"]
        assert isinstance(attempts, Mapping) and isinstance(receipts, list)
        total = 0.0
        for attempt_id, attempt in attempts.items():
            if (not isinstance(attempt, Mapping)
                    or attempt.get("allocation_id") != allocation_id
                    or attempt.get("status") == "restored"):
                continue
            history = [receipt for receipt in receipts
                if isinstance(receipt, Mapping)
                and receipt.get("attempt_id") == attempt_id]
            measured = next((receipt for receipt in reversed(history)
                if receipt.get("state") == "reconciled"), None)
            measurement = (measured.get("resource_specific_measurement")
                if isinstance(measured, Mapping) else None)
            observation = (measurement.get("backend_resource_observation")
                if isinstance(measurement, Mapping) else None)
            if isinstance(observation, Mapping):
                user_cpu = observation.get("user_cpu_seconds")
                system_cpu = observation.get("system_cpu_seconds")
                if (isinstance(user_cpu, (int, float)) and not isinstance(user_cpu, bool)
                        and isinstance(system_cpu, (int, float))
                        and not isinstance(system_cpu, bool)):
                    total += float(user_cpu) + float(system_cpu)
                    continue
            reservation = attempt.get("cpu_budget_reservation_seconds")
            # Old or incomplete durable attempts cannot release capacity based
            # on an absent measurement; consume the full remaining ceiling.
            total += float(reservation) if reservation is not None else ceiling
        return total

    def remaining_cpu_seconds(self, allocation_id: str) -> float | None:
        """Return policy-bounded CPU capacity, or None when no ceiling exists."""
        with self._lock:
            ceiling = self.allocation(allocation_id).resource_specific_bounds.max_cpu_seconds_per_allocation
            if ceiling is None:
                return None
            return max(0.0, ceiling - self._cpu_seconds_used_locked(allocation_id))

    def snapshot_counts(self) -> tuple[int, int, int]:
        """Return non-mutating allocation, attempt, and receipt counts."""
        with self._lock:
            return (len(self._state["allocations"]), len(self._state["attempts"]),
                    len(self._state["receipts"]))

    def observation_snapshot(self) -> Mapping[str, object]:
        """Return sealed ledger identities for a read-only causal observer."""
        with self._lock:
            self._verify_invariants(self._state)
            body = self._body()
            allocations = body["allocations"]
            attempts = body["attempts"]
            receipts = body["receipts"]
            if (not isinstance(allocations, Mapping) or not isinstance(attempts, Mapping)
                    or not isinstance(receipts, (list, tuple))
                    or any(not isinstance(value, Mapping) for value in allocations.values())
                    or any(not isinstance(value, Mapping) for value in attempts.values())
                    or any(not isinstance(value, Mapping) for value in receipts)):
                raise GovernedLocalModelResourceError("invalid_read_only_ledger_snapshot")
            return {"schema": LEDGER_SCHEMA, "ledger_digest": _digest(body),
                    "allocations": tuple(allocations.values()),
                    "attempts": tuple({"attempt_id": key, **value} for key, value in attempts.items()),
                    "receipts": tuple(receipts)}


class GovernedLocalModelResourceAllocator:
    def __init__(self, *, policy: GovernedLocalModelResourcePolicy, ledger: GovernedLocalModelResourceLedger) -> None:
        self.policy = GovernedLocalModelResourcePolicy.from_mapping(policy.to_dict()); self.ledger = ledger

    @staticmethod
    def _principal(principal: CausalResourcePrincipal, authenticated: AuthenticatedRootPrincipalEvidence,
                   current: CurrentAuthenticatedRootPrincipalEvidence, now: str) -> None:
        if type(principal) is not CausalResourcePrincipal or type(authenticated) is not AuthenticatedRootPrincipalEvidence or type(current) is not CurrentAuthenticatedRootPrincipalEvidence:
            raise GovernedLocalModelResourceError("verifier_created_principal_evidence_required")
        try: CausalResourcePrincipalVerifier().verify(principal, current_time=now)
        except ValueError as exc: raise GovernedLocalModelResourceError(str(exc)) from exc
        if not (principal.principal_id == authenticated.principal_id == current.principal_id): raise GovernedLocalModelResourceError("principal_id_mismatch")
        if not (principal.binding_digest == authenticated.principal_binding_digest == current.principal_binding_digest): raise GovernedLocalModelResourceError("principal_binding_mismatch")
        if not (principal.issuer_id == authenticated.issuer_id == current.issuer_id): raise GovernedLocalModelResourceError("principal_issuer_mismatch")
        if principal.epoch != current.epoch or authenticated.provenance_digest != current.provenance_digest: raise GovernedLocalModelResourceError("principal_epoch_or_provenance_mismatch")
        if _time(now, "current_time") >= _time(current.registry_valid_until, "registry_valid_until"): raise GovernedLocalModelResourceError("currentness_stale")

    def _policy_current(self, policy: GovernedLocalModelResourcePolicy, now: str) -> None:
        exact = GovernedLocalModelResourcePolicy.from_mapping(policy.to_dict())
        if exact != self.policy: raise GovernedLocalModelResourceError("policy_substitution")
        instant = _time(now, "current_time")
        if instant < _time(exact.not_before, "policy_not_before"): raise GovernedLocalModelResourceError("policy_not_yet_valid")
        if instant >= _time(exact.valid_until, "policy_valid_until"): raise GovernedLocalModelResourceError("policy_expired")

    def validate_current(self, *, allocation: GovernedLocalModelResourceAllocation,
                         principal: CausalResourcePrincipal,
                         authenticated: AuthenticatedRootPrincipalEvidence,
                         current: CurrentAuthenticatedRootPrincipalEvidence,
                         policy: GovernedLocalModelResourcePolicy,
                         current_time: str
                         ) -> GovernedLocalModelResourceAllocation:
        """Verify current entitlement custody without consuming a call unit."""
        self._principal(principal, authenticated, current, current_time)
        self._policy_current(policy, current_time)
        exact = GovernedLocalModelResourceAllocation.from_mapping(allocation.to_dict())
        now = _time(current_time, "current_time")
        with self.ledger._lock:
            if exact != self.ledger.allocation(exact.allocation_id):
                raise GovernedLocalModelResourceError("allocation_substitution")
            if (exact.principal_id, exact.principal_binding_digest,
                    exact.principal_epoch) != (
                    principal.principal_id, principal.binding_digest,
                    principal.epoch):
                raise GovernedLocalModelResourceError("allocation_principal_mismatch")
            if (exact.policy_digest != policy.policy_digest
                    or exact.epoch != policy.epoch):
                raise GovernedLocalModelResourceError("allocation_policy_mismatch")
            if (now < _time(exact.validity.not_before, "allocation_not_before")
                    or now >= _time(exact.validity.not_after, "allocation_not_after")):
                raise GovernedLocalModelResourceError("allocation_expired")
        return exact

    def current_entitlement(self, *, allocation: GovernedLocalModelResourceAllocation,
                            principal: CausalResourcePrincipal,
                            authenticated: AuthenticatedRootPrincipalEvidence,
                            current: CurrentAuthenticatedRootPrincipalEvidence,
                            policy: GovernedLocalModelResourcePolicy,
                            current_time: str
                            ) -> tuple[GovernedLocalModelResourceAllocation, int]:
        """Read exact current allocation and remaining calls as one ledger snapshot."""
        with self.ledger._lock:
            exact = self.validate_current(allocation=allocation,
                principal=principal, authenticated=authenticated,
                current=current, policy=policy, current_time=current_time)
            return exact, self.ledger.remaining_calls(exact.allocation_id)

    def issue(self, *, principal: CausalResourcePrincipal, authenticated: AuthenticatedRootPrincipalEvidence,
              current: CurrentAuthenticatedRootPrincipalEvidence, requested_bounds: GovernedLocalModelResourceBounds,
              requested_not_before: str, requested_not_after: str, current_time: str) -> GovernedLocalModelResourceAllocation:
        self._principal(principal, authenticated, current, current_time); self._policy_current(self.policy, current_time)
        if not requested_bounds.is_within(self.policy.max_resource_specific_bounds):
            raise GovernedLocalModelResourceError("requested_bounds_exceed_policy")
        before = max(_time(requested_not_before, "requested_not_before"), _time(principal.issued_at, "issued_at"), _time(self.policy.not_before, "policy_not_before"))
        after = min(_time(requested_not_after, "requested_not_after"), _time(principal.expires_at, "expires_at"), _time(current.registry_valid_until, "registry_valid_until"), _time(self.policy.valid_until, "policy_valid_until"))
        now = _time(current_time, "current_time")
        if not before <= now < after: raise GovernedLocalModelResourceError("allocation_not_current")
        validity = GovernedLocalModelAllocationValidity(before.isoformat(timespec="seconds").replace("+00:00", "Z"), after.isoformat(timespec="seconds").replace("+00:00", "Z"), current.checked_at, current.registry_valid_until, self.policy.valid_until)
        body: dict[str, object] = {"principal_binding_digest": principal.binding_digest, "principal_id": principal.principal_id,
            "principal_epoch": principal.epoch, "resource_kind": RESOURCE_KIND, "resource_specific_bounds": requested_bounds.to_dict(),
            "validity": asdict(validity), "allocator_id": ALLOCATOR_ID, "epoch": self.policy.epoch, "policy_digest": self.policy.policy_digest}
        digest = _digest(body)
        allocation = GovernedLocalModelResourceAllocation.from_mapping({"allocation_id": "lmalloc-" + digest[:24], **body, "allocation_digest": digest})
        self.ledger.store_allocation(allocation); return allocation

    def final_gate(self, *, allocation: GovernedLocalModelResourceAllocation, principal: CausalResourcePrincipal,
                   authenticated: AuthenticatedRootPrincipalEvidence, current: CurrentAuthenticatedRootPrincipalEvidence,
                   policy: GovernedLocalModelResourcePolicy, current_time: str, durable_attempt_nonce: str,
                   requested_timeout_seconds: float | None = None,
                   max_backend_threads: int | None = None) -> str:
        exact = self.validate_current(allocation=allocation, principal=principal,
            authenticated=authenticated, current=current, policy=policy,
            current_time=current_time)
        now = _time(current_time, "current_time")
        if not isinstance(durable_attempt_nonce, str) or not durable_attempt_nonce: raise GovernedLocalModelResourceError("invalid_durable_attempt_nonce")
        attempt_id = "lmattempt-" + _digest({"allocation_digest": exact.allocation_digest, "durable_attempt_nonce": durable_attempt_nonce})[:32]
        cpu_reservation: float | None = None
        cpu_ceiling = exact.resource_specific_bounds.max_cpu_seconds_per_allocation
        if cpu_ceiling is not None:
            if (not isinstance(requested_timeout_seconds, (int, float))
                    or isinstance(requested_timeout_seconds, bool)
                    or not math.isfinite(requested_timeout_seconds)
                    or requested_timeout_seconds <= 0
                    or requested_timeout_seconds > exact.resource_specific_bounds.timeout_seconds
                    or not isinstance(max_backend_threads, int)
                    or isinstance(max_backend_threads, bool)
                    or not 1 <= max_backend_threads <= 256):
                raise GovernedLocalModelResourceError("cpu_budget_reservation_evidence_required")
            cpu_reservation = float(requested_timeout_seconds) * max_backend_threads
        with self.ledger._lock:
            if attempt_id in self.ledger._state["attempts"]: raise GovernedLocalModelResourceError("duplicate_attempt_id")
            if self.ledger.remaining_calls(exact.allocation_id) <= 0: raise GovernedLocalModelResourceError("call_entitlement_exhausted")
            if (cpu_reservation is not None and cpu_ceiling is not None
                    and self.ledger.cpu_seconds_used(exact.allocation_id) + cpu_reservation
                        > cpu_ceiling):
                raise GovernedLocalModelResourceError("cpu_seconds_entitlement_exhausted")
            candidate = self.ledger._candidate()
            attempt: dict[str, object] = {
                "allocation_id": exact.allocation_id, "status": "provisional"}
            if cpu_reservation is not None:
                attempt["cpu_budget_reservation_seconds"] = cpu_reservation
            candidate["attempts"][attempt_id] = attempt
            self.ledger._persist_candidate(candidate)
        return attempt_id

    def _append_receipt_candidate(self, candidate: dict[str, Any], *,
                                  allocation: GovernedLocalModelResourceAllocation,
                                  attempt_id: str, state: str, observed_at: str,
                                  measurement: Mapping[str, object],
                                  effect_receipt_digest: str | None = None
                                  ) -> GovernedLocalModelResourceConsumptionReceipt:
        attempts = candidate.get("attempts")
        receipts = candidate.get("receipts")
        attempt = attempts.get(attempt_id) if isinstance(attempts, dict) else None
        if (not isinstance(attempt, dict)
                or attempt.get("allocation_id") != allocation.allocation_id
                or not isinstance(receipts, list)):
            raise GovernedLocalModelResourceError("attempt_allocation_mismatch")
        prior = next((receipt["receipt_digest"] for receipt in reversed(receipts)
                      if isinstance(receipt, Mapping) and receipt.get("attempt_id") == attempt_id), None)
        body = {"allocation_digest": allocation.allocation_digest,
                "principal_binding_digest": allocation.principal_binding_digest,
                "attempt_id": attempt_id, "resource_specific_measurement": dict(measurement),
                "state": state, "observed_at": observed_at,
                "previous_receipt_digest": prior,
                "effect_receipt_digest": effect_receipt_digest}
        receipt_digest = _digest(body)
        receipt = GovernedLocalModelResourceConsumptionReceipt.from_mapping({
            "receipt_id": "lmresrec-" + receipt_digest[:24], **body,
            "receipt_digest": receipt_digest})
        if len(_canonical(receipt.to_dict())) > MAX_RESOURCE_RECEIPT_BYTES:
            raise GovernedLocalModelResourceError("receipt_size_bound_exceeded")
        receipts.append(receipt.to_dict())
        return receipt

    def _receipt(self, *, allocation: GovernedLocalModelResourceAllocation, attempt_id: str,
                 state: str, observed_at: str, measurement: Mapping[str, object],
                 effect_receipt_digest: str | None = None
                 ) -> GovernedLocalModelResourceConsumptionReceipt:
        with self.ledger._lock:
            candidate = self.ledger._candidate()
            receipt = self._append_receipt_candidate(candidate, allocation=allocation,
                attempt_id=attempt_id, state=state, observed_at=observed_at,
                measurement=measurement, effect_receipt_digest=effect_receipt_digest)
            self.ledger._persist_candidate(candidate)
            return receipt

    @staticmethod
    def measurement(allocation: GovernedLocalModelResourceAllocation, *, generation_attempted: bool,
                    call_units_consumed: int, generated_output_size_bytes: int | None = None,
                    returned_output_size_bytes: int | None = None, output_truncated: bool = False,
                    latency_ms: int | None = None, invocation_outcome: str,
                    backend_resource_observation: Mapping[str, object] | None = None
                    ) -> Mapping[str, object]:
        measurement: dict[str, object] = {
                "generation_attempted": generation_attempted, "call_units_consumed": call_units_consumed,
                "generated_output_size_bytes": generated_output_size_bytes, "returned_output_size_bytes": returned_output_size_bytes,
                "output_truncated": output_truncated, "latency_ms": latency_ms,
                "configured_bounds": allocation.resource_specific_bounds.to_dict(), "invocation_outcome": invocation_outcome,
                "actual_token_count": None}
        if backend_resource_observation is not None:
            measurement["backend_resource_observation"] = dict(backend_resource_observation)
        return measurement

    def record_backend_entry(self, allocation: GovernedLocalModelResourceAllocation,
                             attempt_id: str, *, observed_at: str
                             ) -> GovernedLocalModelResourceConsumptionReceipt:
        with self.ledger._lock:
            candidate = self.ledger._candidate()
            attempt = candidate["attempts"].get(attempt_id)
            if (not isinstance(attempt, dict)
                    or attempt.get("allocation_id") != allocation.allocation_id):
                raise GovernedLocalModelResourceError("attempt_allocation_mismatch")
            if attempt.get("status") != "provisional":
                raise GovernedLocalModelResourceError("backend_entry_transition_invalid")
            attempt["status"] = "begun"
            measurement = self.measurement(allocation, generation_attempted=True,
                call_units_consumed=1, invocation_outcome="backend_entry")
            receipt = self._append_receipt_candidate(candidate, allocation=allocation,
                attempt_id=attempt_id, state="attempt_begun", observed_at=observed_at,
                measurement=measurement)
            self.ledger._persist_candidate(candidate)
            return receipt

    def reconcile_not_begun(self, allocation: GovernedLocalModelResourceAllocation,
                             attempt_id: str, *, observed_at: str,
                             invocation_outcome: str = "serving_guard_rejected"
                             ) -> GovernedLocalModelResourceConsumptionReceipt:
        if invocation_outcome not in {
                "serving_guard_rejected", "recovered_before_backend_entry"}:
            raise GovernedLocalModelResourceError(
                "invalid_not_begun_invocation_outcome")
        with self.ledger._lock:
            candidate = self.ledger._candidate()
            attempt = candidate["attempts"].get(attempt_id)
            if (not isinstance(attempt, dict)
                    or attempt.get("allocation_id") != allocation.allocation_id):
                raise GovernedLocalModelResourceError("attempt_allocation_mismatch")
            if attempt.get("status") != "provisional":
                raise GovernedLocalModelResourceError("backend_entry_already_recorded")
            attempt["status"] = "restored"
            measurement = self.measurement(allocation, generation_attempted=False,
                call_units_consumed=0, invocation_outcome=invocation_outcome)
            receipt = self._append_receipt_candidate(candidate, allocation=allocation,
                attempt_id=attempt_id, state="attempted_not_begun", observed_at=observed_at,
                measurement=measurement)
            self.ledger._persist_candidate(candidate)
            return receipt

    def _recover_orphaned_provisional_attempts(
            self, allocation: GovernedLocalModelResourceAllocation, *,
            observed_at: str
            ) -> tuple[GovernedLocalModelResourceConsumptionReceipt, ...]:
        """Restore attempts proven not to have entered a backend after restart.

        Call only while the provisioning owner holds exclusive process custody
        of this ledger. ``provisional`` is durably published before any backend
        entry; the transition to ``begun`` and its receipt are one ledger
        publication, so a surviving provisional attempt cannot have executed
        model inference.
        """
        exact = GovernedLocalModelResourceAllocation.from_mapping(
            allocation.to_dict())
        with self.ledger._lock:
            if self.ledger.allocation(exact.allocation_id) != exact:
                raise GovernedLocalModelResourceError("allocation_substitution")
            attempt_ids = tuple(sorted(attempt_id for attempt_id, attempt
                in self.ledger._state["attempts"].items()
                if isinstance(attempt, Mapping)
                and attempt.get("allocation_id") == exact.allocation_id
                and attempt.get("status") == "provisional"))
            return tuple(self.reconcile_not_begun(exact, attempt_id,
                observed_at=observed_at,
                invocation_outcome="recovered_before_backend_entry")
                for attempt_id in attempt_ids)

    def append_receipt(self, allocation: GovernedLocalModelResourceAllocation, attempt_id: str, *,
                       state: str, observed_at: str, measurement: Mapping[str, object],
                       effect_receipt_digest: str | None = None
                       ) -> GovernedLocalModelResourceConsumptionReceipt:
        if state == "attempted_not_begun":
            raise GovernedLocalModelResourceError("use_reconcile_not_begun")
        if (measurement.get("generation_attempted") is not True
                or measurement.get("call_units_consumed") != 1):
            raise GovernedLocalModelResourceError("post_entry_consumption_required")
        with self.ledger._lock:
            candidate = self.ledger._candidate()
            attempt = candidate["attempts"].get(attempt_id)
            if (not isinstance(attempt, dict) or attempt.get("status") != "begun"):
                raise GovernedLocalModelResourceError("backend_entry_required")
            receipt = self._append_receipt_candidate(candidate, allocation=allocation,
                attempt_id=attempt_id, state=state, observed_at=observed_at,
                measurement=measurement, effect_receipt_digest=effect_receipt_digest)
            self.ledger._persist_candidate(candidate)
            return receipt


__all__ = ["ALLOCATOR_ID", "MAX_LEDGER_BYTES", "MAX_RESOURCE_RECEIPT_BYTES", "RESOURCE_KIND", "GovernedLocalModelAllocationValidity",
 "GovernedLocalModelResourceAllocation", "GovernedLocalModelResourceAllocator", "GovernedLocalModelResourceBounds",
 "GovernedLocalModelResourceConsumptionReceipt", "GovernedLocalModelResourceError", "GovernedLocalModelResourceLedger",
 "GovernedLocalModelResourceLedgerObservation",
 "GovernedLocalModelResourcePolicy"]
