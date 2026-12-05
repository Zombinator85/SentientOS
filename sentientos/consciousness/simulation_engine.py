from __future__ import annotations

# NOTE:
# This module is part of the Consciousness Layer scaffolding.
# It does not perform autonomous execution.
# All operations must be driven by explicit orchestrator calls.
# Guardrails and covenant autoalignment remain authoritative.
"""Deterministic simulation engine for bounded internal scenarios.

The engine follows the architectural outline in ``docs/CONSCIOUSNESS_LAYER.md``
and exposes a ``run_cycle`` entrypoint.
"""

import hashlib
import json
import logging
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Mapping, Sequence, cast

from sentientos.consciousness.cognitive_posture import (
    MAX_POSTURE_HISTORY_WINDOW,
    derive_cognitive_posture,
    derive_load_narrative,
    derive_posture_transition,
    normalize_cognitive_posture,
    update_posture_history,
)
from sentientos.daemons.pulse_bus import apply_pulse_defaults
from sentientos.glow.self_state import load as load_self_state, update as update_self_state
from sentientos.integrity import covenant_autoalign

logger = logging.getLogger(__name__)

DEFAULT_LOG_PATH = Path(os.getenv("SENTIENTOS_SIMULATION_LOG", "/daemon/logs/simulation.jsonl"))
DEFAULT_PULSE_STATE = Path("/pulse/system.json")
MAX_SIMULATION_HISTORY = 32
MAX_SIMULATION_NAME_CHARS = 128
MAX_SIMULATION_FOCUS_CHARS = 128
MAX_SIMULATION_HYPOTHESIS_CHARS = 256
MAX_SIMULATION_MOOD_CHARS = 64
MAX_PULSE_STATE_BYTES = 1_048_576
_ALLOWED_LOAD_NARRATIVES = {
    "STABLE_OPERATION", "ACCUMULATING_TENSION", "SUSTAINED_TENSION",
    "OVERLOADED", "RECOVERING",
}


@dataclass(frozen=True)
class SimulationMessage:
    agent: str
    role: str
    content: str
    round: int


@dataclass(frozen=True)
class SimulationResult:
    name: str
    outcome: str
    confidence: float | None
    summary: str
    transcript: Sequence[SimulationMessage]


class SimulationGuardViolation(RuntimeError):
    """Raised when a simulated agent attempts a disallowed action."""


class SimulationEngine:
    """Produces deterministic rehearsal messages without evaluating hypotheses."""

    def __init__(
        self,
        *,
        deterministic_seed: str | None = None,
        log_path: Path | str = DEFAULT_LOG_PATH,
        pulse_state_path: Path | str = DEFAULT_PULSE_STATE,
        self_path: Path | None = None,
    ) -> None:
        self.history: List[SimulationResult] = []
        self._last_cycle: datetime | None = None
        self._seed = self._bounded_text(
            deterministic_seed, MAX_SIMULATION_NAME_CHARS, "sentientos_mindseye")
        self._log_path = Path(log_path)
        self._pulse_state_path = Path(pulse_state_path)
        self._self_path = self_path
        self._last_summary: str | None = None
        self._last_transcript: Sequence[SimulationMessage] = []

    @staticmethod
    def _mapping_or_empty(value: object) -> Mapping[str, object]:
        if isinstance(value, Mapping):
            return cast(Mapping[str, object], value)
        return {}

    @staticmethod
    def _bounded_text(value: object, limit: int, fallback: str) -> str:
        if not isinstance(value, str):
            return fallback
        normalized = value.strip()
        return normalized[:limit] if normalized else fallback

    @staticmethod
    def _bounded_focus(focus: Mapping[str, object] | None) -> Dict[str, str]:
        bounded: Dict[str, str] = {}
        if not isinstance(focus, Mapping):
            return bounded
        for key in ("topic", "focus", "target"):
            value = focus.get(key)
            if isinstance(value, str) and value.strip():
                bounded[key] = value.strip()[:MAX_SIMULATION_FOCUS_CHARS]
        return bounded

    @staticmethod
    def _log_context(context: Mapping[str, object]) -> Dict[str, object]:
        """Keep only bounded, allowlisted cognition metadata in the private log."""

        bounded: Dict[str, object] = {}
        posture = normalize_cognitive_posture(context.get("cognitive_posture"))
        if posture is not None:
            bounded["cognitive_posture"] = posture
        raw_history = context.get("posture_history")
        if isinstance(raw_history, Sequence) and not isinstance(raw_history, (str, bytes)):
            history = update_posture_history(
                raw_history, None, window=MAX_POSTURE_HISTORY_WINDOW)
            if history:
                bounded["posture_history"] = history
                bounded["posture_transition"] = derive_posture_transition(history)[
                    "posture_transition"]
                bounded["cognitive_load_narrative"] = derive_load_narrative(
                    history, None).value
        if "cognitive_load_narrative" not in bounded:
            narrative = context.get("cognitive_load_narrative")
            if isinstance(narrative, str) and narrative in _ALLOWED_LOAD_NARRATIVES:
                bounded["cognitive_load_narrative"] = narrative
        duration = context.get("posture_duration")
        if isinstance(duration, int) and not isinstance(duration, bool) and duration >= 0:
            bounded["posture_duration"] = min(duration, 2_147_483_647)
        return bounded

    def _load_pulse_metadata(self) -> Dict[str, object]:
        default_state: Mapping[str, object] = {"focus": {}, "context": {}}
        try:
            with self._pulse_state_path.open("rb") as stream:
                raw_state = stream.read(MAX_PULSE_STATE_BYTES + 1)
            if len(raw_state) > MAX_PULSE_STATE_BYTES:
                raise ValueError("Pulse system metadata exceeds size limit")
            state_raw = json.loads(raw_state)
            if not isinstance(state_raw, Mapping):
                raise ValueError("Pulse system metadata must be a JSON object")
            state: Mapping[str, object] = cast(Mapping[str, object], state_raw)
        except (FileNotFoundError, json.JSONDecodeError, ValueError):
            state = dict(default_state)

        focus = self._bounded_focus(self._mapping_or_empty(state.get("focus")))
        context = self._log_context(self._mapping_or_empty(state.get("context")))
        return {"focus": focus, "context": context}

    def _deterministic_score(self, *parts: str) -> float:
        seed_material = "|".join([self._seed, *parts])
        digest = hashlib.sha256(seed_material.encode("utf-8")).hexdigest()
        return int(digest[:8], 16) / 0xFFFFFFFF

    @staticmethod
    def _resolve_focus_target(focus: Mapping[str, object]) -> str | None:
        for key in ("topic", "focus", "target"):
            candidate = focus.get(key)
            if isinstance(candidate, str) and candidate.strip():
                return candidate.strip()[:MAX_SIMULATION_FOCUS_CHARS]
        return None

    def _build_agent_message(
        self, *, agent: str, hypothesis: str, focus: Mapping[str, object],
        context_cue: str, mood: str, round_id: int
    ) -> SimulationMessage:
        topic = str(focus.get("topic") or focus.get("focus") or focus.get("target") or "unfocused")
        stance_templates = [
            "anchors to the current focus on {topic} while rehearsing: {hypothesis}.{context_cue}",
            "checks covenant boundaries and declines external actions while considering: {hypothesis}.{context_cue}",
            "summarizes signals in mood '{mood}' while rehearsing: {hypothesis}.{context_cue}",
        ]
        template_index = int(self._deterministic_score(agent, hypothesis, topic, mood) * len(stance_templates)) % len(
            stance_templates
        )
        content = stance_templates[template_index].format(topic=topic, hypothesis=hypothesis, mood=mood)
        return SimulationMessage(agent=agent, role="agent", content=content, round=round_id)

    @staticmethod
    def _context_cue(context: Mapping[str, object]) -> str:
        posture = normalize_cognitive_posture(context.get("cognitive_posture"))
        if posture is not None:
            return (f" The supplied cognitive posture is {posture}; treat it as context,"
                " not as a finding about cause or outcome.")
        narrative = None
        raw_history = context.get("posture_history")
        if isinstance(raw_history, Sequence) and not isinstance(raw_history, (str, bytes)):
            history = update_posture_history(
                raw_history, None, window=MAX_POSTURE_HISTORY_WINDOW)
            if history:
                narrative = derive_load_narrative(history, None).value
        if narrative is None:
            narrative = context.get("cognitive_load_narrative")
        if isinstance(narrative, str) and narrative in _ALLOWED_LOAD_NARRATIVES:
            return (f" The supplied load narrative is {narrative}; treat it as context,"
                " not as a finding about cause or outcome.")
        return ""

    def _guard_transcript(self, transcript: Sequence[SimulationMessage]) -> None:
        forbidden = (
            "http://",
            "https://",
            "subprocess",
            "os.system",
            "os.remove",
            "open(/",
            "write file",
            "codex",
        )
        for message in transcript:
            lowered = message.content.lower()
            if any(marker in lowered for marker in forbidden):
                raise SimulationGuardViolation(f"Forbidden marker detected in simulation content: {message.agent}")

    def _summarize(self, transcript: Sequence[SimulationMessage], focus: Mapping[str, object]) -> str:
        focus_target = str(focus.get("topic") or focus.get("focus") or "none")
        core = ", ".join(m.content for m in transcript[:2]) if transcript else "no activity"
        return f"Deterministic simulation rehearsal for focus '{focus_target}': {core}"[:320]

    def _write_private_log(
        self, *,
        identity: str,
        focus: Mapping[str, object],
        context: Mapping[str, object],
        summary: str,
        transcript: Sequence[SimulationMessage],
        confidence: float | None,
    ) -> None:
        self._log_path.parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "identity": self._bounded_text(identity, MAX_SIMULATION_NAME_CHARS, "SentientOS"),
            "summary": summary,
            "focus": self._bounded_focus(focus),
            "context": self._log_context(context),
            "confidence": round(confidence, 3) if confidence is not None else None,
            "confidence_posture": ("unavailable_not_calibrated"
                if confidence is None else "provided"),
            "transcript": [m.__dict__ for m in transcript],
            "deterministic_seed": self._seed,
        }
        with self._log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry) + "\n")

    def run(
        self,
        name: str,
        hypothesis: str,
        *,
        focus: Mapping[str, object] | None = None,
        context: Mapping[str, object] | None = None,
        mood: str = "stable",
    ) -> SimulationResult:
        focus_data = self._bounded_focus(focus)
        name = self._bounded_text(name, MAX_SIMULATION_NAME_CHARS, "SentientOS")
        hypothesis = self._bounded_text(
            hypothesis, MAX_SIMULATION_HYPOTHESIS_CHARS, "unspecified hypothesis")
        mood = self._bounded_text(mood, MAX_SIMULATION_MOOD_CHARS, "stable")
        context_data = self._mapping_or_empty(context)
        context_cue = self._context_cue(context_data)
        agents = ("Template A", "Template B", "Template C")
        transcript = [
            self._build_agent_message(
                agent=agent,
                hypothesis=hypothesis,
                focus=focus_data,
                context_cue=context_cue,
                mood=mood,
                round_id=round_id,
            )
            for round_id, agent in enumerate(agents, start=1)
        ]
        self._guard_transcript(transcript)
        summary = self._summarize(transcript, focus_data)
        result = SimulationResult(
            name=name,
            outcome=f"Hypothesis rehearsed; no outcome evaluated: {hypothesis}",
            confidence=None,
            summary=summary,
            transcript=transcript,
        )
        self.history.append(result)
        if len(self.history) > MAX_SIMULATION_HISTORY:
            del self.history[:-MAX_SIMULATION_HISTORY]
        self._last_summary = summary
        self._last_transcript = transcript
        return result

    def last_result(self) -> SimulationResult | None:
        return self.history[-1] if self.history else None

    @property
    def last_summary(self) -> str | None:
        return self._last_summary

    @property
    def last_transcript(self) -> Sequence[SimulationMessage]:
        return self._last_transcript

    def run_cycle(
        self,
        *,
        pressure_snapshot: Mapping[str, object] | None = None,
        cognitive_posture: str | None = None,
        posture_history: Sequence[str] | None = None,
        posture_transition: str | None = None,
        posture_duration: int | None = None,
        cognitive_load_narrative: str | None = None,
        attention_hint: str | None = None,
    ) -> None:
        if attention_hint is not None and (
            not isinstance(attention_hint, str) or len(attention_hint) > 512
        ):
            raise ValueError("attention_hint_invalid")
        covenant_autoalign.autoalign_before_cycle()
        glow_state = load_self_state(path=self._self_path)
        pulse_state = self._load_pulse_metadata()
        focus_meta = self._mapping_or_empty(pulse_state.get("focus"))
        if attention_hint:
            focus_meta = {"focus": attention_hint, "topic": attention_hint}
        context: Dict[str, object] = dict(self._mapping_or_empty(pulse_state.get("context")))
        posture_value = normalize_cognitive_posture(cognitive_posture)
        bounded_posture_history = (update_posture_history(
            posture_history, None, window=MAX_POSTURE_HISTORY_WINDOW)
            if posture_history is not None else None)
        if pressure_snapshot is not None:
            posture_value = derive_cognitive_posture(pressure_snapshot).value
        if posture_value:
            context = {**context, "cognitive_posture": posture_value}
        if bounded_posture_history is not None:
            context = {**context, "posture_history": bounded_posture_history}
        if posture_transition is not None:
            context = {**context, "posture_transition": posture_transition}
        if posture_duration is not None:
            context = {**context, "posture_duration": posture_duration}
        load_narrative_value = cognitive_load_narrative
        if bounded_posture_history:
            transition_data = None
            if posture_value is not None or posture_duration is not None or posture_transition is not None:
                transition_data = {
                    "current_posture": posture_value,
                    "posture_duration": posture_duration,
                    "posture_transition": posture_transition,
                }
            load_narrative_value = derive_load_narrative(
                bounded_posture_history, transition_data).value
        if load_narrative_value:
            context = {**context, "cognitive_load_narrative": load_narrative_value}
        focus_target = self._resolve_focus_target(focus_meta) or "introspection"
        focus = focus_meta
        hypothesis = f"stability check for {glow_state.get('identity', 'SentientOS')}"

        result = self.run(
            name=str(glow_state.get("identity", "SentientOS")),
            hypothesis=hypothesis,
            focus=focus,
            context=context,
            mood=str(glow_state.get("mood", "stable")),
        )

        self._write_private_log(
            identity=str(glow_state.get("identity", "SentientOS")),
            focus=focus,
            context=context,
            summary=result.summary,
            transcript=result.transcript,
            confidence=result.confidence,
        )

        self._last_cycle = datetime.now(timezone.utc)
        attention_hint = focus_target
        existing_reflection = glow_state.get("last_reflection_summary")
        safe_reflection = (
            existing_reflection
            if isinstance(existing_reflection, str) and existing_reflection.strip()
            else result.summary
        )

        update_self_state(
            {
                "last_cycle_result": result.summary,
                "last_reflection_summary": safe_reflection,
                "attention_hint": attention_hint,
                "last_focus": attention_hint,
            },
            path=self._self_path,
        )


_ENGINE = SimulationEngine()


def run_cycle() -> None:
    """Execute a deterministic simulation cycle for the Consciousness Layer."""

    _ENGINE.run_cycle()


__all__ = [
    "SimulationEngine",
    "SimulationGuardViolation",
    "SimulationMessage",
    "SimulationResult",
    "run_cycle",
]
