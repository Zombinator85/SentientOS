from __future__ import annotations

from collections import deque
from enum import Enum
from typing import Iterable, Mapping, Sequence


class CognitivePosture(str, Enum):
    """Enumerates deterministic qualitative stances derived from pressure."""

    STABLE = "stable"
    TENSE = "tense"
    OVERLOADED = "overloaded"


class LoadNarrative(str, Enum):
    """Low-resolution load narrative descriptor derived from posture history."""

    STABLE_OPERATION = "STABLE_OPERATION"
    ACCUMULATING_TENSION = "ACCUMULATING_TENSION"
    SUSTAINED_TENSION = "SUSTAINED_TENSION"
    OVERLOADED = "OVERLOADED"
    RECOVERING = "RECOVERING"


_COGNITIVE_POSTURE_VALUES = frozenset(posture.value for posture in CognitivePosture)
DEFAULT_POSTURE_HISTORY_WINDOW = 4
MAX_POSTURE_HISTORY_WINDOW = 256
MAX_POSTURE_HISTORY_SCAN = 4096
MAX_POSTURE_TEXT_CHARS = 32
MAX_POSTURE_TRANSITION_CHARS = 64


def normalize_cognitive_posture(value: str | CognitivePosture | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, CognitivePosture):
        return value.value
    if (type(value) is str and len(value) <= MAX_POSTURE_TEXT_CHARS
            and value.strip()):
        normalized = value.strip().lower()
        if normalized in _COGNITIVE_POSTURE_VALUES:
            return normalized
    return None


def _integer_value(value: object) -> int:
    """Return supported integer input, treating malformed values as zero."""

    if isinstance(value, bool):
        return 0
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        if len(value) > 20:
            return 0
        try:
            return int(value)
        except ValueError:
            return 0
    return 0


def update_posture_history(
    history: Iterable[str] | None,
    posture: str | CognitivePosture | None,
    *,
    window: int | None = DEFAULT_POSTURE_HISTORY_WINDOW,
) -> list[str]:
    """Return a bounded history window with the latest posture appended.

    Invalid or non-positive windows disable history. Positive windows are capped
    so callers cannot request unbounded snapshot growth. Input scanning is also
    bounded; oversized histories fail closed with an empty history.
    """

    if isinstance(window, bool) or not isinstance(window, int) or window <= 0:
        return []
    bounded_window = min(window, MAX_POSTURE_HISTORY_WINDOW)
    normalized_history: deque[str] = deque(maxlen=bounded_window)
    latest = normalize_cognitive_posture(posture)
    if isinstance(history, Sequence):
        scanned = 0
        for item in reversed(history):
            scanned += 1
            if scanned > MAX_POSTURE_HISTORY_SCAN:
                return []
            normalized = normalize_cognitive_posture(item)
            if normalized:
                normalized_history.append(normalized)
                if len(normalized_history) == bounded_window:
                    break
        chronological = list(reversed(normalized_history))
        if latest:
            chronological.append(latest)
        return chronological[-bounded_window:]
    elif history is not None:
        for index, item in enumerate(history):
            if index >= MAX_POSTURE_HISTORY_SCAN:
                return []
            normalized = normalize_cognitive_posture(item)
            if normalized:
                normalized_history.append(normalized)
    if latest:
        normalized_history.append(latest)
    return list(normalized_history)


def derive_posture_transition(history: Sequence[str]) -> dict[str, object]:
    """Derive bounded transition metadata, retaining one recent predecessor.

    A transition remains available on the second consecutive sample of the
    current posture so the recovery narrative can observe a just-prior tense or
    overloaded posture. Older transitions expire from this summary.
    """

    normalized: deque[str] = deque(maxlen=MAX_POSTURE_HISTORY_WINDOW)
    for index, item in enumerate(history):
        if index >= MAX_POSTURE_HISTORY_SCAN:
            return {"current_posture": None, "posture_duration": 0, "posture_transition": None}
        normalized_item = normalize_cognitive_posture(item)
        if normalized_item:
            normalized.append(normalized_item)
    if not normalized:
        return {"current_posture": None, "posture_duration": 0, "posture_transition": None}
    current = normalized[-1]
    duration = 1
    for previous in reversed(normalized[:-1]):
        if previous != current:
            break
        duration += 1
    transition = None
    prior_index = len(normalized) - duration - 1
    if duration <= 2 and prior_index >= 0:
        prior = normalized[prior_index]
        transition = f"{prior.upper()}→{current.upper()}"
    return {"current_posture": current, "posture_duration": duration, "posture_transition": transition}


def derive_load_narrative(
    posture_history: Sequence[str] | None,
    transitions: Mapping[str, object] | None,
) -> LoadNarrative:
    """Derive a deterministic, non-causal load narrative from posture history.

    A supplied transition summary is used only when posture history is absent.
    When samples are available, the current posture, duration, and transition
    are reconstructed from those samples so stale summaries cannot override
    the recorded sequence.

    Mapping rules (cycle-count-based only):
    - OVERLOADED: current posture is ``overloaded`` (any duration).
    - SUSTAINED_TENSION: current posture is ``tense`` with duration >= 3 cycles.
    - ACCUMULATING_TENSION: current posture is ``tense`` with duration < 3 cycles.
    - RECOVERING: current posture is ``stable`` after a tense/overloaded transition
      within the last 1-2 cycles.
    - STABLE_OPERATION: default baseline for steady stable posture or empty history.
    """

    history = posture_history or []
    if history:
        transition_data = derive_posture_transition(history)
        if transition_data.get("current_posture") is None:
            return LoadNarrative.STABLE_OPERATION
    else:
        transition_data = transitions
        if transition_data is None:
            transition_data = derive_posture_transition(history)
        elif not isinstance(transition_data, Mapping):
            return LoadNarrative.STABLE_OPERATION
    current_posture = normalize_cognitive_posture(transition_data.get("current_posture"))
    duration = _integer_value(transition_data.get("posture_duration"))
    transition = transition_data.get("posture_transition")
    if current_posture is None:
        return LoadNarrative.STABLE_OPERATION
    if current_posture == CognitivePosture.OVERLOADED.value:
        return LoadNarrative.OVERLOADED
    if current_posture == CognitivePosture.TENSE.value:
        if duration >= 3:
            return LoadNarrative.SUSTAINED_TENSION
        return LoadNarrative.ACCUMULATING_TENSION
    if current_posture == CognitivePosture.STABLE.value:
        prior = None
        if type(transition) is str and len(transition) <= MAX_POSTURE_TRANSITION_CHARS:
            source, separator, destination = transition.partition("→")
            if separator and normalize_cognitive_posture(destination) == current_posture:
                prior = normalize_cognitive_posture(source)
        if (prior in {CognitivePosture.TENSE.value, CognitivePosture.OVERLOADED.value}
                and 1 <= duration <= 2):
            return LoadNarrative.RECOVERING
        return LoadNarrative.STABLE_OPERATION
    return LoadNarrative.STABLE_OPERATION


def derive_cognitive_posture(pressure_snapshot: Mapping[str, object]) -> CognitivePosture:
    """Derive a qualitative posture from a deterministic pressure snapshot.

    Mapping rules:
    - OVERLOADED: one or more budgets exceeded
      (pressure_snapshot["overload"] is the literal boolean ``true``).
    - TENSE: pressure is accumulating but budgets are not exceeded (total_active_pressure > 0).
    - STABLE: pressure within budget (no overload and no active pressure).
    """

    overload = pressure_snapshot.get("overload") is True
    total_pressure = _integer_value(pressure_snapshot.get("total_active_pressure", 0))
    if overload:
        return CognitivePosture.OVERLOADED
    if total_pressure > 0:
        return CognitivePosture.TENSE
    return CognitivePosture.STABLE


__all__ = [
    "CognitivePosture",
    "LoadNarrative",
    "DEFAULT_POSTURE_HISTORY_WINDOW",
    "MAX_POSTURE_HISTORY_WINDOW",
    "MAX_POSTURE_HISTORY_SCAN",
    "MAX_POSTURE_TEXT_CHARS",
    "MAX_POSTURE_TRANSITION_CHARS",
    "normalize_cognitive_posture",
    "derive_cognitive_posture",
    "derive_load_narrative",
    "derive_posture_transition",
    "update_posture_history",
]
