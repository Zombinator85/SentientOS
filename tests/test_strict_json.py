from __future__ import annotations

import pytest

from sentientos.canonical_memory import _strict_json_loads as load_memory_json
from sentientos.resident_developmental_writeback import (
    DevelopmentalWritebackError,
    _strict_json_loads as load_writeback_json,
)
from sentientos.strict_json import strict_json_loads

pytestmark = pytest.mark.no_legacy_skip


@pytest.mark.parametrize("payload", [
    '{"record": {"value": 1, "value": 2}}',
    '{"value": NaN}',
    '{"value": Infinity}',
    '{"value": -Infinity}',
    '{"value": 1e10000}',
])
def test_strict_json_rejects_ambiguous_and_nonfinite_values(payload: str) -> None:
    with pytest.raises(ValueError):
        strict_json_loads(payload)


def test_strict_json_accepts_utf8_bytes_and_regular_json_numbers() -> None:
    assert strict_json_loads(b'{"count": 2, "ratio": 1.25}') == {
        "count": 2, "ratio": 1.25}


@pytest.mark.parametrize(("loader", "expected"), [
    (load_writeback_json, "stored_payload_duplicate_json_key"),
    (load_memory_json, "canonical_memory_duplicate_json_key"),
])
def test_memory_loaders_preserve_boundary_specific_duplicate_key_errors(
        loader, expected: str) -> None:
    with pytest.raises(ValueError, match=expected):
        loader('{"record": 1, "record": 2}')


def test_writeback_loader_preserves_its_domain_error_type() -> None:
    with pytest.raises(DevelopmentalWritebackError,
            match="stored_payload_nonfinite_json_number"):
        load_writeback_json('{"value": 1e10000}')


@pytest.mark.parametrize(("payload", "expected"), [
    ('{"value": NaN}', "canonical_memory_nonfinite_json_constant:NaN"),
    ('{"value": 1e10000}', "canonical_memory_nonfinite_json_number"),
])
def test_canonical_memory_loader_preserves_nonfinite_error_codes(
        payload: str, expected: str) -> None:
    with pytest.raises(ValueError, match=expected):
        load_memory_json(payload)
