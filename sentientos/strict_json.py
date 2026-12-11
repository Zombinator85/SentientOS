"""Strict JSON decoding for evidence and model-response boundaries."""
from __future__ import annotations

import json
import math
from typing import Any


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate_json_object_key")
        value[key] = item
    return value


def _finite_float(value: str) -> float:
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ValueError("nonfinite_json_number")
    return parsed


def _reject_constant(value: str) -> None:
    raise ValueError("nonstandard_json_constant:" + value)


def strict_json_loads(value: str | bytes | bytearray) -> Any:
    """Decode JSON while rejecting duplicate keys and nonfinite numbers."""
    return json.loads(value, object_pairs_hook=_unique_object,
        parse_float=_finite_float, parse_constant=_reject_constant)
