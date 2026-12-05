"""Deterministic global workspace spotlight selection."""

from __future__ import annotations

from copy import deepcopy
import math
from typing import Any, Dict, List, Mapping


class GlobalWorkspace:
    """Compute a deterministic attention spotlight for a cognition cycle."""

    def __init__(self) -> None:
        """Initialize empty spotlight state."""

    def compute_spotlight(
        self,
        qualia: Mapping[str, Any],
        meta_notes: List[Mapping[str, Any]],
        ethics: Mapping[str, Any] | None,
        reflection: Mapping[str, Any],
        identity_summary: Mapping[str, Any],
    ) -> Dict[str, Any]:
        """
        Deterministically choose a dominant focus theme.

        Returns:
            {
                "focus": "ethics|tension|identity|uncertainty|planning|reflection",
                "drivers": {...}
            }
        """

        qualia_snapshot = deepcopy(qualia or {})
        meta_snapshot = [deepcopy(note) for note in (meta_notes or [])]
        ethics_snapshot = deepcopy(ethics or {})
        reflection_snapshot = deepcopy(reflection or {})
        identity_snapshot = deepcopy(identity_summary or {})

        drivers = self._derive_drivers(
            qualia_snapshot, meta_snapshot, ethics_snapshot, reflection_snapshot, identity_snapshot
        )

        if drivers["ethical_conflict"]:
            focus = "ethics"
        elif drivers["tension_rising"]:
            focus = "tension"
        elif drivers["identity_shift"]:
            focus = "identity"
        elif drivers["metacog_dense"]:
            focus = "reflection"
        else:
            focus = "planning"

        return {"focus": focus, "drivers": drivers}

    def _derive_drivers(
        self,
        qualia: Mapping[str, Any],
        meta_notes: List[Mapping[str, Any]],
        ethics: Mapping[str, Any],
        reflection: Mapping[str, Any],
        identity_summary: Mapping[str, Any],
    ) -> Dict[str, Any]:
        conflict_count = self._count_conflicts(ethics)
        severity_label = self._extract_severity(ethics)
        metacog_density = len(meta_notes)
        qualia_tension = self._qualia_tension(qualia)
        reflection_volatility = self._reflection_volatility(reflection)
        identity_shift = self._identity_shift(identity_summary)

        ethical_conflict = conflict_count >= 2 or severity_label in {"high", "critical"}
        tension_rising = qualia_tension >= 1.0 or reflection_volatility == "rising"
        metacog_dense = metacog_density >= 3

        return {
            "conflict_count": conflict_count,
            "conflict_severity": severity_label,
            "qualia_tension": qualia_tension,
            "reflection_volatility": reflection_volatility,
            "identity_shift": identity_shift,
            "metacog_density": metacog_density,
            "ethical_conflict": ethical_conflict,
            "tension_rising": tension_rising,
            "metacog_dense": metacog_dense,
        }

    def _count_conflicts(self, ethics: Mapping[str, Any]) -> int:
        conflicts = ethics.get("conflicts") if isinstance(ethics, Mapping) else []
        if not isinstance(conflicts, list):
            return 0
        return len(conflicts)

    def _extract_severity(self, ethics: Mapping[str, Any]) -> str:
        if not isinstance(ethics, Mapping):
            return "none"
        severity = ethics.get("severity") or ethics.get("signal") or ethics.get("ethical_signal")
        if isinstance(severity, str):
            return severity
        return "none"

    def _qualia_tension(self, qualia: Mapping[str, Any]) -> float:
        if not isinstance(qualia, Mapping):
            return 0.0
        tension = self._finite_signal(qualia.get("tension"))
        if tension is not None:
            return tension

        errors = self._finite_signal(qualia.get("errors"))
        novelty = self._finite_signal(qualia.get("novelty"))
        progress = self._finite_signal(qualia.get("progress"))
        numeric_parts = [value for value in (errors, novelty) if value is not None]
        if progress is not None:
            numeric_parts.append(1.0 - progress)
        if not numeric_parts:
            return 0.0
        return math.fsum(value / len(numeric_parts) for value in numeric_parts)

    @staticmethod
    def _finite_signal(value: Any) -> float | None:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        try:
            normalized = float(value)
        except (OverflowError, ValueError):
            return None
        return normalized if math.isfinite(normalized) else None

    def _reflection_volatility(self, reflection: Mapping[str, Any]) -> str:
        if not isinstance(reflection, Mapping):
            return "stable"
        trend = reflection.get("trend_summary")
        if isinstance(trend, Mapping):
            volatility = trend.get("volatility")
            if isinstance(volatility, str):
                return volatility
            tension = trend.get("tension")
            if isinstance(tension, str):
                return tension
        return "stable"

    def _identity_shift(self, identity_summary: Mapping[str, Any]) -> bool:
        if not isinstance(identity_summary, Mapping):
            return False
        core_themes = identity_summary.get("core_themes")
        if not isinstance(core_themes, Mapping):
            return False
        values = list(core_themes.values())
        if any(value in {"shifting", "volatile"} for value in values if isinstance(value, str)):
            return True
        return False
