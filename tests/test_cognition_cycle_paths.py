from __future__ import annotations

from pathlib import Path

import pytest

from tools.cognition_cycle_paths import (
    BASE_ROOT,
    RUN_ID_ENV,
    cycle_root,
    cycle_run_environment,
    cycle_run_id,
)


pytestmark = pytest.mark.no_legacy_skip


def test_cycle_root_preserves_legacy_default_when_no_run_id(monkeypatch):
    monkeypatch.delenv(RUN_ID_ENV, raising=False)

    assert cycle_run_id() is None
    assert cycle_root() == BASE_ROOT
    assert cycle_run_environment() == {}


def test_cycle_run_id_selects_only_a_validated_child_namespace(monkeypatch):
    monkeypatch.setenv(RUN_ID_ENV, "sequence-pilot-20261227")

    assert cycle_run_id() == "sequence-pilot-20261227"
    assert cycle_root() == BASE_ROOT / "runs" / "sequence-pilot-20261227"
    assert cycle_run_environment() == {
        RUN_ID_ENV: "sequence-pilot-20261227"}


@pytest.mark.parametrize("run_id", [
    "", "../legacy", "..", "UPPERCASE", "space id", "/tmp/outside",
    "a" * 49,
])
def test_invalid_run_id_fails_closed(monkeypatch, run_id: str):
    monkeypatch.setenv(RUN_ID_ENV, run_id)

    with pytest.raises(ValueError, match="cycle_run_id_invalid"):
        cycle_root()


def test_run_namespace_is_propagated_into_isolated_runner_command(
        monkeypatch, tmp_path: Path):
    from tools.cognition_cycle_runner_process import _request_command

    monkeypatch.setenv(RUN_ID_ENV, "sequence-pilot-20261227")
    identity, command = _request_command(role="runner",
        arm_condition="no-library-cumulative-history",
        request_name="task-1.json", repository_root=tmp_path)

    assert identity == "sc-runner-nolib-cum"
    assert "SENTIENT_CYCLE_RUN_ID=sequence-pilot-20261227" in command
