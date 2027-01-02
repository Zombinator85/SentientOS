from __future__ import annotations

from pathlib import Path

import pytest

from tools.cognition_cycle_runner_process import (
    CycleRunnerProcessError,
    _parse_response,
    _parse_time_report,
    _request_command,
    _safe_failure_code,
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


@pytest.mark.parametrize(("treatment", "slug"), [
    ("primitive", "treat-primitive"),
    ("retained_procedure", "lib-treat-retained"),
    ("stitch_abstraction", "treat-stitch"),
    ("retained_static", "treat-static-v2"),
    ("retained_cumulative", "treat-cumulative-v2"),
    ("failure_conflict", "fail-conflict-v3"),
    ("failure_conflict_cached", "fail-conflict-cache-v6"),
    ("failure_conflict_uncached", "fc-uncached-v6"),
])
def test_treatment_runner_command_uses_only_its_provisioned_identity(
        treatment: str, slug: str, tmp_path: Path):
    identity, command = _request_command(role="treatment-runner",
        arm_condition=treatment, request_name="treatment-task.json",
        repository_root=tmp_path)

    assert identity == "sc-runner-" + slug
    assert command[:5] == ["unshare", "--net", "/usr/sbin/runuser", "-u",
        "sc-runner-" + slug]
    assert command[-3:] == ["-m",
        "tools.run_boolean_procedure_cycle_treatment_runner",
        "treatment-task.json"]
    assert "CUDA_VISIBLE_DEVICES=" in command


@pytest.mark.parametrize(("arm", "slug"), [
    ("no-history", "baseline-none"),
    ("static-relevant", "baseline-static"),
    ("cumulative-relevant", "baseline-cumulative"),
    ("irrelevant-history", "baseline-irrelevant"),
])
def test_baseline_runner_command_uses_only_its_provisioned_identity(
        arm: str, slug: str, tmp_path: Path):
    identity, command = _request_command(role="runner", arm_condition=arm,
        request_name="task-1.json", repository_root=tmp_path)

    assert identity == "sc-runner-" + slug
    assert command[:5] == ["unshare", "--net", "/usr/sbin/runuser", "-u",
        "sc-runner-" + slug]
    assert command[-3:] == ["-m", "tools.run_binary_policy_history_acquisition",
        "task-1.json"]
    assert "CUDA_VISIBLE_DEVICES=" in command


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


def test_oracle_command_accepts_only_the_fixed_source_close_name(
        tmp_path: Path):
    identity, command = _request_command(role="oracle", arm_condition=None,
        request_name="source-seed-close.json", repository_root=tmp_path)
    assert identity == "sentient-oracle"
    assert command[-1] == "source-seed-close.json"
    with pytest.raises(CycleRunnerProcessError,
            match="cycle_process_request_name_invalid"):
        _request_command(role="oracle", arm_condition=None,
            request_name="source-seed-close-anything.json",
            repository_root=tmp_path)
    with pytest.raises(CycleRunnerProcessError,
            match="cycle_process_request_name_invalid"):
        _request_command(role="oracle", arm_condition=None,
            request_name="arbitrary.json", repository_root=tmp_path)


def test_oracle_response_accepts_fixed_source_close_result_name():
    packet = (b'{"result_name":"source-seed-close.result.json",'
        b'"packet_digest":"sha256:' + b"a" * 64 + b'",'
        b'"authority":false}')
    assert _parse_response(role="oracle", output=packet)[
        "result_name"] == "source-seed-close.result.json"
    arbitrary = packet.replace(b"source-seed-close.result.json", b"other.result.json")
    with pytest.raises(CycleRunnerProcessError,
            match="cycle_process_response_invalid"):
        _parse_response(role="oracle", output=arbitrary)


def test_custodian_command_uses_only_the_fixed_action_router(tmp_path: Path):
    identity, command = _request_command(role="custodian",
        arm_condition=None, request_name="custodian-source.json",
        repository_root=tmp_path)

    assert identity == "sentient-custodian"
    assert command[:5] == ["unshare", "--net", "/usr/sbin/runuser", "-u",
        "sentient-custodian"]
    assert command[-3:] == ["-m", "tools.cognition_cycle_custodian_action",
        "custodian-source.json"]
    with pytest.raises(CycleRunnerProcessError,
            match="cycle_process_arm_invalid"):
        _request_command(role="custodian", arm_condition="ordinary-exposure",
            request_name="custodian-source.json", repository_root=tmp_path)


@pytest.mark.parametrize(("request_name", "argument"), [
    ("show-key", "--show-key"),
    ("initialize-key", "--initialize-key"),
    ("ensure-key", "--ensure-key"),
])
def test_oracle_control_command_has_only_public_key_actions(
        request_name: str, argument: str, tmp_path: Path):
    identity, command = _request_command(role="oracle-control",
        arm_condition=None, request_name=request_name,
        repository_root=tmp_path)
    assert identity == "sentient-oracle"
    assert command[-1] == argument
    with pytest.raises(CycleRunnerProcessError,
            match="cycle_process_request_name_invalid"):
        _request_command(role="oracle-control", arm_condition=None,
            request_name="arbitrary.json", repository_root=tmp_path)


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


def test_failure_code_extraction_never_returns_freeform_child_output():
    assert _safe_failure_code(stderr=b"baseline_feedback_request_invalid\n") == (
        "baseline_feedback_request_invalid")
    assert _safe_failure_code(stderr=(
        b"binary_history_freeze_private_directory_invalid\n")) == (
            "binary_history_freeze_private_directory_invalid")
    assert _safe_failure_code(stderr=(
        b"binary_history_overlap_audit_failed:sha256:"
        + b"d" * 64 + b"\n")) == (
            "binary_history_overlap_audit_failed:sha256:" + "d" * 64)
    assert _safe_failure_code(stderr=(
        b"Traceback (most recent call last):\n"
        b"ValueError: hidden input value 101\n")) is None
    assert _safe_failure_code(stderr=(
        b"/var/lib/sentient-cycle/private/file.json: permission denied\n")) is None
    assert _safe_failure_code(stderr=b"baseline_bad code\n") is None


def test_runner_response_is_an_answer_free_status_packet():
    packet = (b'{"response_name":"task-1.response.json",'
        b'"response_digest":"sha256:' + b"a" * 64 +
        b'","status":"proposal_pending"}')
    assert _parse_response(role="runner", output=packet)["status"] == (
        "proposal_pending")
    rejected = packet.replace(b"proposal_pending", b"rejected_and_excluded")
    assert _parse_response(role="runner", output=rejected)["status"] == (
        "rejected_and_excluded")
    for status in ("feedback_pending", "candidate", "abstained"):
        packet = (b'{"response_name":"task-1.response.json",'
            b'"response_digest":"sha256:' + b"c" * 64 +
            b'","status":"' + status.encode("ascii") + b'"}')
        assert _parse_response(role="runner", output=packet)["status"] == status
    with pytest.raises(CycleRunnerProcessError,
            match="cycle_process_response_invalid"):
        _parse_response(role="runner", output=packet[:-1] +
            b',"answer":"hidden"}')


def test_treatment_runner_response_accepts_pending_qualification_only():
    packet = (b'{"response_name":"treatment.response.json",'
        b'"response_digest":"sha256:' + b"d" * 64 +
        b'","status":"qualification_pending"}')
    assert _parse_response(role="treatment-runner", output=packet)[
        "status"] == "qualification_pending"


def test_oracle_response_rejects_authority_or_extra_result_fields():
    packet = (b'{"result_name":"cycle-score-g0.result.json",'
        b'"packet_digest":"sha256:' + b"b" * 64 +
        b'","authority":false}')
    assert _parse_response(role="oracle", output=packet)["authority"] is False
    elevated = packet.replace(b'false', b'true')
    with pytest.raises(CycleRunnerProcessError,
            match="cycle_process_response_invalid"):
        _parse_response(role="oracle", output=elevated)


def test_custodian_response_binds_safe_action_summary_digest():
    from tools.cognition_cycle_custodian_action import _canonical, _digest

    semantic = {"action": "prepare_source",
        "result_summary": {"source_task_count": 18}, "authority": False}
    packet = {**semantic, "result_digest": _digest(semantic)}
    assert _parse_response(role="custodian",
        output=_canonical(packet))["action"] == "prepare_source"
    changed = {**packet, "result_summary": {"source_task_count": 19}}
    with pytest.raises(CycleRunnerProcessError,
            match="cycle_process_response_invalid"):
        _parse_response(role="custodian", output=_canonical(changed))


def test_custodian_response_accepts_binary_history_freeze_summary():
    from tools.cognition_cycle_custodian_action import _canonical, _digest

    semantic = {"action": "prepare_binary_history_baseline",
        "result_summary": {"target_task_count": 18,
            "source_task_count": 14, "answer_values_recorded": False},
        "authority": False}
    packet = {**semantic, "result_digest": _digest(semantic)}

    assert _parse_response(role="custodian",
        output=_canonical(packet))["action"] == (
            "prepare_binary_history_baseline")


def test_custodian_response_accepts_failure_conflict_freeze_summary():
    from tools.cognition_cycle_custodian_action import _canonical, _digest

    semantic = {"action": "prepare_failure_conflict_pilot",
        "result_summary": {"task_count": 12, "generation_count": 3,
            "source_archive_digest": "sha256:" + "a" * 64,
            "answer_values_recorded": False, "authority": False},
        "authority": False}
    packet = {**semantic, "result_digest": _digest(semantic)}

    assert _parse_response(role="custodian",
        output=_canonical(packet))["action"] == (
            "prepare_failure_conflict_pilot")


def test_custodian_response_accepts_failure_conflict_cache_ablation_freeze_summary():
    from tools.cognition_cycle_custodian_action import _canonical, _digest

    semantic = {"action": "prepare_failure_conflict_cache_ablation_pilot",
        "result_summary": {"task_count": 12, "generation_count": 3,
            "answer_values_recorded": False, "authority": False},
        "authority": False}
    packet = {**semantic, "result_digest": _digest(semantic)}

    assert _parse_response(role="custodian",
        output=_canonical(packet))["action"] == (
            "prepare_failure_conflict_cache_ablation_pilot")


def test_custodian_response_accepts_shared_prefix_freeze_summary():
    from tools.cognition_cycle_custodian_action import _canonical, _digest

    semantic = {"action": "prepare_shared_prefix_support_pilot",
        "result_summary": {"task_count": 12, "generation_count": 3,
            "source_archive_digest": "sha256:" + "a" * 64,
            "answer_values_recorded": False, "authority": False},
        "authority": False}
    packet = {**semantic, "result_digest": _digest(semantic)}

    assert _parse_response(role="custodian",
        output=_canonical(packet))["action"] == (
            "prepare_shared_prefix_support_pilot")


def test_custodian_response_accepts_procedure_history_generation_material():
    from tools.cognition_cycle_custodian_action import _canonical, _digest

    semantic = {"action": "build_procedure_history_generation_material",
        "result_summary": {"generation_index": 0,
            "answer_values_recorded": False, "authority": False},
        "authority": False}
    packet = {**semantic, "result_digest": _digest(semantic)}

    assert _parse_response(role="custodian",
        output=_canonical(packet))["action"] == (
            "build_procedure_history_generation_material")
    changed = {**packet, "result_summary": {
        **semantic["result_summary"], "answer_values_recorded": True}}
    with pytest.raises(CycleRunnerProcessError,
            match="cycle_process_response_invalid"):
        _parse_response(role="custodian", output=_canonical(changed))


def test_custodian_response_accepts_native_query_pilot_aggregate_only_summary():
    from tools.cognition_cycle_custodian_action import _canonical, _digest

    semantic = {"action": "prepare_native_query_policy_pilot",
        "result_summary": {"task_count": 6, "generation_count": 3,
            "tasks_per_generation": 2,
            "query_arm_eligible_task_count": 6,
            "grammar_representable_task_count": 6,
            "target_in_bounded_pool_task_count": 6,
            "candidate_pool_complete_task_count": 0,
            "query_inputs_globally_disjoint_from_task_probes": True,
            "heldout_answers_accessed": False,
            "model_inference": False, "cuda_used": False,
            "gpu_used": False, "authority": False},
        "authority": False}
    packet = {**semantic, "result_digest": _digest(semantic)}

    assert _parse_response(role="custodian",
        output=_canonical(packet))["action"] == (
            "prepare_native_query_policy_pilot")
    changed = {**packet, "result_summary": {
        **semantic["result_summary"], "heldout_answers_accessed": True}}
    with pytest.raises(CycleRunnerProcessError,
            match="cycle_process_response_invalid"):
        _parse_response(role="custodian", output=_canonical(changed))

def test_custodian_response_accepts_stitch_template_publication_summary():
    from tools.cognition_cycle_custodian_action import _canonical, _digest

    semantic = {"action": "publish_stitch_templates",
        "result_summary": {
            "status": "stitch_template_inventory_published_no_templates",
            "source_archive_digest": "sha256:" + "a" * 64,
            "source_result_digest": "sha256:" + "b" * 64,
            "inventory_digest": "sha256:" + "c" * 64,
            "source_procedure_count": 6, "template_count": 0,
            "stitch_version": "0.1.29", "iterations_requested": 1,
            "max_arity": 3, "all_source_round_trips_verified": True,
            "qualification_inherited": False,
            "qualification_answers_accessed": False,
            "heldout_answers_accessed": False,
            "inventory_file_published": "stitch-template-inventory-"
                + "a" * 64 + ".json",
            "model_inference": False, "cuda_used": False,
            "authority": False},
        "authority": False}
    packet = {**semantic, "result_digest": _digest(semantic)}

    assert _parse_response(role="custodian",
        output=_canonical(packet))["action"] == "publish_stitch_templates"
    changed = {**packet, "result_summary": {
        **semantic["result_summary"], "authority": True}}
    with pytest.raises(CycleRunnerProcessError,
            match="cycle_process_response_invalid"):
        _parse_response(role="custodian", output=_canonical(changed))


def test_oracle_control_response_exposes_only_public_identity():
    packet = (b'{"signing_key_id":"cycle-oracle-0123456789abcdef",'
        b'"oracle_public_key_hex":"' + b"a" * 64 + b'",'
        b'"authority":false}')
    assert _parse_response(role="oracle-control", output=packet)[
        "authority"] is False
    with pytest.raises(CycleRunnerProcessError,
            match="cycle_process_response_invalid"):
        _parse_response(role="oracle-control",
            output=packet.replace(b"false", b"true"))


def test_process_response_rejects_duplicate_fields():
    packet = (b'{"response_name":"task-1.response.json",'
        b'"response_name":"task-2.response.json",'
        b'"response_digest":"sha256:' + b"a" * 64 +
        b'","status":"proposal_pending"}')
    with pytest.raises(CycleRunnerProcessError,
            match="cycle_process_response_invalid"):
        _parse_response(role="runner", output=packet)
