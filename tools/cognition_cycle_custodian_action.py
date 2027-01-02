"""Execute one allowlisted cycle preparation action as the WSL custodian."""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import re
import secrets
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
EXTERNAL_SOURCE_DIRECTORY = PRIVATE / "external-source-evidence"
EXTERNAL_SOURCE_FILES = (
    "warm-source-archive.json", "protocol.json", "run-results.json",
    "run-receipt.json")
_MAX_EXTERNAL_SOURCE_FILE_BYTES = 32 * 1024 * 1024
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
                or info.st_size > 1_048_576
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
        "prepare_native_query_policy_pilot": {"action",
            "cycle_design_digest", "protocol_digest", "signing_key_id",
            "tasks_per_generation", "maximum_support_fit_candidates",
            "query_probe_count", "max_feedback_labels",
            "max_candidate_evaluations"},
        "prepare_failure_conflict_pilot": {"action",
            "cycle_design_digest", "seed_design_digest", "protocol_digest",
            "signing_key_id"},
        "prepare_failure_conflict_cache_ablation_pilot": {"action",
            "cycle_design_digest", "seed_design_digest", "protocol_digest",
            "signing_key_id"},
        "prepare_fail_fast_support_pilot": {"action",
            "cycle_design_digest", "seed_design_digest", "protocol_digest",
            "signing_key_id"},
        "prepare_shared_prefix_support_pilot": {"action",
            "cycle_design_digest", "seed_design_digest", "protocol_digest",
            "signing_key_id"},
        "publish_library_inventory": {"action"},
        "publish_stitch_templates": {"action"},
        "build_procedure_history_generation_material": {
            "action", "generation_index", "cohort_digest",
            "source_archive_digest", "prior_cumulative_archive_digest",
            "prior_archive_name",
            "close_result_name", "protocol_digest",
            "scorer_software_digest", "signing_key_id",
            "oracle_public_key_hex", "runner_packets"},
        "import_external_source": {"action", "expected_evidence_digest",
            "target_family"},
        "verify_external_source": {"action"},
    }
    valid_fields = (isinstance(action, str) and action in fields
        and set(request) == fields[action])
    if (action == "prepare_binary_history_baseline"
            and set(request) == fields[action] | {"bundle_name"}):
        valid_fields = True
    if action == "prepare_confirmatory":
        optional = {"external_source_evidence_digest",
            "target_depths_by_generation",
            "target_profile_ids_by_generation"}
        valid_fields = (set(fields[action]).issubset(request)
            and set(request).issubset(set(fields[action]) | optional))
    if (action == "publish_library_inventory"
            and set(request) == fields[action] | {"output_type"}):
        valid_fields = True
    if action == "prepare_source":
        optional = {"operator_profile_ids_by_generation"}
        valid_fields = (set(fields[action]).issubset(request)
            and set(request).issubset(set(fields[action]) | optional))
    if not valid_fields:
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_action_fields_invalid")
    digest_fields = {
        "prepare_source": ("source_design_digest", "protocol_digest"),
        "prepare_confirmatory": ("cycle_design_digest", "seed_design_digest",
            "protocol_digest"),
        "prepare_binary_history_baseline": ("protocol_digest",),
        "prepare_native_query_policy_pilot": ("cycle_design_digest",
            "protocol_digest"),
        "prepare_failure_conflict_pilot": ("cycle_design_digest",
            "seed_design_digest", "protocol_digest"),
        "prepare_failure_conflict_cache_ablation_pilot": (
            "cycle_design_digest", "seed_design_digest", "protocol_digest"),
        "prepare_fail_fast_support_pilot": ("cycle_design_digest",
            "seed_design_digest", "protocol_digest"),
        "prepare_shared_prefix_support_pilot": ("cycle_design_digest",
            "seed_design_digest", "protocol_digest"),
    }.get(action, ())
    if any(not isinstance(request.get(key), str)
            or _DIGEST.fullmatch(request[key]) is None for key in digest_fields):
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_action_digest_invalid")
    if action in {"prepare_source", "prepare_confirmatory",
            "prepare_binary_history_baseline",
            "prepare_native_query_policy_pilot",
            "prepare_failure_conflict_pilot",
            "prepare_failure_conflict_cache_ablation_pilot",
            "prepare_fail_fast_support_pilot",
            "prepare_shared_prefix_support_pilot"}:
        if (not isinstance(request.get("signing_key_id"), str)
                or _KEY_ID.fullmatch(request["signing_key_id"]) is None):
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_action_key_id_invalid")
    if action == "prepare_failure_conflict_pilot":
        from tools.prepare_cognition_cycle_frozen_cohorts import (
            failure_conflict_pilot_protocol_plan,
        )
        plan = failure_conflict_pilot_protocol_plan(
            repository_root=Path(__file__).resolve().parents[1])
        if (request["protocol_digest"] != plan["protocol_digest"]
                or request["cycle_design_digest"]
                    != plan["cycle_design_digest"]
                or request["seed_design_digest"]
                    != plan["seed_design_digest"]):
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_failure_conflict_protocol_digest_mismatch")
    if action == "prepare_failure_conflict_cache_ablation_pilot":
        from tools.prepare_cognition_cycle_frozen_cohorts import (
            failure_conflict_cache_ablation_pilot_protocol_plan,
        )
        plan = failure_conflict_cache_ablation_pilot_protocol_plan(
            repository_root=Path(__file__).resolve().parents[1])
        if (request["protocol_digest"] != plan["protocol_digest"]
                or request["cycle_design_digest"]
                    != plan["cycle_design_digest"]
                or request["seed_design_digest"]
                    != plan["seed_design_digest"]):
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_failure_conflict_cache_ablation_protocol_digest_mismatch")
    if action == "prepare_fail_fast_support_pilot":
        from tools.prepare_cognition_cycle_frozen_cohorts import (
            fail_fast_support_pilot_protocol_plan,
        )
        plan = fail_fast_support_pilot_protocol_plan(
            repository_root=Path(__file__).resolve().parents[1])
        if (request["protocol_digest"] != plan["protocol_digest"]
                or request["cycle_design_digest"]
                    != plan["cycle_design_digest"]
                or request["seed_design_digest"]
                    != plan["seed_design_digest"]):
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_fail_fast_support_protocol_digest_mismatch")
    if action == "prepare_shared_prefix_support_pilot":
        from tools.prepare_cognition_cycle_frozen_cohorts import (
            shared_prefix_support_pilot_protocol_plan,
        )
        plan = shared_prefix_support_pilot_protocol_plan(
            repository_root=Path(__file__).resolve().parents[1])
        if (request["protocol_digest"] != plan["protocol_digest"]
                or request["cycle_design_digest"]
                    != plan["cycle_design_digest"]
                or request["seed_design_digest"]
                    != plan["seed_design_digest"]):
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_shared_prefix_support_protocol_digest_mismatch")
    if (action == "prepare_source"
            and "operator_profile_ids_by_generation" in request):
        from tools.prepare_cognition_cycle_cohort import (
            TEXT_PROFILE_DEPTHS,
        )
        schedule = request["operator_profile_ids_by_generation"]
        if (not isinstance(schedule, list) or len(schedule) != 3
                or any(profile_id is not None
                    and (not isinstance(profile_id, str)
                        or TEXT_PROFILE_DEPTHS.get(profile_id) != index + 1)
                    for index, profile_id in enumerate(schedule))):
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_source_profile_schedule_invalid")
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
            SEQUENCE_BALANCED_TASKS_PER_GENERATION,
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
                    and task_count not in {
                        TARGET_TASKS_PER_GENERATION,
                        SEQUENCE_BALANCED_TASKS_PER_GENERATION})):
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_target_family_invalid")
        schedule = request.get("target_depths_by_generation")
        if (schedule is not None
                and (target_family != "text-procedure-v1"
                    or not isinstance(schedule, list) or len(schedule) != 3
                    or not (
                        all(type(depth) is int and depth in {1, 2, 3}
                            for depth in schedule)
                        or all(isinstance(depths, list)
                            and len(depths) == task_count
                            and all(type(depth) is int and depth in {1, 2, 3}
                                for depth in depths)
                            for depths in schedule)))):
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_target_depth_schedule_invalid")
        profile_schedule = request.get("target_profile_ids_by_generation")
        if profile_schedule is not None:
            from tools.prepare_cognition_cycle_cohort import TEXT_PROFILE_DEPTHS
            if (schedule is not None or target_family != "text-procedure-v1"
                    or not isinstance(profile_schedule, list)
                    or len(profile_schedule) != 3
                    or any(not isinstance(row, list) or len(row) != task_count
                        or any(not isinstance(profile_id, str)
                            or profile_id not in TEXT_PROFILE_DEPTHS
                            for profile_id in row)
                        for row in profile_schedule)):
                raise CognitionCycleCustodianActionError(
                    "cycle_custodian_target_profile_schedule_invalid")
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
    if action == "prepare_native_query_policy_pilot":
        from work.native_query_policy_pilot import (
            native_query_policy_pilot_protocol_plan,
        )
        try:
            plan = native_query_policy_pilot_protocol_plan(
                tasks_per_generation=request.get("tasks_per_generation"),
                maximum_support_fit_candidates=request.get(
                    "maximum_support_fit_candidates"),
                query_probe_count=request.get("query_probe_count"),
                max_feedback_labels=request.get("max_feedback_labels"),
                max_candidate_evaluations=request.get(
                    "max_candidate_evaluations"))
        except (TypeError, ValueError) as exc:
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_query_policy_protocol_invalid") from exc
        if plan["protocol_digest"] != request.get("protocol_digest"):
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_query_policy_protocol_digest_mismatch")
    if action == "import_external_source":
        from tools.prepare_cognition_cycle_cohort import SEQUENCE_COHORT_FAMILY

        if (not isinstance(request.get("expected_evidence_digest"), str)
                or _DIGEST.fullmatch(request["expected_evidence_digest"])
                    is None):
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_action_digest_invalid")
        if request.get("target_family") != SEQUENCE_COHORT_FAMILY:
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_external_source_target_family_invalid")
    if (action == "prepare_confirmatory"
            and "external_source_evidence_digest" in request):
        from tools.prepare_cognition_cycle_cohort import SEQUENCE_COHORT_FAMILY

        if (not isinstance(request.get("external_source_evidence_digest"), str)
                or _DIGEST.fullmatch(
                    request["external_source_evidence_digest"]) is None):
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_action_digest_invalid")
        if request.get("target_family") != SEQUENCE_COHORT_FAMILY:
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_external_source_target_family_invalid")
    if (action == "publish_library_inventory"
            and request.get("output_type", "boolean") not in {
                "boolean", "text"}):
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_library_inventory_output_type_invalid")
    if action == "build_procedure_history_generation_material":
        from tools.score_boolean_procedure_cycle_independent import (
            MAX_TARGET_TASKS_PER_GENERATION,
        )

        generation_index = request.get("generation_index")
        if type(generation_index) is not int:
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_procedure_history_material_invalid")
        expected_close_name = (f"cycle-score-procedure-history-v2-g"
            f"{generation_index}-close.result.json")
        prior_archive_name = request.get("prior_archive_name")
        expected_prior = ("qualified-source-archive.json"
            if generation_index == 0 else None)
        prior_name_ok = (prior_archive_name == expected_prior
            if generation_index == 0 else isinstance(prior_archive_name, str)
            and re.fullmatch(
                rf"cycle-procedure-history-v2-g{generation_index - 1}-"
                r"[0-9a-f]{64}\.json", prior_archive_name) is not None)
        packets = request.get("runner_packets")
        if (type(generation_index) is not int
                or not 0 <= generation_index < 3
                or not prior_name_ok
                or request.get("close_result_name") != expected_close_name
                or any(not isinstance(request.get(key), str)
                    or _DIGEST.fullmatch(request[key]) is None for key in (
                        "cohort_digest", "source_archive_digest",
                        "prior_cumulative_archive_digest",
                        "protocol_digest", "scorer_software_digest"))
                or not isinstance(request.get("signing_key_id"), str)
                or _KEY_ID.fullmatch(request["signing_key_id"]) is None
                or not isinstance(request.get("oracle_public_key_hex"), str)
                or re.fullmatch(r"[0-9a-f]{64}",
                    request["oracle_public_key_hex"]) is None
                or not isinstance(packets, Mapping)
                or not 1 <= len(packets) <= MAX_TARGET_TASKS_PER_GENERATION
                or any(not isinstance(key, str)
                    or _DIGEST.fullmatch(key) is None
                    or not isinstance(value, Mapping)
                    for key, value in packets.items())):
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_procedure_history_material_invalid")
    return action


def _read_external_source_bundle() -> dict[str, bytes]:
    """Read the fixed prior-run bundle only from the sealed private area."""
    import grp
    import pwd

    owner = pwd.getpwnam(CUSTODIAN).pw_uid
    group = grp.getgrnam(SEALED_GROUP).gr_gid
    directory = EXTERNAL_SOURCE_DIRECTORY
    try:
        info = directory.lstat()
    except OSError as exc:
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_external_source_directory_invalid") from exc
    if (stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode)
            or info.st_uid != owner or info.st_gid != group
            or stat.S_IMODE(info.st_mode) != 0o750
            or directory.resolve(strict=True) != directory.absolute()):
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_external_source_directory_invalid")
    try:
        names = {entry.name for entry in directory.iterdir()}
    except OSError as exc:
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_external_source_directory_invalid") from exc
    if names != set(EXTERNAL_SOURCE_FILES):
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_external_source_directory_invalid")

    result: dict[str, bytes] = {}
    for name in EXTERNAL_SOURCE_FILES:
        path = directory / name
        descriptor = None
        try:
            descriptor = os.open(path, os.O_RDONLY
                | getattr(os, "O_CLOEXEC", 0)
                | getattr(os, "O_NOFOLLOW", 0))
            file_info = os.fstat(descriptor)
            if (not stat.S_ISREG(file_info.st_mode)
                    or file_info.st_uid != owner or file_info.st_gid != group
                    or stat.S_IMODE(file_info.st_mode) != 0o440
                    or file_info.st_size < 1
                    or file_info.st_size > _MAX_EXTERNAL_SOURCE_FILE_BYTES
                    or path.resolve(strict=True) != path.absolute()):
                raise CognitionCycleCustodianActionError(
                    "cycle_custodian_external_source_file_invalid")
            with os.fdopen(descriptor, "rb") as handle:
                descriptor = None
                value = handle.read(_MAX_EXTERNAL_SOURCE_FILE_BYTES + 1)
            if len(value) != file_info.st_size:
                raise CognitionCycleCustodianActionError(
                    "cycle_custodian_external_source_file_invalid")
            result[name] = value
        except CognitionCycleCustodianActionError:
            raise
        except OSError as exc:
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_external_source_file_invalid") from exc
        finally:
            if descriptor is not None:
                os.close(descriptor)
    return result


def _publish_external_source_blob(*, path: Path, payload: bytes,
        owner: int, group: int) -> None:
    """Publish one immutable, sealed evidence blob without replacing files."""
    if path.exists() or path.is_symlink():
        descriptor = None
        try:
            descriptor = os.open(path, os.O_RDONLY
                | getattr(os, "O_CLOEXEC", 0)
                | getattr(os, "O_NOFOLLOW", 0))
            info = os.fstat(descriptor)
            with os.fdopen(descriptor, "rb") as handle:
                descriptor = None
                existing = handle.read(_MAX_EXTERNAL_SOURCE_FILE_BYTES + 1)
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != owner
                    or info.st_gid != group
                    or stat.S_IMODE(info.st_mode) != 0o440
                    or existing != payload):
                raise CognitionCycleCustodianActionError(
                    "cycle_custodian_external_source_collision")
            return
        except CognitionCycleCustodianActionError:
            raise
        except OSError as exc:
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_external_source_collision") from exc
        finally:
            if descriptor is not None:
                os.close(descriptor)

    temporary = path.parent / (".external-source-" + secrets.token_hex(12))
    descriptor = None
    try:
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL
            | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0),
            0o600)
        os.fchown(descriptor, owner, group)
        os.fchmod(descriptor, 0o440)
        with os.fdopen(descriptor, "wb") as handle:
            descriptor = None
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.link(temporary, path)
        directory_fd = os.open(path.parent,
            os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except FileExistsError as exc:
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_external_source_collision") from exc
    except OSError as exc:
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_external_source_publish_failed") from exc
    finally:
        if descriptor is not None:
            os.close(descriptor)
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass


def stage_external_source_evidence(*, source_directory: str | os.PathLike[str]
        ) -> dict[str, Any]:
    """Copy four fixed prior-run files into this run's sealed private area.

    Root stages exact bytes only. The custodian later validates the contents;
    this method never parses or returns procedures, answers, or receipts.
    """
    import grp
    import pwd

    if os.name != "posix" or os.geteuid() != 0:
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_external_source_staging_requires_root")
    source = Path(source_directory)
    try:
        source = source.absolute()
        info = source.lstat()
        if (stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode)
                or source.resolve(strict=True) != source):
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_external_source_input_invalid")
        blobs: dict[str, bytes] = {}
        for name in EXTERNAL_SOURCE_FILES:
            path = source / name
            descriptor = os.open(path, os.O_RDONLY
                | getattr(os, "O_CLOEXEC", 0)
                | getattr(os, "O_NOFOLLOW", 0))
            try:
                file_info = os.fstat(descriptor)
                if (not stat.S_ISREG(file_info.st_mode)
                        or file_info.st_size < 1
                        or file_info.st_size > _MAX_EXTERNAL_SOURCE_FILE_BYTES
                        or path.resolve(strict=True) != path.absolute()):
                    raise CognitionCycleCustodianActionError(
                        "cycle_custodian_external_source_input_invalid")
                with os.fdopen(descriptor, "rb") as handle:
                    descriptor = -1
                    blob = handle.read(_MAX_EXTERNAL_SOURCE_FILE_BYTES + 1)
                if len(blob) != file_info.st_size:
                    raise CognitionCycleCustodianActionError(
                        "cycle_custodian_external_source_input_invalid")
                blobs[name] = blob
            finally:
                if descriptor not in (None, -1):
                    os.close(descriptor)
    except CognitionCycleCustodianActionError:
        raise
    except OSError as exc:
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_external_source_input_invalid") from exc

    owner = pwd.getpwnam(CUSTODIAN).pw_uid
    group = grp.getgrnam(SEALED_GROUP).gr_gid
    private_info = PRIVATE.lstat()
    if (stat.S_ISLNK(private_info.st_mode)
            or not stat.S_ISDIR(private_info.st_mode)
            or private_info.st_uid != owner or private_info.st_gid != group
            or stat.S_IMODE(private_info.st_mode) != 0o750
            or PRIVATE.resolve(strict=True) != PRIVATE.absolute()):
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_external_source_private_directory_invalid")
    try:
        EXTERNAL_SOURCE_DIRECTORY.mkdir(mode=0o750)
        os.chown(EXTERNAL_SOURCE_DIRECTORY, owner, group)
        os.chmod(EXTERNAL_SOURCE_DIRECTORY, 0o750)
    except FileExistsError:
        pass
    except OSError as exc:
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_external_source_publish_failed") from exc
    directory_info = EXTERNAL_SOURCE_DIRECTORY.lstat()
    if (stat.S_ISLNK(directory_info.st_mode)
            or not stat.S_ISDIR(directory_info.st_mode)
            or directory_info.st_uid != owner or directory_info.st_gid != group
            or stat.S_IMODE(directory_info.st_mode) != 0o750
            or EXTERNAL_SOURCE_DIRECTORY.resolve(strict=True)
                != EXTERNAL_SOURCE_DIRECTORY.absolute()):
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_external_source_publish_failed")
    for name, payload in blobs.items():
        _publish_external_source_blob(path=EXTERNAL_SOURCE_DIRECTORY / name,
            payload=payload, owner=owner, group=group)
    return {"bundle_digest": _digest({name:
        "sha256:" + hashlib.sha256(blobs[name]).hexdigest()
        for name in sorted(blobs)}), "file_count": len(blobs),
        "authority": False}


def _verify_external_source() -> dict[str, Any]:
    from tools.verify_typed_sequence_external_source import (
        verify_typed_sequence_external_source,
    )

    files = _read_external_source_bundle()
    return verify_typed_sequence_external_source(
        archive_bytes=files["warm-source-archive.json"],
        protocol_bytes=files["protocol.json"],
        run_results_bytes=files["run-results.json"],
        run_receipt_bytes=files["run-receipt.json"])


def _prepare_native_query_policy_pilot(*, request: Mapping[str, Any]
        ) -> dict[str, Any]:
    """Generate and seal a fresh three-generation dynamic query inventory."""
    from tools.prepare_cognition_cycle_cohort import (
        CYCLE_CONDITIONS,
        prepare_cognition_cycle_cohort,
    )
    import grp
    import pwd
    from work.native_query_policy_pilot import (
        current_query_policy_pilot_scorer_digest,
        freeze_matched_query_policy_pilot_bundle,
        generate_disjoint_query_probe_pools,
        native_query_policy_pilot_protocol_plan,
        aggregate_custodian_coverage_diagnosis,
    )
    from tools.score_boolean_procedure_cycle_independent import (
        boolean_procedure_task_digest,
    )

    plan = native_query_policy_pilot_protocol_plan(
        tasks_per_generation=request["tasks_per_generation"],
        maximum_support_fit_candidates=request[
            "maximum_support_fit_candidates"],
        query_probe_count=request["query_probe_count"],
        max_feedback_labels=request["max_feedback_labels"],
        max_candidate_evaluations=request["max_candidate_evaluations"])
    if plan["protocol_digest"] != request["protocol_digest"]:
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_query_policy_protocol_digest_mismatch")
    cohort, roster_audit = prepare_cognition_cycle_cohort(
        cycle_design_digest=request["cycle_design_digest"],
        target_tasks_per_generation=request["tasks_per_generation"],
        target_depths_by_generation=[1, 2, 3])
    condition = cohort["conditions"][0]
    tasks = [task for generation in cohort["generations"]
        for task in generation["tasks_by_condition"][condition]]
    query_probe_pools = generate_disjoint_query_probe_pools(
        tasks=tasks, query_probe_count=request["query_probe_count"])
    bundle = freeze_matched_query_policy_pilot_bundle(
        tasks=tasks, query_probe_pools=query_probe_pools,
        maximum_support_fit_candidates=request[
            "maximum_support_fit_candidates"],
        max_feedback_labels=request["max_feedback_labels"],
        max_candidate_evaluations=request["max_candidate_evaluations"],
        protocol_digest=request["protocol_digest"],
        scorer_software_digest=current_query_policy_pilot_scorer_digest(),
        signing_key_id=request["signing_key_id"])
    freeze = bundle["freeze"]
    bundle_name = ("native-query-policy-pilot-bundle-"
        + freeze["freeze_digest"][7:23] + ".json")
    owner = pwd.getpwnam(CUSTODIAN).pw_uid
    group = grp.getgrnam(SEALED_GROUP).gr_gid
    _publish_external_source_blob(path=PRIVATE / bundle_name,
        payload=_canonical(bundle), owner=owner, group=group)
    inventories_by_task = {inventory["task_digest"]: inventory
        for inventory in bundle["inventories"]}
    diagnosis = aggregate_custodian_coverage_diagnosis(rows=[{
        "task": task,
        "inventory": inventories_by_task[
            boolean_procedure_task_digest(task=task)],
        "feedback_label_count": 0,
        "survivor_candidate_digests_by_feedback_step": [],
        "remaining_query_probe_ids_by_feedback_step": []}
        for task in tasks])
    return {"schema_version":
            "sentientos.native_query_policy_pilot_prepare_result:v1",
        "bundle_name": bundle_name,
        "freeze_digest": freeze["freeze_digest"],
        "protocol_digest": freeze["protocol_digest"],
        "task_count": len(tasks),
        "generation_count": roster_audit["generation_count"],
        "tasks_per_generation": request["tasks_per_generation"],
        "query_arm_eligible_task_count": diagnosis[
            "query_arm_eligible_task_count"],
        "grammar_representable_task_count": diagnosis[
            "grammar_representable_task_count"],
        "target_in_bounded_pool_task_count": diagnosis[
            "target_in_bounded_pool_task_count"],
        "candidate_pool_complete_task_count": diagnosis[
            "candidate_pool_complete_task_count"],
        "query_inputs_globally_disjoint_from_task_probes": True,
        "heldout_answers_accessed": False,
        "model_inference": False, "cuda_used": False, "gpu_used": False,
        "authority": False}


def _prepare_library_inventory(*, output_type: str = "boolean") -> dict[str, Any]:
    from tools import prepare_boolean_procedure_cycle_library_inventory

    captured = io.StringIO()
    with contextlib.redirect_stdout(captured):
        status = prepare_boolean_procedure_cycle_library_inventory.main(
            ["--output-type", output_type])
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
    return {**dict(result), "input_type": "text",
        "output_type": output_type}


def _prepare_stitch_templates() -> dict[str, Any]:
    from tools import prepare_stitch_program_template_inventory

    captured = io.StringIO()
    with contextlib.redirect_stdout(captured):
        status = prepare_stitch_program_template_inventory.main(["--publish"])
    if status != 0:
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_stitch_template_inventory_failed")
    try:
        result = json.loads(captured.getvalue())
    except (ValueError, TypeError) as exc:
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_stitch_template_inventory_result_invalid") from exc
    expected = {"status", "source_archive_digest", "source_result_digest",
        "inventory_digest", "source_procedure_count", "template_count",
        "stitch_version", "iterations_requested", "max_arity",
        "all_source_round_trips_verified", "qualification_inherited",
        "qualification_answers_accessed", "heldout_answers_accessed",
        "inventory_file_published", "model_inference", "cuda_used",
        "authority"}
    if (not isinstance(result, Mapping) or set(result) != expected
            or result.get("status") not in {
                "stitch_template_inventory_published",
                "stitch_template_inventory_published_no_templates",
                "stitch_template_inventory_reused",
                "stitch_template_inventory_reused_no_templates"}
            or any(not isinstance(result.get(key), str)
                or _DIGEST.fullmatch(result[key]) is None for key in (
                    "source_archive_digest", "source_result_digest",
                    "inventory_digest"))
            or type(result.get("source_procedure_count")) is not int
            or result["source_procedure_count"] < 2
            or type(result.get("template_count")) is not int
            or result["template_count"] < 0
            or (result["status"].endswith("no_templates")
                != (result["template_count"] == 0))
            or result.get("stitch_version") != "0.1.29"
            or result.get("iterations_requested") != 1
            or result.get("max_arity") != 3
            or result.get("inventory_file_published") !=
                "stitch-template-inventory-"
                    + result.get("source_archive_digest", "")[7:] + ".json"
            or result.get("all_source_round_trips_verified") is not True
            or result.get("qualification_inherited") is not False
            or result.get("qualification_answers_accessed") is not False
            or result.get("heldout_answers_accessed") is not False
            or result.get("model_inference") is not False
            or result.get("cuda_used") is not False
            or result.get("authority") is not False):
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_stitch_template_inventory_result_invalid")
    return dict(result)


def _import_external_source(*, request: Mapping[str, Any]) -> dict[str, Any]:
    """Reverify and install one external text-to-text source archive."""
    from sentientos.experimental_procedural_skill_archive import (
        persist_experimental_procedure_archive,
    )
    from tools.prepare_cognition_cycle_cohort import SEQUENCE_COHORT_FAMILY

    if request.get("target_family") != SEQUENCE_COHORT_FAMILY:
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_external_source_target_family_invalid")
    files = _read_external_source_bundle()
    evidence = _verify_external_source()
    if evidence["evidence_digest"] != request.get(
            "expected_evidence_digest"):
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_external_source_evidence_changed")
    try:
        archive = json.loads(files["warm-source-archive.json"].decode("utf-8"))
    except (UnicodeError, ValueError, json.JSONDecodeError) as exc:
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_external_source_archive_invalid") from exc
    if (not isinstance(archive, Mapping)
            or archive.get("archive_digest") != evidence["archive_digest"]):
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_external_source_archive_invalid")
    target = PRIVATE / "qualified-source-archive.json"
    try:
        persist_experimental_procedure_archive(path=target, archive=archive)
        import grp
        import pwd

        owner = pwd.getpwnam(CUSTODIAN).pw_uid
        group = grp.getgrnam(SEALED_GROUP).gr_gid
        os.chown(target, owner, group)
        os.chmod(target, 0o440)
        _publish_external_source_blob(
            path=PRIVATE / "external-source-evidence-summary.json",
            payload=_canonical(evidence) + b"\n", owner=owner, group=group)
    except (OSError, ValueError) as exc:
        raise CognitionCycleCustodianActionError(
            "cycle_custodian_external_source_archive_publish_failed") from exc
    return {"status": "verified_external_source_archive_published",
        "archive_digest": evidence["archive_digest"],
        "evidence_digest": evidence["evidence_digest"],
        "candidate_count": evidence["candidate_count"],
        "fresh_target_qualification_required": True,
        "historical_process_cost_complete": False,
        "model_inference": False, "cuda_used": False,
        "resident_writeback_performed": False, "authority": False}


def _execute(*, request: Mapping[str, Any], action: str) -> dict[str, Any]:
    if action == "prepare_source":
        from tools.prepare_cognition_cycle_frozen_cohorts import (
            prepare_and_freeze_source_cycle_cohort,
        )

        return prepare_and_freeze_source_cycle_cohort(
            source_design_digest=request["source_design_digest"],
            protocol_digest=request["protocol_digest"],
            signing_key_id=request["signing_key_id"],
            operator_profile_ids_by_generation=request.get(
                "operator_profile_ids_by_generation"))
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
            target_family=request["target_family"],
            target_depths_by_generation=request.get(
                "target_depths_by_generation"),
            target_profile_ids_by_generation=request.get(
                "target_profile_ids_by_generation"),
            external_source_evidence_digest=request.get(
                "external_source_evidence_digest"))
    if action == "prepare_binary_history_baseline":
        from tools.prepare_binary_policy_history_baseline import (
            prepare_and_freeze_binary_history_baseline,
        )

        return prepare_and_freeze_binary_history_baseline(
            protocol_digest=request["protocol_digest"],
            signing_key_id=request["signing_key_id"],
            bundle_name=request.get("bundle_name",
                "binary-history-baseline-bundle.json"))
    if action == "prepare_native_query_policy_pilot":
        return _prepare_native_query_policy_pilot(request=request)
    if action == "prepare_failure_conflict_cache_ablation_pilot":
        from tools.prepare_cognition_cycle_frozen_cohorts import (
            prepare_and_freeze_failure_conflict_cache_ablation_pilot,
        )
        return prepare_and_freeze_failure_conflict_cache_ablation_pilot(
            cycle_design_digest=request["cycle_design_digest"],
            seed_design_digest=request["seed_design_digest"],
            protocol_digest=request["protocol_digest"],
            signing_key_id=request["signing_key_id"])
    if action == "prepare_failure_conflict_pilot":
        from tools.prepare_cognition_cycle_frozen_cohorts import (
            prepare_and_freeze_failure_conflict_pilot,
        )
        return prepare_and_freeze_failure_conflict_pilot(
            cycle_design_digest=request["cycle_design_digest"],
            seed_design_digest=request["seed_design_digest"],
            protocol_digest=request["protocol_digest"],
            signing_key_id=request["signing_key_id"],
            repository_root=Path(__file__).resolve().parents[1])
    if action == "prepare_fail_fast_support_pilot":
        from tools.prepare_cognition_cycle_frozen_cohorts import (
            prepare_and_freeze_fail_fast_support_pilot,
        )
        return prepare_and_freeze_fail_fast_support_pilot(
            cycle_design_digest=request["cycle_design_digest"],
            seed_design_digest=request["seed_design_digest"],
            protocol_digest=request["protocol_digest"],
            signing_key_id=request["signing_key_id"],
            repository_root=Path(__file__).resolve().parents[1])
    if action == "prepare_shared_prefix_support_pilot":
        from tools.prepare_cognition_cycle_frozen_cohorts import (
            prepare_and_freeze_shared_prefix_support_pilot,
        )
        return prepare_and_freeze_shared_prefix_support_pilot(
            cycle_design_digest=request["cycle_design_digest"],
            seed_design_digest=request["seed_design_digest"],
            protocol_digest=request["protocol_digest"],
            signing_key_id=request["signing_key_id"],
            repository_root=Path(__file__).resolve().parents[1])
    if action == "publish_library_inventory":
        return _prepare_library_inventory(
            output_type=request.get("output_type", "boolean"))
    if action == "publish_stitch_templates":
        return _prepare_stitch_templates()
    if action == "build_procedure_history_generation_material":
        from sentientos.experimental_procedural_skill_archive import (
            load_experimental_procedure_archive,
            persist_experimental_procedure_archive,
        )
        from tools.prepare_boolean_procedure_cycle_treatment_archive import (
            build_cycle_cumulative_generation_material,
        )
        from tools.score_boolean_procedure_cycle_packets import (
            ORACLE, SCORES, _read_json,
        )

        generation_index = request["generation_index"]
        cohort = _read_json(path=PRIVATE / "cohort.json", owner=CUSTODIAN,
            group=SEALED_GROUP, mode=0o640)
        if _digest(cohort) != request["cohort_digest"]:
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_procedure_history_cohort_mismatch")
        seed_archive, _ = load_experimental_procedure_archive(
            PRIVATE / "qualified-source-archive.json")
        if seed_archive["archive_digest"] != request["source_archive_digest"]:
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_procedure_history_seed_archive_mismatch")
        prior_archive, _ = load_experimental_procedure_archive(
            PRIVATE / request["prior_archive_name"])
        if prior_archive["archive_digest"] != request[
                "prior_cumulative_archive_digest"]:
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_procedure_history_prior_archive_mismatch")
        close_packet = _read_json(
            path=SCORES / request["close_result_name"], owner=ORACLE,
            group=SEALED_GROUP, mode=0o640)
        if (close_packet.get("generation_index") != generation_index
                or close_packet.get("cohort_digest")
                    != request["cohort_digest"]
                or close_packet.get("protocol_digest")
                    != request["protocol_digest"]
                or close_packet.get("scorer_software_digest")
                    != request["scorer_software_digest"]
                or close_packet.get("signing_key_id")
                    != request["signing_key_id"]
                or close_packet.get("oracle_public_key_hex")
                    != request["oracle_public_key_hex"]):
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_procedure_history_close_binding_invalid")
        cumulative_archive, static_inventory, cumulative_inventory, receipt = (
            build_cycle_cumulative_generation_material(
                seed_archive=seed_archive,
                prior_cumulative_archive=prior_archive,
                cohort=cohort, generation_index=generation_index,
                close_packet=close_packet,
                runner_packets=request["runner_packets"],
                protocol_digest=request["protocol_digest"],
                scorer_software_digest=request["scorer_software_digest"],
                signing_key_id=request["signing_key_id"],
                oracle_public_key=bytes.fromhex(
                    request["oracle_public_key_hex"]),
                input_type="text", output_type="boolean",
                treatment_version="v2"))
        archive_name = (f"cycle-procedure-history-v2-g{generation_index}-"
            f"{cumulative_archive['archive_digest'][7:]}.json")
        persistence = persist_experimental_procedure_archive(
            PRIVATE / archive_name, cumulative_archive)
        if (persistence.get("archive_digest")
                != cumulative_archive["archive_digest"]
                or persistence.get("resident_writeback_performed") is not False):
            raise CognitionCycleCustodianActionError(
                "cycle_custodian_procedure_history_archive_persistence_invalid")
        return {"schema_version":
                "sentientos.boolean_procedure_cycle_generation_material:v1",
            "generation_index": generation_index,
            "prior_archive_digest": prior_archive["archive_digest"],
            "cumulative_archive_digest": cumulative_archive["archive_digest"],
            "archive_name": archive_name,
            "material_receipt": receipt,
            "static_inventory": static_inventory,
            "cumulative_inventory": cumulative_inventory,
            "answer_values_recorded": False,
            "authority": False}
    if action == "verify_external_source":
        return _verify_external_source()
    if action == "import_external_source":
        return _import_external_source(request=request)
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
