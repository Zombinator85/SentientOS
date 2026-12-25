from __future__ import annotations

from pathlib import Path

import pytest

from tools.cognition_cycle_runner_process import (
    CycleRunnerProcessError,
    _parse_response,
    _parse_time_report,
    _request_command,
)


pytestmark = pytest.mark.no_legacy_skip


def test_runner_command_is_fixed_to_one_arm_and_clears_parent_environment(
        tmp_path: Path):
    identity, command = _request_command(role="runner",
        arm_condition="no-library-cumulative-history",
        request_name="task-1.json", repository_root=tmp_path)

    assert identity == "sc-runner-nolib-cum"
    assert command[:5] == ["unshare", "--net", "/usr/sbin/runuser", "-u",
        "sc-runner-nolib-cum"]
    assert "--preserve-environment" not in command
    assert "-i" in command
    assert f"PYTHONPATH={tmp_path.resolve()}" in command
    assert "CUDA_VISIBLE_DEVICES=" in command
    assert command[-3:] == ["-m", "tools.run_boolean_procedure_cycle_acquisition",
        "task-1.json"]


def test_oracle_command_does_not_accept_an_arm_or_arbitrary_entrypoint(
        tmp_path: Path):
    identity, command = _request_command(role="oracle", arm_condition=None,
        request_name="cycle-score-g0.json", repository_root=tmp_path)

    assert identity == "sentient-oracle"
    assert command[:5] == ["unshare", "--net", "/usr/sbin/runuser", "-u",
        "sentient-oracle"]
    assert command[-3:] == ["-m", "tools.score_boolean_procedure_cycle_packets",
        "cycle-score-g0.json"]
    with pytest.raises(CycleRunnerProcessError,
            match="cycle_process_arm_invalid"):
        _request_command(role="oracle", arm_condition="ordinary-exposure",
            request_name="cycle-score-g0.json", repository_root=tmp_path)


@pytest.mark.parametrize("request_name", [
    "../secret.json", "/tmp/request.json", "runner;touch-pwn.json", "",
])
def test_request_name_cannot_escape_the_fixed_inbox(request_name, tmp_path):
    with pytest.raises(CycleRunnerProcessError,
            match="cycle_process_request_name_invalid"):
        _request_command(role="runner", arm_condition="ordinary-exposure",
            request_name=request_name, repository_root=tmp_path)


def test_process_measurements_require_bounded_well_formed_values():
    assert _parse_time_report("0.10\t0.20\t4096\n") == (
        300_000_000, 4_194_304)
    assert _parse_time_report(
        "Command exited with non-zero status 2\n0.10\t0.20\t4096\n") == (
            300_000_000, 4_194_304)
    with pytest.raises(CycleRunnerProcessError,
            match="cycle_process_measurement_invalid"):
        _parse_time_report("nan\t0.20\t4096\n")
    with pytest.raises(CycleRunnerProcessError,
            match="cycle_process_measurement_invalid"):
        _parse_time_report("0.10\t0.20\t-1\n")


def test_runner_response_is_an_answer_free_status_packet():
    packet = (b'{"response_name":"task-1.response.json",'
        b'"response_digest":"sha256:' + b"a" * 64 +
        b'","status":"proposal_pending"}')
    assert _parse_response(role="runner", output=packet)["status"] == (
        "proposal_pending")
    with pytest.raises(CycleRunnerProcessError,
            match="cycle_process_response_invalid"):
        _parse_response(role="runner", output=packet[:-1] +
            b',"answer":"hidden"}')


def test_oracle_response_rejects_authority_or_extra_result_fields():
    packet = (b'{"result_name":"cycle-score-g0.result.json",'
        b'"packet_digest":"sha256:' + b"b" * 64 +
        b'","authority":false}')
    assert _parse_response(role="oracle", output=packet)["authority"] is False
    elevated = packet.replace(b'false', b'true')
    with pytest.raises(CycleRunnerProcessError,
            match="cycle_process_response_invalid"):
        _parse_response(role="oracle", output=elevated)


def test_process_response_rejects_duplicate_fields():
    packet = (b'{"response_name":"task-1.response.json",'
        b'"response_name":"task-2.response.json",'
        b'"response_digest":"sha256:' + b"a" * 64 +
        b'","status":"proposal_pending"}')
    with pytest.raises(CycleRunnerProcessError,
            match="cycle_process_response_invalid"):
        _parse_response(role="runner", output=packet)
