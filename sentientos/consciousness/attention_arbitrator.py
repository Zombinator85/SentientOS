# NOTE:
# This module is part of the Consciousness Layer scaffolding.
# It does not perform autonomous execution.
# All operations must be driven by explicit orchestrator calls.
# Guardrails and covenant autoalignment remain authoritative.
"""Deterministic attention arbitrator scaffolding.

This module tracks arbitration inputs for the Consciousness Layer described in
``docs/CONSCIOUSNESS_LAYER.md``. It preserves the previous lightweight
structures while exposing the ``run_cycle`` hook expected by the runtime
wiring.
"""
from __future__ import annotations

import copy
import logging
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional, Tuple

from sentientos.daemons import pulse_bus
from sentientos.glow.self_state import load as load_self_state
from sentientos.integrity import covenant_autoalign
from sentientos.consciousness.cognitive_posture import (
    derive_cognitive_posture,
    normalize_cognitive_posture,
)

logger = logging.getLogger(__name__)

ALLOWED_EVENT_ORIGINS = {"local", "system", "peer", "reflection", "sensor"}
PRIORITY_ORDER = {
    "urgent": 0,
    "high": 1,
    "normal": 2,
    "low": 3,
}
INTERNAL_PRIORITY_ORDER = {
    "critical": -2.0,
    "elevated": -1.0,
    "baseline": 0.0,
    "routine": 0.5,
    "low": 1.0,
}
ORIGIN_ORDER = {
    "local": 0,
    "system": 1,
    "reflection": 2,
    "sensor": 3,
    "peer": 4,
}
_PULSE_BUS_PRIORITY = {
    "urgent": "critical",
    "high": "warning",
    "normal": "info",
    "low": "info",
}
MAX_ATTENTION_EVENTS_PER_BATCH = 256
MAX_ATTENTION_VALUE_DEPTH = 8
MAX_ATTENTION_VALUE_NODES = 512
MAX_ATTENTION_CONTAINER_ITEMS = 128
MAX_ATTENTION_TEXT_CHARS = 2048


def _attention_order_key(event: "PulseEvent", *,
        last_focus: "PulseEvent | None" = None
        ) -> tuple[int, float, int, int, int, float]:
    """Return the shared ascending sort key for a bounded attention event."""
    priority_score = PRIORITY_ORDER.get(event.priority, PRIORITY_ORDER["normal"])
    internal = event.internal_priority
    if isinstance(internal, str):
        internal_score = INTERNAL_PRIORITY_ORDER.get(internal, 0.0)
    elif type(internal) in (int, float):
        try:
            numeric_priority = float(internal)
        except OverflowError:
            numeric_priority = float("nan")
        internal_score = (numeric_priority if math.isfinite(numeric_priority)
            else 0.0)
    else:
        internal_score = 0.0
    origin_score = ORIGIN_ORDER.get(event.event_origin, len(ORIGIN_ORDER))
    focus_bias = (0 if last_focus is not None
        and event.focus == last_focus.focus else 1)
    context_depth = -len(event.context) if isinstance(event.context, dict) else 0
    timestamp_bias = 0.0
    if type(event.timestamp) in (int, float):
        try:
            timestamp_seconds = float(event.timestamp)
        except OverflowError:
            timestamp_seconds = float("nan")
        if math.isfinite(timestamp_seconds):
            timestamp_bias = -timestamp_seconds
    return (priority_score, internal_score, origin_score, focus_bias,
        context_depth, timestamp_bias)


@dataclass
class PulseEvent:
    """Minimal pulse representation for arbitration."""

    payload: Dict[str, Any]
    priority: str = "normal"
    interruptible: bool = True
    origin: str = "unknown"
    timestamp: Optional[float] = None
    context: Dict[str, Any] = field(default_factory=dict)
    focus: Optional[str] = None
    internal_priority: Optional[str] = "baseline"
    event_origin: str = "local"

    def score(self) -> tuple:
        """Return the same ascending ordering key used by focus selection."""
        return _attention_order_key(self)

    def to_pulse(self) -> Dict[str, Any]:
        """Return a pulse bus compatible payload with safe defaults."""

        if not _attention_event_within_bounds(self):
            raise ValueError("attention_event_payload_bound_exceeded")
        if self.timestamp is None:
            emitted_at = datetime.now(timezone.utc)
        else:
            if type(self.timestamp) not in (int, float):
                raise ValueError("attention_event_timestamp_invalid")
            try:
                timestamp_seconds = float(self.timestamp)
            except (OverflowError, TypeError, ValueError) as exc:
                raise ValueError(
                    "attention_event_timestamp_invalid") from exc
            if not math.isfinite(timestamp_seconds):
                raise ValueError("attention_event_timestamp_invalid")
            try:
                emitted_at = datetime.fromtimestamp(
                    timestamp_seconds, tz=timezone.utc)
            except (OverflowError, OSError, ValueError) as exc:
                raise ValueError(
                    "attention_event_timestamp_unrepresentable") from exc
        pulse_timestamp = emitted_at.isoformat().replace("+00:00", "Z")
        base = {
            "timestamp": pulse_timestamp,
            "source_daemon": "attention_arbitrator",
            "event_type": "attention_update",
            "payload": self.payload,
            "priority": "info",
        }
        enriched = pulse_bus.apply_pulse_defaults({
            **base,
            "payload": self.payload,
            "priority": _PULSE_BUS_PRIORITY.get(
                self.priority, _PULSE_BUS_PRIORITY["normal"]),
            "interruptible": self.interruptible,
            "origin": self.origin,
            # Arbitration uses the optional source timestamp directly. The
            # Pulse Bus needs a separate ISO timestamp for event custody.
            "timestamp": pulse_timestamp,
            "context": self.context,
            "focus": self.focus,
            "internal_priority": self.internal_priority,
            "event_origin": self.event_origin,
        })
        return enriched


def _attention_value_within_bounds(value: object) -> bool:
    """Bound JSON-like payload shape before it is copied or arbitrated."""
    pending: list[tuple[object, int]] = [(value, 0)]
    visited = 0
    text_chars = 0
    while pending:
        current, depth = pending.pop()
        visited += 1
        if visited > MAX_ATTENTION_VALUE_NODES or depth > MAX_ATTENTION_VALUE_DEPTH:
            return False
        if current is None or type(current) is bool:
            continue
        if type(current) is str:
            if len(current) > MAX_ATTENTION_TEXT_CHARS:
                return False
            text_chars += len(current)
            if text_chars > MAX_ATTENTION_TEXT_CHARS:
                return False
            continue
        if type(current) is int:
            if current.bit_length() > 256:
                return False
            continue
        if type(current) is float:
            if not math.isfinite(current):
                return False
            continue
        if type(current) is dict:
            if len(current) > MAX_ATTENTION_CONTAINER_ITEMS:
                return False
            for key, item in current.items():
                if type(key) is not str:
                    return False
                pending.append((key, depth + 1))
                pending.append((item, depth + 1))
            continue
        if type(current) in (list, tuple):
            if len(current) > MAX_ATTENTION_CONTAINER_ITEMS:
                return False
            pending.extend((item, depth + 1) for item in current)
            continue
        return False
    return True


def _attention_event_within_bounds(event: object) -> bool:
    if type(event) is not PulseEvent:
        return False
    if (not _attention_value_within_bounds(event.payload)
            or not _attention_value_within_bounds(event.context)):
        return False
    bounded_text_fields = (
        (event.priority, 32), (event.origin, 128),
        (event.event_origin, 32), (event.focus, 512),
    )
    if any(value is not None and (type(value) is not str or len(value) > limit)
            for value, limit in bounded_text_fields):
        return False
    if type(event.interruptible) is not bool:
        return False
    if type(event.internal_priority) is str:
        if len(event.internal_priority) > 32:
            return False
    elif (event.internal_priority is not None
            and type(event.internal_priority) not in (int, float, bool)):
        return False
    if type(event.internal_priority) is int and event.internal_priority.bit_length() > 256:
        return False
    if type(event.internal_priority) is float and not math.isfinite(event.internal_priority):
        return False
    if event.timestamp is not None:
        if type(event.timestamp) not in (int, float):
            # Small malformed timestamps are left for normal validation.
            if type(event.timestamp) is not bool:
                return False
        elif type(event.timestamp) is int and event.timestamp.bit_length() > 256:
            return False
        elif type(event.timestamp) is float and not math.isfinite(event.timestamp):
            return False
    return True


class AttentionArbitrator:
    """Deterministic attention arbitration over one submitted event batch."""

    def __init__(self) -> None:
        self._history: List[PulseEvent] = []
        self._last_focus: Optional[PulseEvent] = None
        self._last_decision: Dict[str, Any] = {}

    @property
    def history(self) -> List[PulseEvent]:
        """Return an inspection copy of the pending batch."""

        return copy.deepcopy(self._history)

    @property
    def last_focus(self) -> Optional[PulseEvent]:
        """Return an inspection copy of the selected focus event."""

        return copy.deepcopy(self._last_focus)

    def submit(self, event: PulseEvent) -> None:
        """Add one event to the pending batch, rejecting unbounded growth."""
        if len(self._history) >= MAX_ATTENTION_EVENTS_PER_BATCH:
            raise ValueError("attention_event_batch_limit_exceeded")
        if not _attention_event_within_bounds(event):
            raise ValueError("attention_event_payload_bound_exceeded")
        snapshot = copy.deepcopy(event)
        if not _attention_event_within_bounds(snapshot):
            raise ValueError("attention_event_payload_bound_exceeded")
        self._history.append(snapshot)

    def choose_focus(self) -> Optional[PulseEvent]:
        if not self._history:
            self._record_decision("no_events", skipped=0)
            return self.last_focus

        valid_events: List[tuple[PulseEvent, Tuple[int, float, int, int, int, float]]] = []
        skipped = 0
        for event in self._history:
            if not self._validate_event(event):
                skipped += 1
                continue
            score = self._score(event)
            valid_events.append((event, score))

        if not valid_events:
            # The queue is a batch of pulses, not an archive. Consuming rejected
            # entries prevents one malformed or unauthorized event from being
            # retried and logged on every later cycle.
            self._history.clear()
            self._record_decision("no_valid_events", skipped=skipped)
            return self.last_focus

        valid_events.sort(key=lambda item: item[1])
        winner = valid_events[0][0]
        self._last_focus = winner
        self._history.clear()
        self._record_decision("focus_selected", skipped=skipped, winner=winner)
        return copy.deepcopy(winner)

    def reset(self) -> None:
        self._history.clear()
        self._last_focus = None
        self._last_decision = {}

    def telemetry_snapshot(self) -> Dict[str, Any]:
        """Return a lightweight snapshot describing the last arbitration."""

        return {
            "last_focus": getattr(self._last_focus, "focus", None),
            "last_origin": getattr(self._last_focus, "event_origin", None),
            "last_decision": dict(self._last_decision),
        }

    def _score(self, event: PulseEvent) -> Tuple[int, float, int, int, int, float]:
        # An absent timestamp is unknown recency, not an observation from the
        # wall clock. The shared key keeps it neutral in both public scoring and
        # arbitration rather than replacing it with the current time.
        return _attention_order_key(event, last_focus=self._last_focus)

    def _validate_event(self, event: PulseEvent) -> bool:
        if not _attention_event_within_bounds(event):
            logger.warning("Pulse event exceeded attention bounds")
            return False
        if not isinstance(event.payload, dict):
            logger.warning("Rejected pulse with invalid payload", extra={"payload_type": type(event.payload)})
            return False
        try:
            pulse_bus.apply_pulse_defaults(event.to_pulse())
        except Exception:  # pragma: no cover - defensive guardrail
            logger.warning("Pulse event failed schema defaults", extra={
                "payload_type": type(event.payload).__name__,
                "context_type": type(event.context).__name__,
            })
            return False

        if event.event_origin not in ALLOWED_EVENT_ORIGINS:
            logger.warning(
                "Rejected pulse with unsupported origin", extra={"event_origin": event.event_origin}
            )
            return False
        if not isinstance(event.context, dict):
            logger.warning("Rejected pulse with invalid context", extra={"context_type": type(event.context)})
            return False
        internal_priority = event.internal_priority
        invalid_internal_priority = (
            internal_priority is not None
            and (isinstance(internal_priority, bool)
                or not isinstance(internal_priority, (str, int, float)))
        )
        if isinstance(internal_priority, (int, float)) and not isinstance(
            internal_priority, bool
        ):
            try:
                invalid_internal_priority = not math.isfinite(float(internal_priority))
            except OverflowError:
                invalid_internal_priority = True
        if invalid_internal_priority:
            logger.warning("Rejected pulse with invalid internal priority",
                extra={"internal_priority": internal_priority})
            return False
        if event.focus is not None and not isinstance(event.focus, str):
            logger.warning("Rejected pulse with invalid focus", extra={"focus_type": type(event.focus)})
            return False
        if event.timestamp is not None:
            try:
                timestamp = float(event.timestamp)
            except (OverflowError, TypeError, ValueError):
                timestamp = float("nan")
            if (type(event.timestamp) not in (int, float)
                    or not math.isfinite(timestamp)):
                logger.warning("Rejected pulse with invalid timestamp",
                    extra={"timestamp_type": type(event.timestamp).__name__})
                return False
        return True

    def _record_decision(self, reason: str, *, skipped: int, winner: PulseEvent | None = None) -> None:
        self._last_decision = {
            "reason": reason,
            "skipped": skipped,
            "selected": getattr(winner, "focus", None),
            "origin": getattr(winner, "event_origin", None),
            "priority": getattr(winner, "priority", None),
        }
        logger.info(
            "Attention arbitration decision",
            extra={"decision": self._last_decision, "history_size": len(self._history)},
        )


class AttentionArbitratorDaemon:
    """Placeholder consciousness daemon for focus arbitration cycles."""

    def __init__(self) -> None:
        self.arbitrator = AttentionArbitrator()
        self._last_cycle: datetime | None = None

    def run_cycle(self, *, context: Mapping[str, object] | None = None) -> None:
        covenant_autoalign.autoalign_before_cycle()
        glow_state = load_self_state()
        winner = self.arbitrator.choose_focus()
        pressure_snapshot = context.get("pressure_snapshot") if isinstance(context, Mapping) else None
        pressure_total = None
        overload = None
        cognitive_posture = None
        if isinstance(pressure_snapshot, Mapping):
            pressure_total = pressure_snapshot.get("total_active_pressure")
            overload = pressure_snapshot.get("overload") is True
            cognitive_posture = derive_cognitive_posture(pressure_snapshot).value
        if isinstance(context, Mapping):
            posture_value = normalize_cognitive_posture(
                context.get("cognitive_posture"))
            if posture_value is not None:
                cognitive_posture = posture_value
        logger.debug(
            "Attention arbitrator scaffold cycle executed",
            extra={
                "identity": glow_state.get("identity"),
                "last_focus": getattr(winner, "focus", glow_state.get("last_focus")),
                "decision": self.arbitrator.telemetry_snapshot(),
                "pressure_total": pressure_total,
                "pressure_overload": overload,
                "cognitive_posture": cognitive_posture,
            },
        )
        self._last_cycle = datetime.now(timezone.utc)

    def choose_focus(self) -> PulseEvent | None:
        """Expose deterministic focus resolution for callers and tests."""

        return self.arbitrator.choose_focus()

    def telemetry_snapshot(self) -> Dict[str, Any]:
        """Proxy telemetry for observability and testing."""

        return self.arbitrator.telemetry_snapshot()


_DAEMON = AttentionArbitratorDaemon()


def run_cycle() -> None:
    """Execute a placeholder arbitration cycle for the Consciousness Layer."""

    _DAEMON.run_cycle()


__all__ = [
    "AttentionArbitrator",
    "AttentionArbitratorDaemon",
    "PulseEvent",
    "run_cycle",
]
