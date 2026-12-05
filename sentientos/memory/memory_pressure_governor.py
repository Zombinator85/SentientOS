"""Read-only pressure governor for memory flows.

Incomplete measurements produce an explicit unknown status, request slowdown,
and never increase archival aggressiveness.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Mapping


@dataclass(frozen=True)
class PressureAdvisory:
    pressure: float | None
    slow_down: bool
    archive_aggressiveness: float
    notes: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "pressure": self.pressure,
            "slow_down": self.slow_down,
            "archive_aggressiveness": self.archive_aggressiveness,
            "notes": list(self.notes),
        }


class MemoryPressureGovernor:
    """Compute advisory pressure without mutating any upstream ledgers."""

    def __init__(
        self,
        context_budget_bytes: int = 512_000,
        archive_capacity_per_cycle: float = 12.0,
        ledger_growth_capacity: float = 500.0,
        slowdown_threshold: float = 0.72,
    ) -> None:
        if type(context_budget_bytes) is not int or context_budget_bytes < 1:
            raise ValueError("context_budget_bytes_invalid")
        self.context_budget_bytes = context_budget_bytes
        self.archive_capacity_per_cycle = self._positive_finite(
            archive_capacity_per_cycle, "archive_capacity_per_cycle")
        self.ledger_growth_capacity = self._positive_finite(
            ledger_growth_capacity, "ledger_growth_capacity")
        self.slowdown_threshold = self._finite_number(
            slowdown_threshold, "slowdown_threshold")
        if not 0.0 <= self.slowdown_threshold <= 1.0:
            raise ValueError("slowdown_threshold_invalid")

    @staticmethod
    def _finite_number(value: object, name: str) -> float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(name + "_invalid")
        try:
            number = float(value)
        except (OverflowError, TypeError, ValueError) as exc:
            raise ValueError(name + "_invalid") from exc
        if not math.isfinite(number):
            raise ValueError(name + "_invalid")
        return number

    @classmethod
    def _positive_finite(cls, value: object, name: str) -> float:
        number = cls._finite_number(value, name)
        if number <= 0.0:
            raise ValueError(name + "_invalid")
        return number

    def evaluate(
        self,
        context_pruner_output: Mapping[str, object],
        archive_rate_per_cycle: float,
        ledger_growth_velocity: float,
    ) -> dict[str, object]:
        totals = (context_pruner_output.get("totals")
            if isinstance(context_pruner_output, Mapping) else None)
        raw_context_bytes = totals.get("bytes") if isinstance(totals, Mapping) else None
        context_bytes = (raw_context_bytes if type(raw_context_bytes) is int
            and raw_context_bytes >= 0 else None)
        try:
            archive_rate = self._finite_number(archive_rate_per_cycle,
                "archive_rate_per_cycle")
        except ValueError:
            archive_rate = None
        try:
            ledger_growth = self._finite_number(ledger_growth_velocity,
                "ledger_growth_velocity")
        except ValueError:
            ledger_growth = None
        if (context_bytes is None or archive_rate is None or ledger_growth is None
                or archive_rate < 0.0 or ledger_growth < 0.0):
            advisory = PressureAdvisory(pressure=None, slow_down=True,
                archive_aggressiveness=0.0,
                notes=("Memory pressure unavailable: telemetry incomplete or invalid",
                    "Conservative slow-down advisory"))
            return {"status": "telemetry_incomplete", "pressure": None,
                "advisory": advisory,
                "inputs": {"context_bytes": context_bytes,
                    "archive_rate_per_cycle": archive_rate,
                    "ledger_growth_velocity": ledger_growth}}

        context_pressure = min(context_bytes, self.context_budget_bytes) / self.context_budget_bytes
        archive_pressure = (1.0 if archive_rate >= self.archive_capacity_per_cycle
            else archive_rate / self.archive_capacity_per_cycle)
        ledger_pressure = (1.0 if ledger_growth >= self.ledger_growth_capacity
            else ledger_growth / self.ledger_growth_capacity)

        pressure_score = self._clamp(0.5 * context_pressure + 0.25 * archive_pressure + 0.25 * ledger_pressure)
        advisory = PressureAdvisory(
            pressure=round(pressure_score, 3),
            slow_down=pressure_score >= self.slowdown_threshold,
            archive_aggressiveness=round(self._clamp(pressure_score + archive_pressure * 0.25), 3),
            notes=self._notes(context_bytes, archive_rate_per_cycle, ledger_growth_velocity, pressure_score),
        )

        return {
            "status": "complete",
            "pressure": advisory.pressure,
            "advisory": advisory,
            "inputs": {
                "context_bytes": context_bytes,
                "archive_rate_per_cycle": archive_rate,
                "ledger_growth_velocity": ledger_growth,
            },
        }

    def _clamp(self, value: float) -> float:
        return max(0.0, min(1.0, value))

    def _notes(
        self, context_bytes: float, archive_rate_per_cycle: float, ledger_growth_velocity: float, pressure_score: float
    ) -> tuple[str, ...]:
        notes: list[str] = []
        if pressure_score < 0.25:
            notes.append("Memory pressure nominal")
        if context_bytes >= self.context_budget_bytes:
            notes.append("Context footprint at or above budget")
        if archive_rate_per_cycle > self.archive_capacity_per_cycle:
            notes.append("Archive velocity exceeds capacity")
        if ledger_growth_velocity > self.ledger_growth_capacity:
            notes.append("Ledger growth exceeds velocity budget")
        if pressure_score >= self.slowdown_threshold:
            notes.append("Advisory slow-down triggered")
        return tuple(notes)


__all__ = ["MemoryPressureGovernor", "PressureAdvisory"]
