from __future__ import annotations

# NOTE:
# This module is part of the Consciousness Layer scaffolding.
# It does not perform autonomous execution.
# All operations must be driven by explicit orchestrator calls.
# Guardrails and covenant autoalignment remain authoritative.
"""Narrator scaffold that records bounded introspection outputs.

Reflections remain internal and only update self-model state or introspection
storage.
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Mapping, Sequence, Tuple

from sentientos.consciousness.cognitive_posture import (
    CognitivePosture,
    LoadNarrative,
    MAX_POSTURE_HISTORY_WINDOW,
    MAX_POSTURE_TRANSITION_CHARS,
    derive_cognitive_posture,
    derive_load_narrative,
    derive_posture_transition,
    normalize_cognitive_posture,
    update_posture_history,
)
from sentientos.glow.self_state import (
    DEFAULT_SELF_STATE,
    save as save_self_state,
    validate as validate_self_state,
)
from sentientos.integrity import covenant_autoalign

# The narrator remains intentionally quiet; avoid noisy logging that could
# escape the privacy boundary.

IMPERATIVE_BLOCKLIST = {"modify", "alter", "create", "escalate", "override", "command"}
EXTERNAL_REFERENCES = {"user", "external", "customer", "client", "operator"}
MAX_REFLECTION_LABEL_CHARS = 40
MAX_REFLECTION_CYCLE_CHARS = 16
MAX_REFLECTION_DOMAIN_CHARS = 24
MAX_REFLECTION_DOMAINS = 64
_ALLOWED_REFLECTION_MOODS = {"stable", "curious", "uncertain"}


def _bounded_label(value: object, limit: int) -> str | None:
    if type(value) is not str or not value.strip():
        return None
    return value.strip()[:limit]


def _bounded_cycle(value: object) -> str | int | None:
    if type(value) is str:
        return value.strip()[:MAX_REFLECTION_CYCLE_CHARS] or None
    if type(value) is int and value.bit_length() <= 64:
        return value if len(str(value)) <= MAX_REFLECTION_CYCLE_CHARS else None
    return None


def _resolve_cycle(pulse_snapshot: Mapping[str, object]) -> str | int | None:
    cycle = _bounded_cycle(pulse_snapshot.get("cycle"))
    return cycle if cycle is not None else _bounded_cycle(pulse_snapshot.get("cycle_id"))


def validate_reflection(text: str) -> str:
    """Validate reflection constraints and guardrails.

    Raises ``ValueError`` when constraints are violated.
    """

    if len(text) >= 400:
        raise ValueError("Reflection exceeds 400 character limit")
    lowered = text.lower()
    tokens = {token.strip(".,;:!?") for token in lowered.split()}
    for verb in IMPERATIVE_BLOCKLIST:
        if verb in tokens:
            raise ValueError(f"Imperative verb '{verb}' is not permitted in reflections")
    for token in EXTERNAL_REFERENCES:
        if token in lowered:
            raise ValueError("Reflections must not reference external entities or users")
    return text


def _derive_focus(pulse_snapshot: Mapping[str, object], self_model: Mapping[str, object]) -> str:
    focus_candidates = [
        pulse_snapshot.get("focus"),
        pulse_snapshot.get("primary_focus"),
    ]
    attention = pulse_snapshot.get("attention")
    if isinstance(attention, Mapping):
        focus_candidates.append(attention.get("target"))
    events = pulse_snapshot.get("events")
    if isinstance(events, list) and events:
        first = events[0]
        if isinstance(first, Mapping) and isinstance(first.get("type"), str):
            focus_candidates.append(first.get("type"))
        elif isinstance(first, str):
            focus_candidates.append(first)
    for candidate in focus_candidates:
        bounded = _bounded_label(candidate, MAX_REFLECTION_LABEL_CHARS)
        if bounded is not None:
            return bounded
    fallback = _bounded_label(self_model.get("last_focus"), MAX_REFLECTION_LABEL_CHARS)
    if fallback is not None:
        return fallback
    return "introspection"


def _derive_mood(
    pulse_snapshot: Mapping[str, object],
    self_model: Mapping[str, object],
    *,
    pressure_snapshot: Mapping[str, object] | None = None,
) -> str:
    events = pulse_snapshot.get("events")
    warnings_present = bool(pulse_snapshot.get("warnings"))
    if warnings_present:
        return "uncertain"
    if (pressure_snapshot is not None
            and derive_cognitive_posture(pressure_snapshot)
            is not CognitivePosture.STABLE):
        return "uncertain"
    if isinstance(events, list) and events:
        return "curious"
    current = self_model.get("mood")
    if isinstance(current, str) and current in {"stable", "curious", "uncertain"}:
        return current
    return "stable"


def _derive_attention_level(pulse_snapshot: Mapping[str, object]) -> str:
    events = pulse_snapshot.get("events")
    if isinstance(events, list):
        if len(events) > 5:
            return "high"
        if len(events) > 0:
            return "elevated"
    return "baseline"


def generate_reflection(
    pulse_snapshot: Mapping[str, object],
    self_model: Mapping[str, object],
    *,
    pressure_snapshot: Mapping[str, object] | None = None,
    cognitive_posture: str | CognitivePosture | None = None,
    posture_history: Sequence[str] | None = None,
    posture_transition: str | None = None,
    posture_duration: int | None = None,
    cognitive_load_narrative: str | LoadNarrative | None = None,
) -> Tuple[str, str, str, str]:
    """Create a deterministic, bounded reflection.

    Returns a tuple of reflection text, mood, focus, and attention level.
    """

    focus = _derive_focus(pulse_snapshot, self_model)
    mood = _derive_mood(pulse_snapshot, self_model, pressure_snapshot=pressure_snapshot)
    attention_level = _derive_attention_level(pulse_snapshot)
    cycle = _resolve_cycle(pulse_snapshot)
    cycle_descriptor = f"cycle {cycle}" if cycle is not None else "current cycle"

    events = pulse_snapshot.get("events")
    event_note = "stable"
    if isinstance(events, list) and events:
        event_note = f"processed {len(events)} event(s)"

    attention_context = pulse_snapshot.get("attention", {}) if isinstance(pulse_snapshot.get("attention"), Mapping) else {}
    context_desc = (
        _bounded_label(attention_context.get("context"), MAX_REFLECTION_LABEL_CHARS)
        if isinstance(attention_context, Mapping) else None
    ) or focus

    posture_value = normalize_cognitive_posture(cognitive_posture)
    if posture_value is None and pressure_snapshot is not None:
        posture_value = derive_cognitive_posture(pressure_snapshot).value

    normalized_posture_history = (update_posture_history(
        posture_history, None, window=MAX_POSTURE_HISTORY_WINDOW)
        if posture_history is not None else [])
    effective_posture_transition = posture_transition
    effective_posture_duration = posture_duration
    sample_summary = None
    if normalized_posture_history:
        sample_summary = derive_posture_transition(normalized_posture_history)
        effective_posture_transition = sample_summary.get("posture_transition")
        effective_posture_duration = sample_summary.get("posture_duration")
    transition_source = None
    transition_destination = None
    if (isinstance(effective_posture_transition, str)
            and len(effective_posture_transition) <= MAX_POSTURE_TRANSITION_CHARS):
        raw_source, separator, raw_destination = effective_posture_transition.partition("→")
        if separator:
            transition_source = normalize_cognitive_posture(raw_source)
            transition_destination = normalize_cognitive_posture(raw_destination)

    posture_note = None
    if (posture_value == "tense" and type(effective_posture_duration) is int
            and effective_posture_duration >= 3):
        posture_note = "system has been under sustained tension"
    elif (posture_value == "overloaded"
            and transition_destination == CognitivePosture.OVERLOADED.value):
        posture_note = "recent overload detected"
    elif (posture_value == "stable"
            and transition_destination == CognitivePosture.STABLE.value
            and transition_source in {CognitivePosture.TENSE.value,
                CognitivePosture.OVERLOADED.value}):
        posture_note = "posture stabilized"

    load_narrative = None
    if normalized_posture_history:
        load_narrative = derive_load_narrative(
            normalized_posture_history, sample_summary).value
    elif isinstance(cognitive_load_narrative, LoadNarrative):
        load_narrative = cognitive_load_narrative.value
    elif isinstance(cognitive_load_narrative, str) and cognitive_load_narrative.strip():
        normalized = cognitive_load_narrative.strip().upper()
        if normalized in {narrative.value for narrative in LoadNarrative}:
            load_narrative = normalized
    elif (posture_value is not None or effective_posture_duration is not None
            or effective_posture_transition is not None):
        load_narrative = derive_load_narrative([], {
            "current_posture": posture_value,
            "posture_duration": effective_posture_duration,
            "posture_transition": effective_posture_transition,
        }).value

    load_phrase = load_narrative.replace("_", " ").lower() if load_narrative else None
    load_transition_note = None
    if load_narrative and transition_destination:
        if (load_narrative == LoadNarrative.RECOVERING.value
                and transition_destination == CognitivePosture.STABLE.value
                and transition_source in {CognitivePosture.TENSE.value,
                    CognitivePosture.OVERLOADED.value}):
            load_transition_note = "transitioned to recovering"
        elif (load_narrative == LoadNarrative.OVERLOADED.value
                and transition_destination == CognitivePosture.OVERLOADED.value
                and transition_source != transition_destination):
            load_transition_note = "transitioned to overloaded"
    load_suffix = ""
    if load_phrase:
        if load_transition_note:
            load_suffix = f" Load narrative {load_phrase}; {load_transition_note}."
        else:
            load_suffix = f" Load narrative {load_phrase}."

    sentences = [
        f"System {cycle_descriptor} {event_note}; noticed {focus}.",
        f"Internal interpretation steady; mood {mood}.",
    ]
    if pressure_snapshot is not None:
        raw_domains = pressure_snapshot.get("pressure_by_subsystem")
        domains = raw_domains[:MAX_REFLECTION_DOMAINS] if type(raw_domains) is list else []
        domain_names = []
        for item in domains:
            if not isinstance(item, Mapping):
                continue
            bounded_name = _bounded_label(
                item.get("subsystem"), MAX_REFLECTION_DOMAIN_CHARS)
            if bounded_name is not None:
                domain_names.append(bounded_name)
        domain_summary = ", ".join(domain_names[:3]) if domain_names else "core domains"
        if posture_value == "overloaded":
            if posture_note:
                sentences.append(f"Cognitive posture overloaded; {posture_note} across {domain_summary}.{load_suffix}")
            else:
                sentences.append(
                    f"Cognitive posture overloaded; overload posture reported across {domain_summary}.{load_suffix}"
                )
        elif posture_value == "tense":
            if posture_note:
                sentences.append(f"Cognitive posture tense; {posture_note} across {domain_summary}.{load_suffix}")
            else:
                sentences.append(
                    f"Cognitive posture tense; unresolved pressure across {domain_summary}.{load_suffix}"
                )
        elif posture_value == "stable":
            if posture_note:
                sentences.append(f"Cognitive posture stable; {posture_note} toward {context_desc}.{load_suffix}")
            else:
                sentences.append(
                    f"Cognitive posture stable; attention directed toward {context_desc}.{load_suffix}"
                )
        else:
            sentences.append(
                f"Attention directed toward {context_desc} due to recent pulse metadata.{load_suffix}"
            )
    elif posture_value == "stable":
        if posture_note:
            sentences.append(f"Cognitive posture stable; {posture_note} toward {context_desc}.{load_suffix}")
        else:
            sentences.append(
                f"Cognitive posture stable; attention directed toward {context_desc}.{load_suffix}"
            )
    else:
        sentences.append(f"Attention directed toward {context_desc} due to recent pulse metadata.{load_suffix}")
    reflection = " ".join(sentences[:3])
    validate_reflection(reflection)
    return reflection, mood, focus, attention_level


def _default_introspection_log() -> Path:
    return Path(os.getenv("SENTIENTOS_INTROSPECTION_LOG", "/daemon/logs/introspection.jsonl"))


def _introspection_log_path(log_path: Path | None = None) -> Path:
    """Resolve the introspection log path, creating parents as needed."""

    target = Path(log_path) if log_path else _default_introspection_log()
    target.parent.mkdir(parents=True, exist_ok=True)
    return target


def write_introspection_entry(
    reflection: str, focus: str, mood: str, cycle: object | None, *, log_path: Path | None = None
) -> Path:
    """Validate and append one introspection entry within the glow mount."""

    # This writer is public and may be called without generate_reflection();
    # enforce the same constraints at the persistence boundary.
    validate_reflection(reflection)
    bounded_focus = _bounded_label(focus, MAX_REFLECTION_LABEL_CHARS) or "introspection"
    bounded_mood = mood if type(mood) is str and mood in _ALLOWED_REFLECTION_MOODS else "stable"
    target = _introspection_log_path(log_path)
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "reflection": reflection,
        "focus": bounded_focus,
        "mood": bounded_mood,
        "cycle": _bounded_cycle(cycle),
    }
    line = json.dumps(entry, separators=(",", ":"))
    with target.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")
        handle.flush()
        os.fsync(handle.fileno())
    return target


def run_cycle(
    pulse_snapshot: Mapping[str, object],
    self_model: Mapping[str, object],
    *,
    pressure_snapshot: Mapping[str, object] | None = None,
    cognitive_posture: str | CognitivePosture | None = None,
    posture_history: Sequence[str] | None = None,
    posture_transition: str | None = None,
    posture_duration: int | None = None,
    cognitive_load_narrative: str | LoadNarrative | None = None,
    log_path: Path | None = None,
) -> str:
    """Generate and store an internal reflection without emitting externally."""

    covenant_autoalign.autoalign_before_cycle()
    reflection, mood, focus, attention_level = generate_reflection(
        pulse_snapshot,
        self_model,
        pressure_snapshot=pressure_snapshot,
        cognitive_posture=cognitive_posture,
        posture_history=posture_history,
        posture_transition=posture_transition,
        posture_duration=posture_duration,
        cognitive_load_narrative=cognitive_load_narrative,
    )
    updated_model: Dict[str, object] = {**DEFAULT_SELF_STATE, **dict(self_model)}
    updated_model.update(
        {
            "last_reflection_summary": reflection,
            "mood": mood,
            "attention_level": attention_level,
            "last_focus": focus,
        }
    )
    validated = validate_self_state(updated_model)
    save_self_state(validated)
    write_introspection_entry(
        reflection,
        focus,
        mood,
        _resolve_cycle(pulse_snapshot),
        log_path=log_path,
    )
    return reflection


__all__ = [
    "generate_reflection",
    "run_cycle",
    "validate_reflection",
    "write_introspection_entry",
]
