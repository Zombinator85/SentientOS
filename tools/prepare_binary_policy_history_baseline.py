"""Generate and seal the private task bundle for the binary-history baseline.

This custodian-only action writes answer-bearing source and target rosters,
their shared answer-free candidate archive, and an implementation-bound freeze
record beneath the existing WSL private directory. It prints only commitments
and audit counts. It does not run acquisition or score an experiment.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import tempfile
from collections.abc import Mapping
from pathlib import Path
from typing import Any


ROOT = Path("/var/lib/sentient-cycle")
PRIVATE = ROOT / "private"
CUSTODIAN = "sentient-custodian"
SEALED_GROUP = "sentient-cycle-sealed"
FREEZE_NAME = "binary-history-baseline-bundle.json"
VERSIONED_FREEZE_NAME = re.compile(
    r"binary-history-baseline-bundle-[0-9a-f]{16}\.json\Z")
FREEZE_SCHEMA = "sentientos.binary_policy_history_baseline_freeze:v1"
BUNDLE_SCHEMA = "sentientos.binary_policy_history_baseline_bundle:v1"


class BinaryHistoryFreezeError(ValueError):
    """The baseline bundle cannot be safely generated or sealed."""


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _bytes_digest(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def _verify_private_directory() -> tuple[int, int]:
    import grp
    import pwd

    if os.name != "posix" or not hasattr(os, "geteuid"):
        raise BinaryHistoryFreezeError("binary_history_freeze_requires_posix")
    owner = pwd.getpwnam(CUSTODIAN).pw_uid
    group = grp.getgrnam(SEALED_GROUP).gr_gid
    info = PRIVATE.lstat()
    if (os.geteuid() != owner or stat.S_ISLNK(info.st_mode)
            or not stat.S_ISDIR(info.st_mode) or info.st_uid != owner
            or info.st_gid != group
            or stat.S_IMODE(info.st_mode) != 0o750
            or PRIVATE.resolve(strict=True) != PRIVATE.absolute()):
        raise BinaryHistoryFreezeError(
            "binary_history_freeze_private_directory_invalid")
    return owner, group


def _publish_bundle(*, payloads: Mapping[str, tuple[bytes, int]],
        owner: int, group: int) -> None:
    staged: dict[str, Path] = {}
    try:
        for name, (payload, mode) in payloads.items():
            if Path(name).name != name or name in {".", ".."}:
                raise BinaryHistoryFreezeError(
                    "binary_history_freeze_output_name_invalid")
            target = PRIVATE / name
            if target.exists() or target.is_symlink():
                info = target.stat(follow_symlinks=False)
                if (target.is_symlink() or not target.is_file()
                        or info.st_uid != owner or info.st_gid != group
                        or stat.S_IMODE(info.st_mode) != mode
                        or target.read_bytes() != payload):
                    raise BinaryHistoryFreezeError(
                        "binary_history_freeze_output_already_exists")
                continue
            descriptor, temporary_name = tempfile.mkstemp(
                prefix=".binary-history-freeze-", dir=PRIVATE)
            temporary = Path(temporary_name)
            staged[name] = temporary
            try:
                os.fchown(descriptor, owner, group)
                os.fchmod(descriptor, mode)
                with os.fdopen(descriptor, "wb") as handle:
                    handle.write(payload)
                    handle.flush()
                    os.fsync(handle.fileno())
            except Exception:
                try:
                    os.close(descriptor)
                except OSError:
                    pass
                raise
        for name, temporary in staged.items():
            try:
                os.link(temporary, PRIVATE / name)
            except FileExistsError as exc:
                raise BinaryHistoryFreezeError(
                    "binary_history_freeze_output_collision") from exc
        directory_fd = os.open(PRIVATE, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        for temporary in staged.values():
            try:
                temporary.unlink()
            except FileNotFoundError:
                pass


def prepare_and_freeze_binary_history_baseline(*, protocol_digest: str,
        signing_key_id: str, bundle_name: str = FREEZE_NAME
        ) -> dict[str, Any]:
    """Generate immutable source/target rosters and pin their implementation."""
    if (not isinstance(protocol_digest, str)
            or re.fullmatch(r"sha256:[0-9a-f]{64}", protocol_digest) is None
            or not isinstance(signing_key_id, str)
            or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}",
                signing_key_id) is None
            or (bundle_name != FREEZE_NAME
                and (not isinstance(bundle_name, str)
                    or VERSIONED_FREEZE_NAME.fullmatch(bundle_name) is None))):
        raise BinaryHistoryFreezeError("binary_history_freeze_input_invalid")
    owner, group = _verify_private_directory()
    from tools.score_boolean_procedure_cycle_packets import (
        current_implementation_file_digests,
        current_scorer_software_digest,
    )
    from work.binary_policy_history_candidate_library import (
        build_binary_policy_history_candidate_library,
    )
    from work.prepare_binary_policy_history_baseline_cohort import (
        prepare_binary_policy_history_baseline_cohort,
        prepare_binary_policy_history_source_roster,
    )

    target, target_audit = prepare_binary_policy_history_baseline_cohort(
        protocol_digest=protocol_digest)
    source, source_audit = prepare_binary_policy_history_source_roster(
        target_cohort=target)
    archive = build_binary_policy_history_candidate_library(
        cohort=target, source_tasks=source["tasks"])
    if (source.get("target_cohort_id") != target.get("cohort_id")
            or source_audit.get("cross_source_and_target_inputs_disjoint")
                is not True
            or archive.get("source_program_coverage_verified") is not True
            or archive.get("target_program_coverage_verified") is not True):
        raise BinaryHistoryFreezeError("binary_history_freeze_audit_failed")

    target_bytes = _canonical(target)
    source_bytes = _canonical(source)
    archive_bytes = _canonical(archive)
    semantic = {
        "schema_version": FREEZE_SCHEMA,
        "protocol_digest": protocol_digest,
        "signing_key_id": signing_key_id,
        "target_cohort_digest": _bytes_digest(target_bytes),
        "target_audit_digest": target_audit["audit_digest"],
        "source_roster_digest": _bytes_digest(source_bytes),
        "source_audit_digest": source_audit["audit_digest"],
        "candidate_archive_digest": archive["archive_digest"],
        "candidate_archive_file_digest": _bytes_digest(archive_bytes),
        "implementation_file_digests": current_implementation_file_digests(),
        "scorer_software_digest": current_scorer_software_digest(),
        "target_task_count": len(target["tasks"]),
        "source_task_count": len(source["tasks"]),
        "answer_values_recorded": False,
        "authority": False,
    }
    freeze = {**semantic, "freeze_digest": _digest(semantic)}
    bundle = {"schema_version": BUNDLE_SCHEMA,
        "freeze": freeze, "target_cohort": target,
        "source_roster": source, "candidate_archive": archive}
    payloads = {bundle_name: (_canonical(bundle), 0o440)}
    _publish_bundle(payloads=payloads, owner=owner, group=group)
    return {"freeze_digest": freeze["freeze_digest"],
        "bundle_name": bundle_name,
        "protocol_digest": protocol_digest,
        "target_cohort_digest": freeze["target_cohort_digest"],
        "source_roster_digest": freeze["source_roster_digest"],
        "candidate_archive_digest": freeze["candidate_archive_digest"],
        "target_task_count": freeze["target_task_count"],
        "source_task_count": freeze["source_task_count"],
        "implementation_file_digests": freeze[
            "implementation_file_digests"],
        "answer_values_recorded": False, "authority": False}
