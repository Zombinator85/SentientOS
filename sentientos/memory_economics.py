from __future__ import annotations

import datetime
import hashlib
import json
from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import Iterable, Mapping, Sequence

from sentientos.governance.intentional_forgetting import (
    DEFAULT_LOG_PATH as DEFAULT_FORGET_LOG,
    build_forget_pressure_snapshot,
)
from sentientos.introspection.spine import DEFAULT_LOG_PATH, EventType, emit_introspection_event


class MemoryClass(str, Enum):
    EPHEMERAL = "EPHEMERAL"
    WORKING = "WORKING"
    CONTEXTUAL = "CONTEXTUAL"
    STRUCTURAL = "STRUCTURAL"
    AUDIT = "AUDIT"
    PROOF = "PROOF"


MAX_MEMORY_ECONOMICS_ENTRIES = 4096
MEMORY_OVERFLOW_SEMANTICS = "demote_to_lower_class_then_evict"


def _freeze(value: object) -> object:
    if isinstance(value, Mapping):
        return MappingProxyType({key: _freeze(item)
            for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(item) for item in value)
    return value


def _thaw(value: object) -> object:
    if isinstance(value, Mapping):
        return {key: _thaw(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_thaw(item) for item in value]
    return value


@dataclass(frozen=True)
class MemoryClassPolicy:
    """Retention and handling policy for one memory class."""

    retention_days: int
    eviction_priority: int
    compressibility: str
    redaction_rules: tuple[str, ...]
    demotion_protected: bool = False

    def __post_init__(self) -> None:
        if type(self.retention_days) is not int or self.retention_days < 0:
            raise ValueError("retention_days_invalid")
        if type(self.eviction_priority) is not int:
            raise ValueError("eviction_priority_invalid")
        if not isinstance(self.compressibility, str) or not self.compressibility.strip():
            raise ValueError("compressibility_invalid")
        if (not isinstance(self.redaction_rules, (list, tuple))
                or any(not isinstance(rule, str) or not rule.strip()
                    for rule in self.redaction_rules)):
            raise ValueError("redaction_rules_invalid")
        if type(self.demotion_protected) is not bool:
            raise ValueError("demotion_protected_invalid")
        object.__setattr__(self, "redaction_rules", tuple(self.redaction_rules))

    def to_dict(self) -> dict[str, object]:
        return {
            "retention_days": self.retention_days,
            "eviction_priority": self.eviction_priority,
            "compressibility": self.compressibility,
            "redaction_rules": list(self.redaction_rules),
            "demotion_protected": self.demotion_protected,
        }


@dataclass(frozen=True)
class MemoryBudget:
    global_budget: int
    per_class_caps: Mapping[MemoryClass, int]
    overflow_semantics: str

    def __post_init__(self) -> None:
        if type(self.global_budget) is not int or self.global_budget < 0:
            raise ValueError("global_memory_budget_invalid")
        if not isinstance(self.per_class_caps, Mapping):
            raise ValueError("per_class_memory_caps_invalid")
        if any(not isinstance(key, MemoryClass)
                or type(value) is not int or value < 0
                for key, value in self.per_class_caps.items()):
            raise ValueError("per_class_memory_caps_invalid")
        if (not isinstance(self.overflow_semantics, str)
                or self.overflow_semantics != MEMORY_OVERFLOW_SEMANTICS):
            raise ValueError("memory_overflow_semantics_invalid")
        object.__setattr__(self, "per_class_caps", _freeze(self.per_class_caps))

    def to_dict(self) -> dict[str, object]:
        return {
            "global_budget": self.global_budget,
            "per_class_caps": {key.value: value for key, value in self.per_class_caps.items()},
            "overflow_semantics": self.overflow_semantics,
        }


@dataclass(frozen=True)
class PressureTier:
    """One bounded pressure policy; forced demotions are a per-cycle total."""

    name: str
    min_active_pressure: int
    retention_cost_multiplier: float
    decay_multiplier: float
    forced_demotion_batch: int

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "min_active_pressure": self.min_active_pressure,
            "retention_cost_multiplier": self.retention_cost_multiplier,
            "decay_multiplier": self.decay_multiplier,
            "forced_demotion_batch": self.forced_demotion_batch,
        }


@dataclass(frozen=True)
class MemoryEconomicPlan:
    simulation_only: bool
    budget: MemoryBudget
    usage_by_class: Mapping[MemoryClass, int]
    overage_by_class: Mapping[MemoryClass, int]
    unresolved_overage_by_class: Mapping[MemoryClass, int]
    global_overage: int
    unresolved_global_overage: int
    retention_evaluation_at: str | None
    retention_unknown_age_count: int
    pressure_snapshot: Mapping[str, object]
    pressure_tier: PressureTier
    planned_demotions: tuple[Mapping[str, object], ...]
    planned_evictions: tuple[Mapping[str, object], ...]
    plan_hash: str

    def __post_init__(self) -> None:
        for field_name in (
                "usage_by_class", "overage_by_class",
                "unresolved_overage_by_class", "pressure_snapshot",
                "planned_demotions", "planned_evictions"):
            object.__setattr__(self, field_name,
                _freeze(getattr(self, field_name)))

    def to_dict(self) -> dict[str, object]:
        return {
            "simulation_only": self.simulation_only,
            "budget": self.budget.to_dict(),
            "usage_by_class": {key.value: value for key, value in self.usage_by_class.items()},
            "overage_by_class": {key.value: value for key, value in self.overage_by_class.items()},
            "unresolved_overage_by_class": {key.value: value
                for key, value in self.unresolved_overage_by_class.items()},
            "global_overage": self.global_overage,
            "unresolved_global_overage": self.unresolved_global_overage,
            "retention_evaluation_at": self.retention_evaluation_at,
            "retention_unknown_age_count": self.retention_unknown_age_count,
            "pressure_snapshot": _thaw(self.pressure_snapshot),
            "pressure_tier": self.pressure_tier.to_dict(),
            "planned_demotions": _thaw(self.planned_demotions),
            "planned_evictions": _thaw(self.planned_evictions),
            "plan_hash": self.plan_hash,
        }


DEFAULT_CLASS_POLICIES: dict[MemoryClass, MemoryClassPolicy] = {
    MemoryClass.EPHEMERAL: MemoryClassPolicy(
        retention_days=1,
        eviction_priority=100,
        compressibility="lossy",
        redaction_rules=("secrets", "credentials", "raw_input"),
    ),
    MemoryClass.WORKING: MemoryClassPolicy(
        retention_days=7,
        eviction_priority=90,
        compressibility="summary",
        redaction_rules=("personally_identifying", "session_only"),
    ),
    MemoryClass.CONTEXTUAL: MemoryClassPolicy(
        retention_days=30,
        eviction_priority=70,
        compressibility="summary",
        redaction_rules=("session_only",),
    ),
    MemoryClass.STRUCTURAL: MemoryClassPolicy(
        retention_days=180,
        eviction_priority=50,
        compressibility="lossless",
        redaction_rules=("policy_sensitive",),
    ),
    MemoryClass.AUDIT: MemoryClassPolicy(
        retention_days=365,
        eviction_priority=20,
        compressibility="lossless",
        redaction_rules=("audit_salt", "privacy_lane"),
    ),
    MemoryClass.PROOF: MemoryClassPolicy(
        retention_days=3650,
        eviction_priority=10,
        compressibility="immutable",
        redaction_rules=("sealed",),
        demotion_protected=True,
    ),
}

DEFAULT_BUDGET = MemoryBudget(
    global_budget=1000,
    per_class_caps={
        MemoryClass.EPHEMERAL: 100,
        MemoryClass.WORKING: 150,
        MemoryClass.CONTEXTUAL: 300,
        MemoryClass.STRUCTURAL: 200,
        MemoryClass.AUDIT: 150,
        MemoryClass.PROOF: 100,
    },
    overflow_semantics=MEMORY_OVERFLOW_SEMANTICS,
)

PRESSURE_TIERS: tuple[PressureTier, ...] = (
    PressureTier(
        name="quiet",
        min_active_pressure=0,
        retention_cost_multiplier=1.0,
        decay_multiplier=1.0,
        forced_demotion_batch=0,
    ),
    PressureTier(
        name="elevated",
        min_active_pressure=5,
        retention_cost_multiplier=1.25,
        decay_multiplier=1.1,
        forced_demotion_batch=1,
    ),
    PressureTier(
        name="high",
        min_active_pressure=10,
        retention_cost_multiplier=1.5,
        decay_multiplier=1.25,
        forced_demotion_batch=2,
    ),
    PressureTier(
        name="critical",
        min_active_pressure=20,
        retention_cost_multiplier=2.0,
        decay_multiplier=1.5,
        forced_demotion_batch=3,
    ),
)

_DEMOTION_ORDER = (
    MemoryClass.PROOF,
    MemoryClass.AUDIT,
    MemoryClass.STRUCTURAL,
    MemoryClass.CONTEXTUAL,
    MemoryClass.WORKING,
    MemoryClass.EPHEMERAL,
)


def classify_memory(entry: Mapping[str, object]) -> MemoryClass:
    raw_tags = entry.get("tags", [])
    tags = (
        {str(tag).lower() for tag in raw_tags if tag}
        if isinstance(raw_tags, (list, tuple, set, frozenset))
        else set()
    )
    category = str(entry.get("category", "")).lower()
    source = str(entry.get("source", "")).lower()
    if tags.intersection({"proof", "attestation", "evidence"}) or "proof" in source:
        return MemoryClass.PROOF
    if tags.intersection({"audit", "audit_log", "audit_trail"}) or "audit" in source:
        return MemoryClass.AUDIT
    if tags.intersection({"structural", "policy", "doctrine", "invariant", "schema"}) or category in {
        "goal",
        "insight",
    }:
        return MemoryClass.STRUCTURAL
    if tags.intersection({"working", "scratch", "scratchpad"}) or category == "event":
        return MemoryClass.WORKING
    if tags.intersection({"ephemeral", "transient", "temp"}) or category == "dream":
        return MemoryClass.EPHEMERAL
    return MemoryClass.CONTEXTUAL


def select_pressure_tier(snapshot: Mapping[str, object]) -> PressureTier:
    total_active = _int_or_default(snapshot.get("total_active_pressure"), default=0)
    # The snapshot contract is boolean: truthy malformed values must not turn
    # into a critical-pressure memory-demotion proposal.
    overload = snapshot.get("overload") is True
    tiers = sorted(PRESSURE_TIERS, key=lambda tier: tier.min_active_pressure, reverse=True)
    for tier in tiers:
        if total_active >= tier.min_active_pressure:
            chosen = tier
            break
    else:
        chosen = PRESSURE_TIERS[0]
    if overload and chosen.name != "critical":
        for tier in tiers:
            if tier.name == "critical":
                return tier
    return chosen


def simulate_memory_economics(
    entries: Sequence[Mapping[str, object]],
    *,
    budget: MemoryBudget | None = None,
    class_policies: Mapping[MemoryClass, MemoryClassPolicy] | None = None,
    pressure_snapshot: Mapping[str, object] | None = None,
    retention_evaluation_at: datetime.datetime | str | None = None,
    pressure_log_path: str | None = None,
    emit_introspection: bool = True,
    introspection_path: str | None = None,
) -> MemoryEconomicPlan:
    """Return a read-only memory plan; never applies demotions or evictions.

    Retention expiry is evaluated only when an explicit timezone-aware
    ``retention_evaluation_at`` is supplied. Entries with missing or invalid
    timestamps remain eligible and are counted as unknown-age evidence. The
    input is bounded to 4,096 records with unique, non-empty string IDs.
    """
    if (not isinstance(entries, Sequence)
            or isinstance(entries, (str, bytes, bytearray))):
        raise ValueError("memory_economics_entries_invalid")
    if len(entries) > MAX_MEMORY_ECONOMICS_ENTRIES:
        raise ValueError("memory_economics_entry_count_exceeded")
    seen_entry_ids: set[str] = set()
    for entry in entries:
        entry_id = entry.get("id") if isinstance(entry, Mapping) else None
        if (not isinstance(entry_id, str) or not entry_id.strip()
                or len(entry_id) > 512 or entry_id in seen_entry_ids):
            raise ValueError("memory_economics_entry_identity_invalid")
        seen_entry_ids.add(entry_id)
    if class_policies is not None and not isinstance(class_policies, Mapping):
        raise ValueError("memory_class_policies_invalid")
    overrides = dict(class_policies or {})
    if any(not isinstance(key, MemoryClass)
            or not isinstance(value, MemoryClassPolicy)
            for key, value in overrides.items()):
        raise ValueError("memory_class_policies_invalid")
    policy_map = {**DEFAULT_CLASS_POLICIES, **overrides}
    budget = budget or DEFAULT_BUDGET
    if pressure_snapshot is None:
        log_path = pressure_log_path or str(DEFAULT_FORGET_LOG)
        pressure_snapshot = build_forget_pressure_snapshot(log_path)
    pressure_snapshot = dict(pressure_snapshot)
    tier = select_pressure_tier(pressure_snapshot)
    entries_by_class: dict[MemoryClass, list[Mapping[str, object]]] = {
        cls: [] for cls in MemoryClass
    }
    for entry in entries:
        entries_by_class[classify_memory(entry)].append(entry)
    usage_by_class = {cls: len(items) for cls, items in entries_by_class.items()}
    retention_instant = _normalize_retention_instant(retention_evaluation_at)
    retention_timestamp = (retention_instant.isoformat()
        .replace("+00:00", "Z") if retention_instant is not None else None)
    expired_entries: list[tuple[MemoryClass, Mapping[str, object]]] = []
    retention_unknown_age_count = 0
    if retention_instant is not None:
        for cls, class_entries in entries_by_class.items():
            retention_days = policy_map[cls].retention_days
            cutoff = retention_instant - datetime.timedelta(days=retention_days)
            for entry in class_entries:
                observed_at = _parse_retention_timestamp(entry.get("timestamp"))
                if observed_at is None:
                    retention_unknown_age_count += 1
                elif observed_at <= cutoff:
                    expired_entries.append((cls, entry))
    expired_ids = {str(entry.get("id", "")) for _, entry in expired_entries}
    expired_count_by_class = {cls: sum(1 for expired_cls, _ in expired_entries
        if expired_cls == cls) for cls in MemoryClass}
    active_usage_by_class = {cls: usage_by_class[cls] - expired_count_by_class[cls]
        for cls in MemoryClass}
    overage_by_class = {
        cls: max(0, active_usage_by_class[cls] - budget.per_class_caps.get(cls, 0))
        for cls in MemoryClass
    }
    total_usage = sum(active_usage_by_class.values())
    global_overage = max(0, total_usage - budget.global_budget)

    planned_demotions: list[dict[str, object]] = []
    planned_evictions: list[dict[str, object]] = _plan_evictions(
        expired_entries, len(expired_entries), reason="retention_expired")

    for cls in _DEMOTION_ORDER:
        if overage_by_class.get(cls, 0) <= 0:
            continue
        candidates = [entry for entry in _ordered_candidates(
            entries_by_class.get(cls, []))
            if str(entry.get("id", "")) not in expired_ids]
        demote_count = overage_by_class.get(cls, 0)
        planned_demotions.extend(
            _plan_moves(candidates, cls, policy_map, demote_count, reason="class_budget")
        )

    if tier.forced_demotion_batch > 0:
        already_planned_ids = {row["id"] for row in planned_demotions}
        remaining = tier.forced_demotion_batch
        for cls in _DEMOTION_ORDER:
            if cls == MemoryClass.PROOF or remaining <= 0:
                continue
            candidates = [entry for entry in _ordered_candidates(
                entries_by_class.get(cls, []))
                if str(entry.get("id", "")) not in already_planned_ids
                    and str(entry.get("id", "")) not in expired_ids]
            moves = _plan_moves(candidates, cls, policy_map, remaining,
                reason="pressure_escalation")
            planned_demotions.extend(moves)
            already_planned_ids.update(row["id"] for row in moves)
            remaining -= len(moves)

    if global_overage > 0:
        demoted_ids = {row["id"] for row in planned_demotions}
        eviction_candidates = [
            (cls, entry) for cls, entry in _ordered_global_candidates(
                entries_by_class, policy_map)
            if str(entry.get("id", "")) not in demoted_ids
                and str(entry.get("id", "")) not in expired_ids]
        planned_evictions.extend(
            _plan_evictions(eviction_candidates,
                max(0, global_overage), reason="global_budget")
        )
    planned_global_evictions = sum(row["reason"] == "global_budget"
        for row in planned_evictions)
    unresolved_global_overage = max(0,
        global_overage - planned_global_evictions)
    projected_usage = dict(usage_by_class)
    for eviction in planned_evictions:
        projected_usage[MemoryClass(eviction["from_class"])] -= 1
    for move in planned_demotions:
        source_class = MemoryClass(move["from_class"])
        target_class = MemoryClass(move["to_class"])
        projected_usage[source_class] -= 1
        projected_usage[target_class] += 1
    unresolved_overage_by_class = {
        cls: max(0, projected_usage[cls] - budget.per_class_caps.get(cls, 0))
        for cls in MemoryClass
    }

    plan_payload = {
        "simulation_only": True,
        "budget": budget.to_dict(),
        "usage_by_class": {key.value: value for key, value in usage_by_class.items()},
        "overage_by_class": {key.value: value for key, value in overage_by_class.items()},
        "unresolved_overage_by_class": {key.value: value
            for key, value in unresolved_overage_by_class.items()},
        "global_overage": global_overage,
        "unresolved_global_overage": unresolved_global_overage,
        "retention_evaluation_at": retention_timestamp,
        "retention_unknown_age_count": retention_unknown_age_count,
        "pressure_snapshot": dict(pressure_snapshot),
        "pressure_tier": tier.to_dict(),
        "planned_demotions": [dict(item) for item in planned_demotions],
        "planned_evictions": [dict(item) for item in planned_evictions],
    }
    plan_hash = _hash_payload(plan_payload)
    plan = MemoryEconomicPlan(
        simulation_only=True,
        budget=budget,
        usage_by_class=usage_by_class,
        overage_by_class=overage_by_class,
        unresolved_overage_by_class=unresolved_overage_by_class,
        global_overage=global_overage,
        unresolved_global_overage=unresolved_global_overage,
        retention_evaluation_at=retention_timestamp,
        retention_unknown_age_count=retention_unknown_age_count,
        pressure_snapshot=pressure_snapshot,
        pressure_tier=tier,
        planned_demotions=tuple(planned_demotions),
        planned_evictions=tuple(planned_evictions),
        plan_hash=plan_hash,
    )
    if emit_introspection:
        emit_introspection_event(
            event_type=EventType.MEMORY_ECONOMICS,
            phase="memory",
            summary="Memory economics simulation emitted.",
            metadata={
                "plan_hash": plan_hash,
                "global_overage": global_overage,
                "unresolved_global_overage": unresolved_global_overage,
                "retention_evaluation_at": retention_timestamp,
                "retention_unknown_age_count": retention_unknown_age_count,
                "pressure_tier": tier.name,
                "planned_demotions": len(planned_demotions),
                "planned_evictions": len(planned_evictions),
                "unresolved_overage_by_class": {key.value: value
                    for key, value in unresolved_overage_by_class.items()},
                "retention_cost_multiplier": tier.retention_cost_multiplier,
                "decay_multiplier": tier.decay_multiplier,
            },
            linked_artifact_ids=[plan_hash],
            path=introspection_path or DEFAULT_LOG_PATH,
        )
    return plan


def _ordered_candidates(entries: Iterable[Mapping[str, object]]) -> list[Mapping[str, object]]:
    return sorted(entries, key=lambda item: (_parse_timestamp(item.get("timestamp")), str(item.get("id", ""))))


def _ordered_global_candidates(
    entries_by_class: Mapping[MemoryClass, Sequence[Mapping[str, object]]],
    policies: Mapping[MemoryClass, MemoryClassPolicy],
) -> list[tuple[MemoryClass, Mapping[str, object]]]:
    weighted: list[tuple[int, datetime.datetime, str, MemoryClass, Mapping[str, object]]] = []
    for cls, entries in entries_by_class.items():
        policy = policies.get(cls)
        priority = policy.eviction_priority if policy else 0
        for entry in entries:
            weighted.append(
                (
                    priority,
                    _parse_timestamp(entry.get("timestamp")),
                    str(entry.get("id", "")),
                    cls,
                    entry,
                )
            )
    # Larger policy priorities mean "evict sooner"; within one priority,
    # preserve newer records by selecting the oldest first and use ascending
    # IDs as a stable tie-breaker.
    weighted.sort(key=lambda item: (-item[0], item[1], item[2]))
    return [(cls, entry) for _, _, _, cls, entry in weighted]


def _plan_moves(
    candidates: Sequence[Mapping[str, object]],
    source_class: MemoryClass,
    policies: Mapping[MemoryClass, MemoryClassPolicy],
    count: int,
    *,
    reason: str,
) -> list[dict[str, object]]:
    if count <= 0:
        return []
    if policies.get(source_class, MemoryClassPolicy(0, 0, "", ())).demotion_protected:
        return []
    target_class = _next_class(source_class)
    if target_class is None:
        return []
    moves: list[dict[str, object]] = []
    for entry in candidates[:count]:
        moves.append(
            {
                "id": str(entry.get("id", "")),
                "from_class": source_class.value,
                "to_class": target_class.value,
                "reason": reason,
            }
        )
    return moves


def _plan_evictions(
    candidates: Sequence[tuple[MemoryClass, Mapping[str, object]]],
    count: int,
    *,
    reason: str,
) -> list[dict[str, object]]:
    planned: list[dict[str, object]] = []
    for cls, entry in candidates[:count]:
        planned.append(
            {
                "id": str(entry.get("id", "")),
                "from_class": cls.value,
                "reason": reason,
            }
        )
    return planned


def _int_or_default(value: object, *, default: int) -> int:
    if not isinstance(value, (int, float, str)):
        return default
    try:
        return int(value)
    except (OverflowError, ValueError):
        return default


def _next_class(source_class: MemoryClass) -> MemoryClass | None:
    for idx, cls in enumerate(_DEMOTION_ORDER):
        if cls == source_class:
            if idx + 1 < len(_DEMOTION_ORDER):
                return _DEMOTION_ORDER[idx + 1]
            return None
    return None


def _parse_timestamp(value: object) -> datetime.datetime:
    if isinstance(value, datetime.datetime):
        return value if value.tzinfo else value.replace(tzinfo=datetime.timezone.utc)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        try:
            return datetime.datetime.fromtimestamp(float(value), tz=datetime.timezone.utc)
        except (OverflowError, OSError, ValueError):
            return datetime.datetime.fromtimestamp(0, tz=datetime.timezone.utc)
    if isinstance(value, str):
        try:
            ts = datetime.datetime.fromisoformat(value)
            return ts if ts.tzinfo else ts.replace(tzinfo=datetime.timezone.utc)
        except ValueError:
            return datetime.datetime.fromtimestamp(0, tz=datetime.timezone.utc)
    return datetime.datetime.fromtimestamp(0, tz=datetime.timezone.utc)


def _normalize_retention_instant(
    value: datetime.datetime | str | None,
) -> datetime.datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime.datetime):
        instant = value
    elif isinstance(value, str):
        try:
            instant = datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("retention_evaluation_at_invalid") from exc
    else:
        raise ValueError("retention_evaluation_at_invalid")
    if instant.tzinfo is None or instant.utcoffset() is None:
        raise ValueError("retention_evaluation_at_must_be_timezone_aware")
    return instant.astimezone(datetime.timezone.utc)


def _parse_retention_timestamp(value: object) -> datetime.datetime | None:
    if isinstance(value, datetime.datetime):
        try:
            if value.tzinfo is None or value.utcoffset() is None:
                return None
            return value.astimezone(datetime.timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        try:
            return datetime.datetime.fromtimestamp(float(value),
                tz=datetime.timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    if isinstance(value, str):
        try:
            parsed = datetime.datetime.fromisoformat(
                value.replace("Z", "+00:00"))
            if parsed.tzinfo is None or parsed.utcoffset() is None:
                return None
            return parsed.astimezone(datetime.timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    return None


def _hash_payload(payload: Mapping[str, object]) -> str:
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


__all__ = [
    "MemoryClass",
    "MemoryClassPolicy",
    "MemoryBudget",
    "MemoryEconomicPlan",
    "PressureTier",
    "classify_memory",
    "simulate_memory_economics",
]
