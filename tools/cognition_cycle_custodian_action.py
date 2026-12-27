"""Execute one allowlisted cycle preparation action as the WSL custodian."""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import re
import stat
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Sequence

from tools.cognition_cycle_paths import cycle_root


ROOT = cycle_root()
PRIVATE = ROOT / "private"
CUSTODIAN = "sentient-custodian"
SEALED_GROUP = "sentient-cycle-sealed"
_NAME = re.compile(r"[A-Za-z0-9_.-]{1,180}\.json\Z")
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_KEY_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")


class CognitionCycleCustodianActionError(ValueError):
    """A custodian action request violates its fixed contract."""


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _read_request(*, request_name: str) -> dict[str, Any]:
    import grp
    import pwd

    if not isinstance(request_name, str) or _NAME.fullmatch(request_name) is None:
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_request_name_invalid")
    directory = PRIVATE
    path = directory / request_name
    owner = pwd.getpwnam(CUSTODIAN).pw_uid
    group = grp.getgrnam(SEALED_GROUP).gr_gid
    descriptor = None

    def closed_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        value: dict[str, Any] = {}
        for key, item in pairs:
            if key in value:
                raise ValueError("cycle_custodian_request_duplicate_field")
            value[key] = item
        return value

    try:
        directory_info = directory.lstat()
        flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(
            os, "O_NOFOLLOW", 0)
        descriptor = os.open(path, flags)
        info = os.fstat(descriptor)
        if (stat.S_ISLNK(directory_info.st_mode)
                or not stat.S_ISDIR(directory_info.st_mode)
                or directory_info.st_uid != owner
                or directory_info.st_gid != group
                or stat.S_IMODE(directory_info.st_mode) != 0o750
                or not stat.S_ISREG(info.st_mode)
                or info.st_uid != owner or info.st_gid != group
                or stat.S_IMODE(info.st_mode) != 0o440
                or info.st_size > 65_536
                or path.resolve(strict=True) != path.absolute()):
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_request_permissions_invalid")
        with os.fdopen(descriptor, "rb") as handle:
            descriptor = None
            request = json.loads(handle.read().decode("utf-8"),
                object_pairs_hook=closed_object)
    except CognitionCycleCustodianActionError:
        raise
    except (OSError, UnicodeError, ValueError) as exc:
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_request_invalid") from exc
    finally:
        if descriptor is not None:
            os.close(descriptor)
    if not isinstance(request, Mapping):
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_request_invalid")
    return dict(request)


def _check_request(*, request: Mapping[str, Any]) -> str:
    action = request.get("action")
    fields = {
        "prepare_source": {"action", "source_design_digest",
            "protocol_digest", "signing_key_id"},
        "build_archive": {"action", "oracle_public_key_hex"},
        "prepare_confirmatory": {"action", "cycle_design_digest",
            "seed_design_digest", "protocol_digest", "signing_key_id",
            "oracle_public_key_hex", "target_tasks_per_generation",
            "target_family"},
        "prepare_binary_history_baseline": {"action", "protocol_digest",
            "signing_key_id"},
        "publish_library_inventory": {"action"},
    }
    valid_fields = (isinstance(action, str) and action in fields
        and set(request) == fields[action])
    if (action == "prepare_binary_history_baseline"
            and set(request) == fields[action] | {"bundle_name"}):
        valid_fields = True
    if not valid_fields:
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_action_fields_invalid")
    digest_fields = {
        "prepare_source": ("source_design_digest", "protocol_digest"),
        "prepare_confirmatory": ("cycle_design_digest", "seed_design_digest",
            "protocol_digest"),
        "prepare_binary_history_baseline": ("protocol_digest",),
    }.get(action, ())
    if any(not isinstance(request.get(key), str)
            or _DIGEST.fullmatch(request[key]) is None for key in digest_fields):
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_action_digest_invalid")
    if action in {"prepare_source", "prepare_confirmatory",
            "prepare_binary_history_baseline"}:
        if (not isinstance(request.get("signing_key_id"), str)
                or _KEY_ID.fullmatch(request["signing_key_id"]) is None):
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_action_key_id_invalid")
    if action in {"build_archive", "prepare_confirmatory"}:
        if (not isinstance(request.get("oracle_public_key_hex"), str)
                or re.fullmatch(r"[0-9a-f]{64}",
                    request["oracle_public_key_hex"]) is None):
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_action_public_key_invalid")
    if action == "prepare_confirmatory":
        from tools.prepare_cognition_cycle_cohort import (
            COHORT_FAMILIES,
            MAX_TARGET_TASKS_PER_GENERATION,
            MIN_TARGET_TASKS_PER_GENERATION,
            SEQUENCE_COHORT_FAMILY,
            TARGET_TASKS_PER_GENERATION,
        )
        task_count = request.get("target_tasks_per_generation")
        if (type(task_count) is not int
                or not MIN_TARGET_TASKS_PER_GENERATION <= task_count
                    <= MAX_TARGET_TASKS_PER_GENERATION):
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_target_task_count_invalid")
        target_family = request.get("target_family")
        if (not isinstance(target_family, str)
                or target_family not in COHORT_FAMILIES
                or (target_family == SEQUENCE_COHORT_FAMILY
                    and task_count != TARGET_TASKS_PER_GENERATION)):
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_target_family_invalid")
    if action == "prepare_binary_history_baseline" and "bundle_name" in request:
        from tools.prepare_binary_policy_history_baseline import (
            FREEZE_NAME, VERSIONED_FREEZE_NAME,
        )
        bundle_name = request.get("bundle_name")
        if (not isinstance(bundle_name, str)
                or (bundle_name != FREEZE_NAME
                    and VERSIONED_FREEZE_NAME.fullmatch(bundle_name) is None)):
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_binary_bundle_name_invalid")
    if (action == "prepare_binary_history_baseline"
            and set(request) not in (fields[action],
                fields[action] | {"bundle_name"})):
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_action_fields_invalid")
    return action


def _prepare_library_inventory() -> dict[str, Any]:
    from tools import prepare_boolean_procedure_cycle_library_inventory

    captured = io.StringIO()
    with contextlib.redirect_stdout(captured):
        status = prepare_boolean_procedure_cycle_library_inventory.main([])
    if status != 0:
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_library_inventory_failed")
    try:
        result = json.loads(captured.getvalue())
    except (ValueError, TypeError) as exc:
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_library_inventory_result_invalid") from exc
    if (not isinstance(result, Mapping)
            or result.get("status") != "answer_free_library_inventory_published"
            or result.get("answer_values_recorded") is not False
            or result.get("authority") is not False):
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_library_inventory_result_invalid")
    return dict(result)


def _execute(*, request: Mapping[str, Any], action: str) -> dict[str, Any]:
    if action == "prepare_source":
        from tools.prepare_cognition_cycle_frozen_cohorts import (
            prepare_and_freeze_source_cycle_cohort,
        )

        return prepare_and_freeze_source_cycle_cohort(
            source_design_digest=request["source_design_digest"],
            protocol_digest=request["protocol_digest"],
            signing_key_id=request["signing_key_id"])
    if action == "build_archive":
        from tools.prepare_boolean_procedure_cycle_seed_archive import (
            prepare_cycle_seed_archive,
        )

        return prepare_cycle_seed_archive(
            oracle_public_key_hex=request["oracle_public_key_hex"])
    if action == "prepare_confirmatory":
        from tools.prepare_cognition_cycle_frozen_cohorts import (
            prepare_and_freeze_cycle_cohorts,
        )

        return prepare_and_freeze_cycle_cohorts(
            cycle_design_digest=request["cycle_design_digest"],
            seed_design_digest=request["seed_design_digest"],
            protocol_digest=request["protocol_digest"],
            signing_key_id=request["signing_key_id"],
            oracle_public_key_hex=request["oracle_public_key_hex"],
            target_tasks_per_generation=(
                request["target_tasks_per_generation"]),
            target_family=request["target_family"])
    if action == "prepare_binary_history_baseline":
        from tools.prepare_binary_policy_history_baseline import (
            prepare_and_freeze_binary_history_baseline,
        )

        return prepare_and_freeze_binary_history_baseline(
            protocol_digest=request["protocol_digest"],
            signing_key_id=request["signing_key_id"],
            bundle_name=request.get("bundle_name",
                "binary-history-baseline-bundle.json"))
    if action == "publish_library_inventory":
        return _prepare_library_inventory()
    raise CognitionCycleCustodianActionError(
        "cycle_custodian_action_invalid")


def run_custodian_action(*, request_name: str) -> dict[str, Any]:
    import pwd

    if os.name != "posix" or os.geteuid() != pwd.getpwnam(CUSTODIAN).pw_uid:
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_identity_required")
    request = _read_request(request_name=request_name)
    action = _check_request(request=request)
    result = _execute(request=request, action=action)
    semantic = {"action": action, "result_summary": result,
        "authority": False}
    return {**semantic, "result_digest": _digest(semantic)}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request_name")
    args = parser.parse_args(argv)
    try:
        print(json.dumps(run_custodian_action(request_name=args.request_name),
            sort_keys=True, separators=(",", ":")))
        return 0
    except (CognitionCycleCustodianActionError, OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
