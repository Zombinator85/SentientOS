#!/usr/bin/env python3
"""Create one private, evaluator-held variable-mapping roster and key."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import secrets
import stat
import sys
from typing import Any

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from sentientos.developmental_model_replacement_experiment import (
    build_variable_mapping_application_roster_v3,
    build_variable_mapping_application_roster_v2,
)
from sentientos.windows_handle_custody import (
    read_explicit_file,
    verify_explicit_directory,
)


def _private_output_directory(path: Path) -> Path:
    if path.is_symlink() or not path.is_dir():
        raise ValueError("variable_mapping_roster_output_directory_invalid")
    resolved = path.resolve(strict=True)
    if resolved == REPO or REPO in resolved.parents:
        raise ValueError("variable_mapping_roster_inside_repository")
    if os.name == "nt":
        verify_explicit_directory(resolved, require_private_acl=True)
    elif resolved.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise ValueError("variable_mapping_roster_directory_not_private")
    return resolved


def _write_new_private_file(path: Path, raw: bytes, *, max_bytes: int) -> None:
    parent = _private_output_directory(path.parent)
    target = parent / path.name
    if target.exists() or target.is_symlink():
        raise ValueError("variable_mapping_roster_output_exists")
    descriptor = os.open(target,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
        0o600)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
    except Exception:
        target.unlink(missing_ok=True)
        raise
    if os.name == "nt":
        read_explicit_file(target, max_bytes=max_bytes, require_private_acl=True)
    elif target.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        target.unlink(missing_ok=True)
        raise ValueError("variable_mapping_roster_file_not_private")


def create_private_roster(output_directory: Path, *,
        protocol_version: int = 2) -> dict[str, Any]:
    if type(protocol_version) is not int or protocol_version not in {2, 3}:
        raise ValueError("variable_mapping_roster_protocol_version_invalid")
    directory = _private_output_directory(output_directory)
    key_path = directory / "variable-mapping-task-commitment.key"
    roster_path = directory / "variable-mapping-private-roster.json"
    if any(path.exists() or path.is_symlink()
            for path in (key_path, roster_path)):
        raise ValueError("variable_mapping_roster_output_exists")
    master_key = secrets.token_hex(32)
    key_raw = master_key.encode("ascii")
    _write_new_private_file(key_path, key_raw, max_bytes=64)
    roster_seed = secrets.randbelow(2**32 - 1) + 1
    build = (build_variable_mapping_application_roster_v3
        if protocol_version == 3 else
        build_variable_mapping_application_roster_v2)
    roster = build(master_key, roster_seed=roster_seed)
    roster_raw = (json.dumps(roster, sort_keys=True, indent=2) + "\n").encode(
        "utf-8")
    _write_new_private_file(roster_path, roster_raw, max_bytes=256 * 1024)
    import hashlib
    return {
        "schema_version": ("sentientos.variable_mapping_private_roster_receipt:v3"
            if protocol_version == 3 else
            "sentientos.variable_mapping_private_roster_receipt:v2"),
        "roster_seed": roster_seed,
        "roster_digest": roster["roster_digest"],
        "task_commitment_key_file_sha256": hashlib.sha256(key_raw).hexdigest(),
        "pair_count": roster["pair_count"],
        "pair_count_by_slope_sign": roster["pair_count_by_slope_sign"],
        "pair_count_by_offset_stratum": roster["pair_count_by_offset_stratum"],
        "source_runs_per_pair": (3 if protocol_version == 3 else 2),
        "probes_per_source_task": (14 if protocol_version == 3 else 2),
        "source_probe_opportunities_per_pair": (
            42 if protocol_version == 3 else 4),
        "private_files_created": [key_path.name, roster_path.name],
        "coefficients_and_answers_printed": False,
        "inference_performed": False,
        "authority": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-directory", type=Path, required=True,
        help="existing private directory outside the repository")
    parser.add_argument("--protocol-version", type=int, choices=(2, 3),
        default=2, help="use v3 for 42 distinct support opportunities per mapping")
    args = parser.parse_args()
    try:
        receipt = create_private_roster(args.output_directory.expanduser(),
            protocol_version=args.protocol_version)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(2, f"blocked: {exc}\n")
    print(json.dumps(receipt, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
