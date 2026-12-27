"""Publish the safe library-arm projection from a qualified source archive.

Run this once as the provisioned SentientOS custodian after the full archive
is frozen. The library runners receive the answer-free inventory, never the
archive containing qualification rows. The output type is selected by the
task family: Boolean for text tasks and text for typed-sequence tasks.
"""
from __future__ import annotations

import argparse
import grp
import json
import os
import pwd
import stat
import sys
from pathlib import Path
from typing import Sequence

from sentientos.experimental_procedural_skill_archive import (
    load_experimental_procedure_archive,
)
from tools.boolean_procedure_cycle_library import (
    CycleLibraryCandidateError,
    build_cycle_library_candidate_inventory,
    write_cycle_library_candidate_inventory,
)
from tools.cognition_cycle_paths import cycle_root

CUSTODIAN = "sentient-custodian"
LIBRARY_GROUP = "sentient-cycle-library"
SEALED_GROUP = "sentient-cycle-sealed"
ROOT = cycle_root()
PRIVATE = ROOT / "private"
SOURCE_ARCHIVE = PRIVATE / "qualified-source-archive.json"
SOURCE_DIRECTORY = ROOT / "source-archive"
INVENTORY_NAME = "cycle-library-candidates.json"


def _check_source() -> None:
    parent_info = PRIVATE.lstat()
    file_info = SOURCE_ARCHIVE.lstat()
    custodian_uid = pwd.getpwnam(CUSTODIAN).pw_uid
    sealed_gid = grp.getgrnam(SEALED_GROUP).gr_gid
    if (stat.S_ISLNK(parent_info.st_mode)
            or not stat.S_ISDIR(parent_info.st_mode)
            or parent_info.st_uid != custodian_uid
            or parent_info.st_gid != sealed_gid
            or stat.S_IMODE(parent_info.st_mode) != 0o750
            or PRIVATE.resolve(strict=True) != PRIVATE.absolute()
            or stat.S_ISLNK(file_info.st_mode)
            or not stat.S_ISREG(file_info.st_mode)
            or file_info.st_uid != custodian_uid
            or file_info.st_gid != sealed_gid
            or stat.S_IMODE(file_info.st_mode) not in {0o440, 0o640}
            or SOURCE_ARCHIVE.resolve(strict=True)
                != SOURCE_ARCHIVE.absolute()):
        raise CycleLibraryCandidateError(
            "cycle_library_private_archive_path_invalid")


def _check_destination(*, destination: Path) -> None:
    parent = destination.parent
    parent_info = parent.lstat()
    custodian_uid = pwd.getpwnam(CUSTODIAN).pw_uid
    library_gid = grp.getgrnam(LIBRARY_GROUP).gr_gid
    if (parent != SOURCE_DIRECTORY
            or stat.S_ISLNK(parent_info.st_mode)
            or not stat.S_ISDIR(parent_info.st_mode)
            or parent_info.st_uid != custodian_uid
            or parent_info.st_gid != library_gid
            or stat.S_IMODE(parent_info.st_mode) != 0o2750
            or parent.resolve(strict=True) != parent.absolute()
            or destination.name != INVENTORY_NAME
            or destination.exists() or destination.is_symlink()):
        raise CycleLibraryCandidateError(
            "cycle_library_inventory_destination_invalid")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-type", choices=("boolean", "text"),
        default="boolean")
    args = parser.parse_args(argv)
    try:
        if os.geteuid() != pwd.getpwnam(CUSTODIAN).pw_uid:
            raise CycleLibraryCandidateError("cycle_library_custodian_required")
        destination = SOURCE_DIRECTORY / INVENTORY_NAME
        _check_source()
        _check_destination(destination=destination)
        archive, _ = load_experimental_procedure_archive(SOURCE_ARCHIVE)
        inventory = build_cycle_library_candidate_inventory(
            archive=archive,
            expected_archive_digest=archive["archive_digest"],
            input_type="text", output_type=args.output_type)
        if not inventory["candidates"]:
            raise CycleLibraryCandidateError(
                "cycle_library_candidate_inventory_empty")
        write_cycle_library_candidate_inventory(
            inventory=inventory, path=destination)
        print(json.dumps({
            "status": "answer_free_library_inventory_published",
            "procedure_archive_digest": inventory["procedure_archive_digest"],
            "inventory_digest": inventory["inventory_digest"],
            "candidate_count": inventory["candidate_count"],
            "input_type": "text", "output_type": args.output_type,
            "source_receipts_included": False,
            "answer_values_recorded": False,
            "authority": False,
        }, sort_keys=True, separators=(",", ":")))
        return 0
    except (OSError, CycleLibraryCandidateError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
