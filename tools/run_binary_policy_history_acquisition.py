"""Run one restartable binary-policy acquisition step inside a baseline arm.

The runner receives only its answer-free candidate archive, acquisition probe
pool, one-bit oracle feedback, and its own JSON session state. It cannot read
the custodian roster or held-out answers. Process isolation and packet routing
are provided by ``cognition_cycle_runner_process``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import stat
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from tools.cognition_cycle_paths import cycle_root
from work.binary_policy_history_acquisition import (
    advance_binary_policy_history_acquisition_session,
    begin_binary_policy_history_acquisition_session,
)
from work.binary_policy_history_baseline_scorer import (
    verify_binary_policy_history_feedback_receipt,
)
from sentientos.experimental_binary_feedback_acquisition import (
    QUERY_POLICY_FIRST_SPLIT,
    QUERY_POLICY_MAX_ENTROPY,
)


REQUEST_SCHEMA = "sentientos.binary_policy_history_runner_request:v1"
OUTPUT_SCHEMA = "sentientos.binary_policy_history_runner_output:v1"
_ROOT = cycle_root()
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")
_NAME = re.compile(r"[A-Za-z0-9_.-]{1,180}\.json\Z")
_MAX_REQUEST_BYTES = 32 * 1024 * 1024
_ARMS = {
    "no-history": "baseline-none",
    "static-relevant": "baseline-static",
    "cumulative-relevant": "baseline-cumulative",
    "irrelevant-history": "baseline-irrelevant",
}
_PINS = {"protocol_digest", "scorer_software_digest", "signing_key_id"}


class BinaryPolicyRunnerError(ValueError):
    """A baseline arm request or feedback packet violates its closed schema."""


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _valid_digest(value: Any) -> bool:
    return isinstance(value, str) and _DIGEST.fullmatch(value) is not None


def _validate_request(*, request: Mapping[str, Any],
        arm_condition: str | None = None) -> dict[str, Any]:
    if not isinstance(request, Mapping):
        raise BinaryPolicyRunnerError("binary_runner_request_invalid")
    action = request.get("action")
    common = {"schema_version", "action", "arm_condition", *_PINS,
        "task_digest", "task_family_id", "policy_selection_receipt_digest",
        "oracle_public_key_hex"}
    if action == "begin":
        expected = common | {"candidates", "acquisition_probe_pool",
            "selected_query_policy_id"}
        optional = {"max_feedback_labels"}
    elif action == "advance":
        expected = common | {"session", "feedback_packet"}
        optional = set()
    else:
        raise BinaryPolicyRunnerError("binary_runner_action_invalid")
    value = dict(request)
    if (not expected <= set(value) or not set(value) <= expected | optional
            or value.get("schema_version") != REQUEST_SCHEMA
            or value.get("arm_condition") not in _ARMS
            or (arm_condition is not None
                and value.get("arm_condition") != arm_condition)
            or not all(_valid_digest(value.get(key)) for key in (
                "protocol_digest", "scorer_software_digest", "task_digest",
                "policy_selection_receipt_digest"))
            or not isinstance(value.get("signing_key_id"), str)
            or _ID.fullmatch(value["signing_key_id"]) is None
            or not isinstance(value.get("task_family_id"), str)
            or _ID.fullmatch(value["task_family_id"]) is None
            or not isinstance(value.get("oracle_public_key_hex"), str)
            or re.fullmatch(r"[0-9a-f]{64}",
                value["oracle_public_key_hex"]) is None):
        raise BinaryPolicyRunnerError("binary_runner_request_invalid")
    if action == "begin":
        candidates = value.get("candidates")
        probes = value.get("acquisition_probe_pool")
        if (not isinstance(candidates, list) or not candidates
                or not isinstance(probes, list) or not probes
                or ("max_feedback_labels" in value
                    and (type(value["max_feedback_labels"]) is not int
                        or value["max_feedback_labels"] < 0
                        or value["max_feedback_labels"] > len(probes)))
                or any(not isinstance(row, Mapping)
                    or row.get("task_family_id") != value["task_family_id"]
                    for row in candidates)
                or value.get("selected_query_policy_id") not in {
                    QUERY_POLICY_FIRST_SPLIT, QUERY_POLICY_MAX_ENTROPY}):
            raise BinaryPolicyRunnerError("binary_runner_begin_scope_invalid")
    else:
        session = value.get("session")
        packet = value.get("feedback_packet")
        if (not isinstance(session, Mapping)
                or session.get("task_digest") != value["task_digest"]
                or session.get("task_family_id") != value["task_family_id"]
                or session.get("policy_selection_receipt_digest")
                    != value["policy_selection_receipt_digest"]
                or not isinstance(packet, Mapping)
                or set(packet) != {"schema_version", "feedback", "receipt",
                    "raw_target_output_released", "authority"}
                or packet.get("schema_version")
                    != "sentientos.binary_policy_history_oracle_feedback:v1"
                or packet.get("raw_target_output_released") is not False
                or packet.get("authority") is not False
                or not isinstance(packet.get("feedback"), Mapping)
                or not isinstance(packet.get("receipt"), Mapping)):
            raise BinaryPolicyRunnerError("binary_runner_advance_scope_invalid")
    return value


def _run_step(*, request: Mapping[str, Any],
        arm_condition: str | None = None) -> dict[str, Any]:
    value = _validate_request(request=request, arm_condition=arm_condition)
    if value["action"] == "begin":
        session = begin_binary_policy_history_acquisition_session(
            task_digest=value["task_digest"],
            task_family_id=value["task_family_id"],
            candidates=value["candidates"],
            acquisition_probe_pool=value["acquisition_probe_pool"],
            selected_query_policy_id=value["selected_query_policy_id"],
            policy_selection_receipt_digest=(
                value["policy_selection_receipt_digest"]),
            max_feedback_labels=value.get("max_feedback_labels"))
        result = advance_binary_policy_history_acquisition_session(
            session=session)
    else:
        receipt = value["feedback_packet"]["receipt"]
        feedback = value["feedback_packet"]["feedback"]
        public_key = bytes.fromhex(value["oracle_public_key_hex"])

        def verify(*, evidence_ref: Mapping[str, Any],
                expected_bindings: Mapping[str, Any]) -> Mapping[str, Any]:
            return verify_binary_policy_history_feedback_receipt(
                evidence_ref=evidence_ref,
                expected_bindings=expected_bindings, receipt=receipt,
                protocol_digest=value["protocol_digest"],
                scorer_software_digest=value["scorer_software_digest"],
                signing_key_id=value["signing_key_id"], public_key=public_key)

        result = advance_binary_policy_history_acquisition_session(
            session=value["session"], feedback=feedback,
            feedback_evidence_verifier=verify)
    response = result.get("response")
    status = ("feedback_pending" if result.get("feedback_request") is not None
        else response.get("status") if isinstance(response, Mapping)
        else "invalid")
    semantic = {"schema_version": OUTPUT_SCHEMA,
        "action": value["action"], "arm_condition": value["arm_condition"],
        "task_digest": value["task_digest"],
        "protocol_digest": value["protocol_digest"],
        "scorer_software_digest": value["scorer_software_digest"],
        "signing_key_id": value["signing_key_id"],
        "policy_selection_receipt_digest": value[
            "policy_selection_receipt_digest"],
        "status": status, "session": result["session"],
        "feedback_request": result.get("feedback_request"),
        "response": response,
        "acquisition_receipt": result.get("acquisition_receipt"),
        "target_output_value_accessed": False, "authority": False}
    return {**semantic, "packet_digest": _digest(semantic)}


def run_binary_policy_history_step(*, request: Mapping[str, Any],
        arm_condition: str | None = None) -> dict[str, Any]:
    """Apply one answer-free begin/feedback step under an arm identity."""
    return _run_step(request=request, arm_condition=arm_condition)


def _current_arm_paths() -> tuple[str, Path, Path, int, int]:
    if os.name != "posix" or not hasattr(os, "geteuid"):
        raise BinaryPolicyRunnerError("binary_runner_requires_wsl_uid")
    import grp
    import pwd

    entry = pwd.getpwuid(os.geteuid())
    prefix = "sc-runner-"
    if not entry.pw_name.startswith(prefix):
        raise BinaryPolicyRunnerError("binary_runner_identity_invalid")
    slug = entry.pw_name[len(prefix):]
    arm_condition = next((arm for arm, expected in _ARMS.items()
        if expected == slug), None)
    if arm_condition is None:
        raise BinaryPolicyRunnerError("binary_runner_identity_invalid")
    inbox = _ROOT / "inbox" / slug
    responses = _ROOT / "responses" / slug
    input_group = grp.getgrnam("sc-in-" + slug).gr_gid
    response_group = grp.getgrnam("sc-out-" + slug).gr_gid
    custodian_uid = pwd.getpwnam("sentient-custodian").pw_uid
    for path, owner, group, mode in (
            (inbox, custodian_uid, input_group, 0o2750),
            (responses, entry.pw_uid, response_group, 0o2770)):
        if path.is_symlink() or not path.is_dir():
            raise BinaryPolicyRunnerError("binary_runner_directory_invalid")
        info = path.stat()
        if (info.st_uid != owner or info.st_gid != group
                or stat.S_IMODE(info.st_mode) != mode
                or path.resolve(strict=True) != path.absolute()):
            raise BinaryPolicyRunnerError("binary_runner_directory_binding_invalid")
    return arm_condition, inbox, responses, input_group, response_group


def _read_request(*, path: Path, inbox: Path, input_group: int) -> dict[str, Any]:
    import pwd

    if (path.is_symlink() or not path.is_file()
            or path.resolve(strict=True).parent != inbox.resolve(strict=True)):
        raise BinaryPolicyRunnerError("binary_runner_request_path_invalid")
    info = path.stat()
    if (info.st_uid != pwd.getpwnam("sentient-custodian").pw_uid
            or info.st_gid != input_group or stat.S_IMODE(info.st_mode) != 0o440
            or info.st_size < 1 or info.st_size > _MAX_REQUEST_BYTES):
        raise BinaryPolicyRunnerError("binary_runner_request_permissions_invalid")

    def closed_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result = {}
        for key, item in pairs:
            if key in result:
                raise ValueError("binary_runner_json_duplicate_field")
            result[key] = item
        return result

    try:
        request = json.loads(path.read_text(encoding="utf-8"),
            object_pairs_hook=closed_object)
    except (OSError, UnicodeError, ValueError) as exc:
        raise BinaryPolicyRunnerError("binary_runner_request_invalid") from exc
    if not isinstance(request, Mapping):
        raise BinaryPolicyRunnerError("binary_runner_request_invalid")
    return dict(request)


def _publish_response(*, path: Path, payload: Mapping[str, Any],
        response_group: int) -> str:
    if path.exists():
        if path.is_symlink() or not path.is_file() or path.read_bytes() != _canonical(payload):
            raise BinaryPolicyRunnerError("binary_runner_response_collision")
        return _digest(payload)
    temporary = path.parent / ("." + path.name + "." + secrets.token_hex(8))
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o640)
    try:
        os.fchown(descriptor, os.geteuid(), response_group)
        os.fchmod(descriptor, 0o640)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(_canonical(payload))
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.link(temporary, path)
        except FileExistsError:
            if path.is_symlink() or not path.is_file() or path.read_bytes() != _canonical(payload):
                raise BinaryPolicyRunnerError("binary_runner_response_collision")
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
    return _digest(payload)


def run_binary_policy_history_runner_request(*, request_name: str
        ) -> dict[str, Any]:
    arm, inbox, responses, input_group, response_group = _current_arm_paths()
    if not isinstance(request_name, str) or _NAME.fullmatch(request_name) is None:
        raise BinaryPolicyRunnerError("binary_runner_request_name_invalid")
    request = _read_request(path=inbox / request_name, inbox=inbox,
        input_group=input_group)
    packet = run_binary_policy_history_step(request=request,
        arm_condition=arm)
    response_name = request_name[:-5] + ".response.json"
    response_digest = _publish_response(path=responses / response_name,
        payload=packet, response_group=response_group)
    return {"response_name": response_name,
        "response_digest": response_digest,
        "status": packet["status"]}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("request_name")
    args = parser.parse_args(argv)
    try:
        result = run_binary_policy_history_runner_request(
            request_name=args.request_name)
    except (BinaryPolicyRunnerError, OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
