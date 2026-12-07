"""Prepare private method-specific induction packets without model inference."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import stat
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.windows_handle_custody import (
    ensure_private_child_directory,
    read_regular_files,
)
from sentientos.strict_json import strict_json_loads
from work.audit_token_matched_representation_prompts import (
    _verify_private_directory,
    _write_private_report,
)
from work.experience_induction_method_packets import (
    _METHODS,
    build_experience_induction_method_packet,
)


def _read_private_json(path: Path) -> dict[str, Any]:
    if path.is_symlink():
        raise ValueError("induction_prepare_input_symlink_forbidden")
    parent = _verify_private_directory(path.parent)
    if os.name == "nt":
        rows = read_regular_files(parent, max_entries=2,
            max_file_bytes=131_072, max_total_bytes=262_144,
            selected_names=(path.name,), require_private_acl=True)
        if len(rows) != 1 or rows[0][0] != path.name:
            raise ValueError("induction_prepare_input_missing")
        raw = rows[0][1]
    else:
        resolved = path.resolve(strict=True)
        if resolved.parent != parent or not resolved.is_file():
            raise ValueError("induction_prepare_input_invalid")
        if resolved.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
            raise ValueError("induction_prepare_input_not_private")
        raw = resolved.read_bytes()
        if len(raw) > 131_072:
            raise ValueError("induction_prepare_input_over_limit")
    try:
        value = strict_json_loads(raw.decode("utf-8", errors="strict"))
    except (UnicodeDecodeError, ValueError):
        raise ValueError("induction_prepare_input_json_invalid") from None
    if not isinstance(value, dict):
        raise ValueError("induction_prepare_input_json_invalid")
    return value


def _create_private_output_directory(path: Path) -> Path:
    if (path.name in {"", ".", ".."} or path.exists() or path.is_symlink()):
        raise ValueError("induction_prepare_output_directory_must_be_new")
    parent = _verify_private_directory(path.parent)
    if os.name == "nt":
        return ensure_private_child_directory(parent, path.name)
    os.mkdir(path, mode=0o700)
    if path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        path.rmdir()
        raise ValueError("induction_prepare_output_directory_not_private")
    return path.resolve(strict=True)


def prepare_experience_induction_method_packets(*, source_packet_path: Path,
        source_audit_path: Path, output_directory: Path
        ) -> dict[str, Any]:
    """Create all five arms over one archive-audited source packet."""
    source_packet = _read_private_json(source_packet_path)
    source_audit = _read_private_json(source_audit_path)
    source_packet_digest = source_packet.get("packet_digest")
    if not isinstance(source_packet_digest, str):
        raise ValueError("induction_prepare_source_packet_digest_missing")
    packets = {
        method: build_experience_induction_method_packet(
            method=method, source_packet=source_packet,
            expected_source_packet_digest=source_packet_digest,
            source_verification_audit=source_audit)
        for method in sorted(_METHODS)
    }
    output = _create_private_output_directory(output_directory)
    for method, packet in packets.items():
        _write_private_report(output / (method + ".json"), packet)
    return {
        "status": "five_non_authoritative_induction_packets_prepared",
        "method_count": len(packets),
        "methods": sorted(packets),
        "source_packet_digest": source_packet_digest,
        "source_verification_audit_digest": source_audit.get("audit_digest"),
        "target_probes_included": False,
        "answer_keys_included": False,
        "inference_performed": False,
        "authority": False,
        "output_directory": str(output),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-packet", type=Path, required=True)
    parser.add_argument("--source-audit", type=Path, required=True)
    parser.add_argument("--output-directory", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = prepare_experience_induction_method_packets(
            source_packet_path=args.source_packet,
            source_audit_path=args.source_audit,
            output_directory=args.output_directory)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps({key: value for key, value in result.items()
        if key != "output_directory"}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
