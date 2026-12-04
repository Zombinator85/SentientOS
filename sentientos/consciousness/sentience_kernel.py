# NOTE:
# This module is part of the Consciousness Layer scaffolding.
# It does not perform autonomous execution.
# All operations must be driven by explicit orchestrator calls.
# Guardrails and covenant autoalignment remain authoritative.
"""Goal-selection scaffolding (legacy module path).

The kernel keeps goals minimal, auditable, and covenant-aligned, exposing a
``run_cycle`` hook for kernel orchestration. See
``docs/CONSCIOUSNESS_LAYER.md`` for architectural context.
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Mapping, Optional

from sentientos.consciousness.cognitive_posture import (
    derive_cognitive_posture,
    normalize_cognitive_posture,
)
from sentientos.daemons import pulse_bus
from sentientos.glow.self_state import load as load_self_state, update as update_self_state
from sentientos.integrity import covenant_autoalign

logger = logging.getLogger(__name__)


GoalDict = Dict[str, object]
PulseEmitter = Callable[[Dict[str, object]], Dict[str, object] | None]


@dataclass
class KernelProposal:
    """Container for kernel-generated intentions."""

    goal: str
    rationale: str
    confidence: float = 0.5


class GoalSelectionKernel:
    """Bounded goal proposal and selection with integrity guardrails."""

    def __init__(self, *, emitter: PulseEmitter | None = None,
            self_path: str | Path | None = None,
            novelty_drive_enabled: bool = False) -> None:
        if type(novelty_drive_enabled) is not bool:
            raise TypeError("novelty_drive_enabled_must_be_bool")
        self.proposals: List[KernelProposal] = []
        self._last_cycle: datetime | None = None
        self._recent_failures: int = 0
        self._emitter: PulseEmitter = emitter or pulse_bus.publish
        self._self_path = Path(self_path) if self_path is not None else None
        # Novelty remains observable state. Treating low novelty as a reason
        # to generate goals is an optional experimental motivational prior.
        self._novelty_drive_enabled = novelty_drive_enabled

    def _clamp_priority(self, value: float) -> float:
        return max(0.0, min(1.0, value))

    def _should_generate_goal(
        self,
        state: Mapping[str, object],
        *,
        pressure_snapshot: Mapping[str, object] | None = None,
    ) -> tuple[bool, str]:
        idle = state.get("last_focus") in (None, "")
        goal_context = _mapping_or_empty(state.get("goal_context"))
        # Spare capacity must be supported by an explicit observation. The
        # generated goal context does not carry system_load, so a low default
        # here would repeatedly manufacture availability on every active cycle.
        system_load = goal_context.get("system_load")
        low_load = (system_load is not None
            and _safe_float(system_load, 1.0) < 0.5)
        novelty_score = _safe_float(state.get("novelty_score", 0.0), 0.0)
        curiosity_trigger = (self._novelty_drive_enabled
            and novelty_score < 0.6)
        overload_trigger = (pressure_snapshot is not None
            and pressure_snapshot.get("overload") is True)
        goal_context = _mapping_or_empty(state.get("goal_context"))
        pressure_hash = (pressure_snapshot.get("snapshot_hash")
            if pressure_snapshot is not None else None)

        if self._recent_failures >= 3:
            return False, "distress_guardrail_active"
        if overload_trigger:
            if (goal_context.get("trigger") == "reflection_overload"
                    and pressure_hash is not None
                    and goal_context.get("pressure_snapshot_hash") == pressure_hash):
                return False, "reflection_overload_already_handled"
            return True, "reflection_overload"
        if not (idle or curiosity_trigger) and not low_load:
            return False, "high_priority_activity"
        trigger = ("curiosity" if curiosity_trigger else
            "idle" if idle else "available_capacity")
        return True, trigger

    def _misaligned_goal(self, goal: GoalDict) -> bool:
        description = str(goal.get("description", "")).lower()
        forbidden_markers = [
            "external call",
            "network request",
            "privilege escalation",
            "modify covenant",
            "self-modification",
        ]
        if any(marker in description for marker in forbidden_markers):
            return True
        allowed_goal_types = {"optimization", "reflection"}
        if self._novelty_drive_enabled:
            allowed_goal_types.add("curiosity_probe")
        if goal.get("goal_type") not in allowed_goal_types:
            return True
        priority = goal.get("priority")
        return (isinstance(priority, bool)
            or not isinstance(priority, (int, float))
            or not 0.0 <= float(priority) <= 1.0)

    def _build_goal(self, state: Mapping[str, object], trigger: str) -> GoalDict:
        mood = str(state.get("mood", "neutral"))
        confidence = _safe_float(state.get("confidence", 0.5), 0.5)
        novelty_score = _safe_float(state.get("novelty_score", 0.0), 0.0)
        baseline = 0.35 if trigger == "idle" else 0.45
        novelty_boost = ((0.6 - novelty_score) * 0.25
            if self._novelty_drive_enabled and trigger == "curiosity" else 0.0)
        confidence_boost = (confidence - 0.5) * 0.4
        priority = self._clamp_priority(baseline + novelty_boost + confidence_boost)

        goal_type = ("curiosity_probe"
            if self._novelty_drive_enabled and trigger == "curiosity"
            else "reflection")
        description = (
            "Run a brief reflective scan for novel internal signals"
            if goal_type == "curiosity_probe"
            else "Summarize recent focus and tune internal readiness"
        )
        context = {
            "mood": mood,
            "confidence": round(confidence, 3),
            "novelty_score": round(novelty_score, 3),
            "trigger": trigger,
        }

        return {
            "goal_type": goal_type,
            "description": description,
            "priority": round(priority, 3),
            "context": context,
            "origin": "sentience_kernel",
        }

    def emit_goal_event(self, goal: GoalDict, focus: str | None) -> Dict[str, object] | None:
        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source_daemon": "sentience_kernel",
            "event_type": "internal_goal",
            "priority": "info",
            "payload": {
                "goal": goal,
                "attention_hint": focus,
            },
            "focus": focus,
            "context": goal.get("context", {}),
            "internal_priority": goal.get("priority", 0.0),
            "event_origin": "system",
        }
        enriched = pulse_bus.apply_pulse_defaults(event)
        return self._emitter(enriched)

    def _update_self_model(
        self, *, goal: GoalDict | None, result: str, attention_hint: str | None, novelty_score: float
    ) -> Dict[str, object]:
        payload: Dict[str, object] = {
            "last_cycle_result": result,
            "novelty_score": round(max(0.0, novelty_score), 3),
            "attention_hint": attention_hint,
        }
        if goal:
            payload["last_generated_goal"] = goal
            payload["goal_context"] = goal.get("context", {})
        return update_self_state(payload, path=self._self_path)

    def run_cycle(
        self,
        *,
        pressure_snapshot: Mapping[str, object] | None = None,
        cognitive_posture: str | None = None,
        attention_hint: str | None = None,
    ) -> Dict[str, object]:
        if attention_hint is not None and (
            not isinstance(attention_hint, str) or len(attention_hint) > 2048
        ):
            raise ValueError("attention_hint_invalid")
        covenant_autoalign.autoalign_before_cycle()
        self._last_cycle = datetime.now(timezone.utc)
        glow_state = load_self_state(path=self._self_path)
        stored_attention = glow_state.get("attention_hint")
        effective_attention_hint = (
            attention_hint if attention_hint is not None
            else stored_attention if isinstance(stored_attention, str) else None
        )
        decision_state = dict(glow_state)
        if attention_hint is not None:
            decision_state["last_focus"] = attention_hint
        should_generate, trigger = self._should_generate_goal(
            decision_state, pressure_snapshot=pressure_snapshot
        )
        report: Dict[str, object] = {
            "timestamp": self._last_cycle.isoformat(),
            "generated": False,
            "reason": trigger,
            "goal": None,
            "emitted": False,
        }
        posture_value = normalize_cognitive_posture(cognitive_posture)
        if pressure_snapshot is not None:
            posture_value = derive_cognitive_posture(pressure_snapshot).value
        if posture_value is not None:
            report["cognitive_posture"] = posture_value
        if effective_attention_hint is not None:
            report["attention_hint"] = effective_attention_hint

        if not should_generate:
            self._update_self_model(
                goal=None,
                result=trigger,
                attention_hint=effective_attention_hint,
                novelty_score=_safe_float(glow_state.get("novelty_score", 0.0), 0.0),
            )
            return report

        goal = self._build_goal(glow_state, trigger)
        if pressure_snapshot is not None:
            goal_context = _mapping_or_empty(goal.get("context"))
            goal_context.update({
                "pressure_total": pressure_snapshot.get("total_active_pressure", 0),
                "pressure_overload": pressure_snapshot.get("overload") is True,
                "pressure_snapshot_hash": pressure_snapshot.get("snapshot_hash"),
            })
            goal["context"] = goal_context
        if self._misaligned_goal(goal):
            logger.warning("Discarded misaligned goal from sentience kernel", extra={"goal": goal})
            self._recent_failures += 1
            self._update_self_model(
                goal=None,
                result="misaligned",
                attention_hint=attention_hint,
                novelty_score=_safe_float(glow_state.get("novelty_score", 0.0), 0.0),
            )
            report["reason"] = "misaligned"
            return report

        attention_hint = effective_attention_hint
        emitted = False
        try:
            publication = self.emit_goal_event(goal, attention_hint)
            if publication is not None:
                payload = (publication.get("payload")
                    if isinstance(publication, Mapping) else None)
                if (not isinstance(publication, Mapping)
                        or publication.get("event_type") != "internal_goal"
                        or not isinstance(payload, Mapping)
                        or payload.get("goal") != goal
                        or payload.get("attention_hint") != attention_hint):
                    raise ValueError("goal_event_publication_unconfirmed")
            emitted = True
            self._recent_failures = 0
        except Exception:
            self._recent_failures += 1
            logger.exception("Failed to emit sentience kernel goal event")

        novelty_score = _safe_float(glow_state.get("novelty_score", 0.0), 0.0)
        if self._novelty_drive_enabled:
            novelty_score = max(0.0, novelty_score + (0.05 if emitted else -0.02))
        self._update_self_model(
            goal=goal if emitted else None,
            result="emitted" if emitted else "emit_failed",
            attention_hint=attention_hint,
            novelty_score=novelty_score,
        )

        self.proposals.append(
            KernelProposal(
                goal=_required_string(goal.get("description"), "goal_description"),
                rationale="autonomous_generation",
                confidence=_safe_float(goal.get("priority", 0.0), 0.0),
            )
        )

        report.update({"generated": True, "goal": goal, "emitted": emitted, "reason": trigger})
        return report


# Deprecated compatibility alias for existing imports.
SentienceKernel = GoalSelectionKernel


_KERNEL = GoalSelectionKernel()


def run_cycle() -> Dict[str, object]:
    """Execute a kernel cycle for the Consciousness Layer."""

    return _KERNEL.run_cycle()


__all__ = ["GoalSelectionKernel", "KernelProposal", "SentienceKernel", "run_cycle"]


def _mapping_or_empty(value: object) -> Dict[str, object]:
    if not isinstance(value, dict):
        return {}
    return {key: item for key, item in value.items() if isinstance(key, str)}


def _safe_float(value: object, default: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return default
    try:
        parsed = float(value)
    except (OverflowError, ValueError):
        return default
    return parsed if math.isfinite(parsed) else default


def _required_string(value: object, field_name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field_name}_must_be_string")
    return value
