"""Generate and seal matched cycle and strategy-seed cohorts in WSL.

Run as ``sentient-custodian`` only after the protocol, design digests, and
oracle key identity are fixed. The command writes answer-bearing rosters and
their implementation freeze under the private custodian directory and prints
only answer-free audit commitments.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import sys
import tempfile
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from tools.prepare_cognition_cycle_cohort import (
    prepare_cognition_cycle_cohort,
    prepare_cycle_seed_cohort,
)


ROOT = Path("/var/lib/sentient-cycle")
PRIVATE = ROOT / "private"
CUSTODIAN = "sentient-custodian"
SEALED_GROUP = "sentient-cycle-sealed"
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_KEY_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def build_cycle_freeze_record(*, cohort: Mapping[str, Any],
        seed_cohort: Mapping[str, Any], protocol_digest: str,
        signing_key_id: str) -> dict[str, Any]:
    """Bind both private rosters, scorer, and full implementation revision."""
    from tools.prepare_cognition_cycle_cohort import (
        audit_cycle_seed_cohort,
        audit_boolean_procedure_cycle_roster,
    )
    from tools.score_boolean_procedure_cycle_packets import (
        FREEZE_SCHEMA,
        current_implementation_file_digests,
        current_scorer_software_digest,
    )

    if (not isinstance(protocol_digest, str)
            or not _DIGEST.fullmatch(protocol_digest)
            or not isinstance(signing_key_id, str)
            or _KEY_ID.fullmatch(signing_key_id) is None):
        raise ValueError("cycle_freeze_input_invalid")
    audit_boolean_procedure_cycle_roster(cohort=cohort)
    audit_cycle_seed_cohort(cohort=seed_cohort)
    files = current_implementation_file_digests()
    semantic = {
        "schema_version": FREEZE_SCHEMA,
        "cohort_digest": _digest(cohort),
        "seed_cohort_digest": _digest(seed_cohort),
        "protocol_digest": protocol_digest,
        "scorer_software_digest": current_scorer_software_digest(),
        "signing_key_id": signing_key_id,
        "implementation_file_digests": files,
        "authority": False,
    }
    return semantic


def _verify_private_directory() -> tuple[int, int]:
    import grp
    import pwd

    if os.name != "posix" or os.geteuid() != pwd.getpwnam(CUSTODIAN).pw_uid:
        raise RuntimeError("cycle_freeze_custodian_identity_required")
    info = PRIVATE.lstat()
    owner = pwd.getpwnam(CUSTODIAN).pw_uid
    group = grp.getgrnam(SEALED_GROUP).gr_gid
    if (stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode)
            or info.st_uid != owner or info.st_gid != group
            or stat.S_IMODE(info.st_mode) != 0o750):
        raise RuntimeError("cycle_freeze_private_directory_invalid")
    return owner, group


def _publish_bundle(*, payloads: Mapping[str, tuple[bytes, int]],
        owner: int, group: int) -> None:
    targets = {name: PRIVATE / name for name in payloads}
    staged: dict[str, Path] = {}
    try:
        for name, (payload, mode) in payloads.items():
            target = targets[name]
            if target.exists() or target.is_symlink():
                info = target.stat(follow_symlinks=False)
                if (target.is_symlink() or not target.is_file()
                        or info.st_uid != owner or info.st_gid != group
                        or stat.S_IMODE(info.st_mode) != mode
                        or target.read_bytes() != payload):
                    raise RuntimeError("cycle_freeze_output_already_exists")
                continue
            descriptor, temporary_name = tempfile.mkstemp(
                prefix=".cycle-freeze-", dir=PRIVATE)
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
                os.link(temporary, targets[name])
            except FileExistsError:
                info = targets[name].stat(follow_symlinks=False)
                if (targets[name].is_symlink()
                        or not targets[name].is_file()
                        or info.st_uid != owner or info.st_gid != group
                        or stat.S_IMODE(info.st_mode) != payloads[name][1]
                        or targets[name].read_bytes() != payloads[name][0]):
                    raise RuntimeError("cycle_freeze_output_already_exists")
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


def prepare_and_freeze_cycle_cohorts(*, cycle_design_digest: str,
        seed_design_digest: str, protocol_digest: str,
        signing_key_id: str) -> dict[str, Any]:
    """Generate answer-bearing task rosters and seal both with one freeze."""
    owner, group = _verify_private_directory()
    cohort, cohort_audit = prepare_cognition_cycle_cohort(
        cycle_design_digest=cycle_design_digest)
    seed_cohort, seed_audit = prepare_cycle_seed_cohort(
        seed_design_digest=seed_design_digest)
    freeze = build_cycle_freeze_record(cohort=cohort,
        seed_cohort=seed_cohort, protocol_digest=protocol_digest,
        signing_key_id=signing_key_id)
    payloads = {
        "cohort.json": (_canonical(cohort), 0o640),
        "seed-cohort.json": (_canonical(seed_cohort), 0o640),
        "cycle-freeze.json": (_canonical(freeze), 0o440),
    }
    _publish_bundle(payloads=payloads, owner=owner, group=group)
    return {
        "cohort_digest": freeze["cohort_digest"],
        "seed_cohort_digest": freeze["seed_cohort_digest"],
        "protocol_digest": protocol_digest,
        "scorer_software_digest": freeze["scorer_software_digest"],
        "cycle_task_count": cohort_audit["unique_task_count"],
        "seed_task_count": seed_audit["task_count"],
        "seed_strategy_priority_counts": seed_audit[
            "strategy_priority_counts"],
        "answer_values_recorded": False,
        "authority": False,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cycle-design-digest", required=True)
    parser.add_argument("--seed-design-digest", required=True)
    parser.add_argument("--protocol-digest", required=True)
    parser.add_argument("--signing-key-id", required=True)
    args = parser.parse_args(argv)
    try:
        result = prepare_and_freeze_cycle_cohorts(
            cycle_design_digest=args.cycle_design_digest,
            seed_design_digest=args.seed_design_digest,
            protocol_digest=args.protocol_digest,
            signing_key_id=args.signing_key_id)
    except (OSError, ValueError, RuntimeError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
