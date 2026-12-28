"""Publish typed Stitch templates derived from the sealed source archive.

Run as the provisioned SentientOS custodian after a qualified source archive
exists. Stitch receives verified procedure packets only, never task examples,
qualification answers, or held-out answers. The published template inventory
is answer-free and remains unqualified for every target task.
"""
from __future__ import annotations

import argparse
import json
import os
import stat
import sys
import tempfile
from pathlib import Path
from typing import Sequence

from sentientos.experimental_procedural_skill_archive import (
    load_experimental_procedure_archive,
)
from tools.cognition_cycle_paths import cycle_root
from tools.stitch_program_candidate_search import (
    StitchCandidateSearchError,
    build_stitch_program_template_inventory,
    verify_stitch_program_template_inventory,
)
from tools.stitch_program_interchange import (
    StitchInterchangeError,
    build_stitch_program_packet,
    run_stitch_program_abstraction_search,
)

CUSTODIAN = "sentient-custodian"
SEALED_GROUP = "sentient-cycle-sealed"
ROOT = cycle_root()
PRIVATE = ROOT / "private"
SOURCE_ARCHIVE = PRIVATE / "qualified-source-archive.json"
STITCH_VERSION = "0.1.29"
STITCH_ITERATIONS = 1
STITCH_MAX_ARITY = 3


def stitch_inventory_name(*, archive_digest: str) -> str:
    """Return the immutable output name bound to one source archive."""
    if (not isinstance(archive_digest, str)
            or len(archive_digest) != 71
            or not archive_digest.startswith("sha256:")
            or any(character not in "0123456789abcdef"
                for character in archive_digest[7:])):
        raise StitchCandidateSearchError(
            "stitch_template_inventory_archive_digest_invalid")
    return "stitch-template-inventory-" + archive_digest[7:] + ".json"


def _check_source() -> None:
    import grp
    import pwd

    owner = pwd.getpwnam(CUSTODIAN).pw_uid
    group = grp.getgrnam(SEALED_GROUP).gr_gid
    try:
        directory = PRIVATE.lstat()
        source = SOURCE_ARCHIVE.lstat()
    except OSError as exc:
        raise StitchCandidateSearchError(
            "stitch_template_source_archive_unavailable") from exc
    if (stat.S_ISLNK(directory.st_mode)
            or not stat.S_ISDIR(directory.st_mode)
            or directory.st_uid != owner or directory.st_gid != group
            or stat.S_IMODE(directory.st_mode) != 0o750
            or PRIVATE.resolve(strict=True) != PRIVATE.absolute()
            or stat.S_ISLNK(source.st_mode)
            or not stat.S_ISREG(source.st_mode)
            or source.st_uid != owner or source.st_gid != group
            or stat.S_IMODE(source.st_mode) not in {0o440, 0o640}
            or SOURCE_ARCHIVE.resolve(strict=True) != SOURCE_ARCHIVE.absolute()):
        raise StitchCandidateSearchError(
            "stitch_template_source_archive_path_invalid")


def _publish_inventory(*, inventory: dict[str, object]) -> Path:
    import grp
    import pwd

    checked = verify_stitch_program_template_inventory(
        inventory=inventory,
        expected_archive_digest=str(inventory["source_archive_digest"]))
    owner = pwd.getpwnam(CUSTODIAN).pw_uid
    group = grp.getgrnam(SEALED_GROUP).gr_gid
    directory = PRIVATE.lstat()
    if (stat.S_ISLNK(directory.st_mode)
            or not stat.S_ISDIR(directory.st_mode)
            or directory.st_uid != owner or directory.st_gid != group
            or stat.S_IMODE(directory.st_mode) != 0o750
            or PRIVATE.resolve(strict=True) != PRIVATE.absolute()):
        raise StitchCandidateSearchError(
            "stitch_template_destination_directory_invalid")
    target = PRIVATE / stitch_inventory_name(
        archive_digest=checked["source_archive_digest"])
    payload = json.dumps(checked, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8") + b"\n"
    descriptor, temporary = tempfile.mkstemp(
        prefix=".stitch-template-inventory-", dir=PRIVATE)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
            os.fchown(stream.fileno(), owner, group)
            os.fchmod(stream.fileno(), 0o440)
        os.link(temporary, target)
        directory_descriptor = os.open(PRIVATE, os.O_RDONLY)
        try:
            os.fsync(directory_descriptor)
        finally:
            os.close(directory_descriptor)
    except FileExistsError as exc:
        raise StitchCandidateSearchError(
            "stitch_template_inventory_already_published") from exc
    except OSError as exc:
        raise StitchCandidateSearchError(
            "stitch_template_inventory_publish_failed") from exc
    finally:
        try:
            os.unlink(temporary)
        except OSError:
            pass
    return target


def _load_existing_inventory(*, archive_digest: str
        ) -> dict[str, object] | None:
    import grp
    import pwd

    target = PRIVATE / stitch_inventory_name(archive_digest=archive_digest)
    try:
        info = target.lstat()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise StitchCandidateSearchError(
            "stitch_template_inventory_path_invalid") from exc
    owner = pwd.getpwnam(CUSTODIAN).pw_uid
    group = grp.getgrnam(SEALED_GROUP).gr_gid
    if (stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode)
            or info.st_uid != owner or info.st_gid != group
            or stat.S_IMODE(info.st_mode) != 0o440
            or target.resolve(strict=True) != target.absolute()
            or info.st_size > 16 * 1024 * 1024):
        raise StitchCandidateSearchError(
            "stitch_template_inventory_path_invalid")
    try:
        value = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise StitchCandidateSearchError(
            "stitch_template_inventory_unavailable") from exc
    return verify_stitch_program_template_inventory(inventory=value,
        expected_archive_digest=archive_digest)


def _summary(*, inventory: dict[str, object], status: str
        ) -> dict[str, object]:
    return {"status": status,
        "source_archive_digest": inventory["source_archive_digest"],
        "source_result_digest": inventory["source_result_digest"],
        "inventory_digest": inventory["inventory_digest"],
        "source_procedure_count": len(inventory["source_skill_digests"]),
        "template_count": inventory["template_count"],
        "stitch_version": inventory["stitch_version"],
        "iterations_requested": inventory["iterations_requested"],
        "max_arity": inventory["max_arity"],
        "all_source_round_trips_verified": True,
        "qualification_inherited": False,
        "qualification_answers_accessed": False,
        "heldout_answers_accessed": False,
        "inventory_file_published": stitch_inventory_name(
            archive_digest=inventory["source_archive_digest"]),
        "model_inference": False,
        "cuda_used": False,
        "authority": False}


def prepare_stitch_template_inventory() -> dict[str, object]:
    """Build, verify, and immutably publish source-derived templates."""
    import pwd

    if os.name != "posix" or os.geteuid() != pwd.getpwnam(CUSTODIAN).pw_uid:
        raise StitchCandidateSearchError("stitch_template_custodian_required")
    _check_source()
    archive, _ = load_experimental_procedure_archive(SOURCE_ARCHIVE)
    existing = _load_existing_inventory(archive_digest=archive["archive_digest"])
    if existing is not None:
        return _summary(inventory=existing,
            status=("stitch_template_inventory_reused"
                if existing["template_count"] else
                "stitch_template_inventory_reused_no_templates"))
    eligible = [skill for skill in archive["procedures"]
        if skill.get("input_type") == "text"
            and skill.get("output_type") == "boolean"]
    if len(eligible) < 2:
        raise StitchCandidateSearchError(
            "stitch_template_source_type_cohort_too_small")
    packets = [build_stitch_program_packet(source_archive=archive,
        source_skill_digest=skill["skill_digest"]) for skill in eligible]
    result = run_stitch_program_abstraction_search(packets=packets,
        iterations=STITCH_ITERATIONS, max_arity=STITCH_MAX_ARITY,
        stitch_version=STITCH_VERSION)
    inventory = build_stitch_program_template_inventory(result=result,
        source_packets=packets)
    _publish_inventory(inventory=inventory)
    return _summary(inventory=inventory,
        status=("stitch_template_inventory_published"
            if inventory["template_count"] else
            "stitch_template_inventory_published_no_templates"))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true", required=True,
        help="publish the immutable answer-free template inventory")
    parser.parse_args(argv)
    try:
        print(json.dumps(prepare_stitch_template_inventory(), sort_keys=True,
            separators=(",", ":")))
        return 0
    except (OSError, StitchCandidateSearchError, StitchInterchangeError,
            ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
