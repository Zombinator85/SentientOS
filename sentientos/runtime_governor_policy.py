"""Pure policy inputs and arbitration used by RuntimeGovernor and bounded checking."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True)
class ActionProfile:
    action_class: str
    priority: int
    family: str
    local_safety: bool
    deferrable: bool


DEFAULT_RUNTIME_GOVERNOR_POLICY: Mapping[str, int] = MappingProxyType({
    "contention_limit": 24,
    "recovery_reserved_slots": 4,
    "warn_low_priority_limit": 8,
    "storm_federated_limit": 2,
})

DEFAULT_RUNTIME_GOVERNOR_ACTION_PROFILES: Mapping[str, ActionProfile] = MappingProxyType({
    "restart_daemon": ActionProfile("restart_daemon", priority=0, family="recovery", local_safety=True, deferrable=False),
    "repair_action": ActionProfile("repair_action", priority=1, family="recovery", local_safety=True, deferrable=False),
    "federated_control": ActionProfile("federated_control", priority=2, family="federated", local_safety=False, deferrable=True),
    "control_plane_task": ActionProfile("control_plane_task", priority=3, family="control_plane", local_safety=False, deferrable=True),
    "local_model_inference": ActionProfile("local_model_inference", priority=3, family="local_model", local_safety=True, deferrable=True),
    "local_model_serving": ActionProfile("local_model_serving", priority=3, family="local_model", local_safety=True, deferrable=True),
    "local_model_resource_release": ActionProfile("local_model_resource_release", priority=0, family="local_model", local_safety=True, deferrable=False),
    "amendment_apply": ActionProfile("amendment_apply", priority=4, family="amendment", local_safety=False, deferrable=True),
    "unknown": ActionProfile("unknown", priority=5, family="unknown", local_safety=False, deferrable=True),
})


def evaluate_runtime_arbitration(
    *,
    family: str,
    priority: int,
    deferrable: bool,
    scope: str,
    pressure_warn: bool,
    pressure_block: bool,
    total: int,
    low_priority_count: int,
    federated_count: int,
    critical_storm: bool,
    contention_limit: int,
    recovery_reserved_slots: int,
    warn_low_priority_limit: int,
    storm_federated_limit: int,
) -> tuple[str, bool, int]:
    """Return decision reason, block flag, and precedence for one arbitration state."""
    reason = "arbitration_nominal"
    blocks = False
    precedence = 40
    if pressure_block and scope == "federated" and deferrable:
        reason, blocks, precedence = "deferred_for_local_safety_under_pressure", True, 90
    elif pressure_warn and priority >= 3 and low_priority_count >= warn_low_priority_limit:
        reason, blocks, precedence = "deferred_low_priority_under_pressure", True, 50
    elif (
        (pressure_warn or critical_storm)
        and family == "federated"
        and federated_count >= storm_federated_limit
    ):
        reason, blocks, precedence = "deferred_federated_under_storm", True, 80
    elif family != "recovery":
        remaining = max(0, contention_limit - total)
        if remaining <= recovery_reserved_slots:
            reason, blocks, precedence = "deferred_reserved_for_recovery", True, 60
    if reason == "arbitration_nominal":
        if family == "recovery" and (pressure_warn or critical_storm):
            reason, blocks, precedence = "allowed_recovery_precedence", False, 65
        elif total >= contention_limit and deferrable:
            reason, blocks, precedence = "deferred_contention_limit", True, 45
        elif total >= contention_limit and not deferrable:
            reason, blocks, precedence = "allowed_recovery_contention_override", False, 65
    return reason, blocks, precedence
