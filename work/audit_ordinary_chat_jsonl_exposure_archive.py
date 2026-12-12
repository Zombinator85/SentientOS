"""Independently scan local JSONL records for prior exposure to a frozen probe set.

This audit is deliberately metadata-only in its output. It reads JSONL records
and preflight probe inputs in memory, then reports counts, digests, and overlap
counts without printing probe values, prompts, model responses, or answers.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
from typing import Any

TASK_FAMILY_ID = "rootless_integer_affine_transfer_novel_range_v8"
PROBE_FIELDS = frozenset({"probe_input", "probe_inputs"})


def digest(value: Any) -> str:
    wire = json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True).encode("utf-8")
    return "sha256:" + hashlib.sha256(wire).hexdigest()


def extract_targets(preflight: Path) -> set[int]:
    document = json.loads(preflight.read_text(encoding="utf-8"))
    if document.get("schema") != "sentientos.ordinary_chat_independent_transfer_owner_preflight:v3":
        raise ValueError("unexpected frozen preflight schema")
    if document.get("inference_performed") is not False:
        raise ValueError("preflight records inference")
    result: set[int] = set()
    for capture in document.get("captures", []):
        values = capture.get("probe_inputs")
        if not isinstance(values, list) or any(type(v) is not int for v in values):
            raise ValueError("preflight probe inputs are malformed")
        result.update(values)
    if not result:
        raise ValueError("preflight contains no probe inputs")
    return result


def collect_scoped(item: Any) -> tuple[set[int], int, bool]:
    found: set[int] = set()
    scoped_objects = 0
    family_marker = False

    def visit(node: Any, active: bool = False) -> None:
        nonlocal scoped_objects, family_marker
        if isinstance(node, dict):
            listed = node.get("task_family_ids")
            match = (node.get("task_family_id") == TASK_FAMILY_ID
                     or isinstance(listed, list) and TASK_FAMILY_ID in listed)
            family_marker |= match
            active = active or match
            if active:
                scoped_objects += 1
                for key in PROBE_FIELDS:
                    if key in node:
                        value = node[key]
                        values = value if isinstance(value, list) else [value]
                        if any(type(v) is not int for v in values):
                            raise ValueError("family-scoped probe field is not integer data")
                        found.update(values)
            for child in node.values():
                visit(child, active)
        elif isinstance(node, list):
            for child in node:
                visit(child, active)

    visit(item)
    return found, scoped_objects, family_marker


def audit(root: Path, cutoff: datetime, preflight: Path) -> dict[str, Any]:
    cutoff_ts = cutoff.timestamp()
    targets = extract_targets(preflight)
    literal_alternatives = b"|".join(
        str(value).encode("ascii") for value in
        sorted(targets, key=lambda number: (-len(str(number)), number)))
    literal_pattern = re.compile(
        rb"(?<![0-9A-Za-z_.])(?:" + literal_alternatives
        + rb")(?![0-9A-Za-z_.])")
    all_files: list[tuple[str, int, str]] = []
    eligible: list[tuple[Path, int, str, str]] = []
    resolved_root = root.resolve(strict=True)

    def traversal_error(error: OSError) -> None:
        raise ValueError("could not enumerate the full JSONL audit root") from error

    for base, dirs, names in os.walk(resolved_root, onerror=traversal_error):
        dirs.sort()
        for name in sorted(names):
            if not name.lower().endswith(".jsonl"):
                continue
            path = Path(base) / name
            if path.is_symlink():
                raise ValueError("JSONL audit scope contains a symlinked file")
            try:
                stat = path.stat()
            except OSError as exc:
                raise ValueError("could not stat a JSONL file in the audit scope") from exc
            rel = path.relative_to(resolved_root).as_posix()
            file_hash = hashlib.sha256()
            try:
                with path.open("rb") as stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        file_hash.update(chunk)
            except OSError as exc:
                raise ValueError("could not hash a JSONL file in the audit scope") from exc
            record = (rel, stat.st_size, "sha256:" + file_hash.hexdigest())
            all_files.append(record)
            if stat.st_mtime <= cutoff_ts:
                eligible.append((path, stat.st_size, rel, record[2]))

    prior: set[int] = set()
    any_integer_overlap: set[int] = set()
    any_integer_overlap_files = 0
    exact_literal_values: set[bytes] = set()
    exact_literal_files = 0
    family_files = family_objects = scoped_value_rows = malformed_rows = 0
    for path, _size, _rel, _sha in eligible:
        matched_file = False
        file_overlap = False
        literal_overlap = False
        try:
            with path.open("rb") as stream:
                for line in stream:
                    literal_matches = literal_pattern.findall(line)
                    if literal_matches:
                        literal_overlap = True
                        exact_literal_values.update(literal_matches)
                    if not line.strip():
                        continue
                    try:
                        row = json.loads(line)
                    except (json.JSONDecodeError, UnicodeDecodeError):
                        malformed_rows += 1
                        continue

                    def collect_all_integers(value: Any) -> None:
                        nonlocal file_overlap
                        if type(value) is int:
                            if value in targets:
                                any_integer_overlap.add(value)
                                file_overlap = True
                        elif isinstance(value, dict):
                            for child in value.values():
                                collect_all_integers(child)
                        elif isinstance(value, list):
                            for child in value:
                                collect_all_integers(child)

                    collect_all_integers(row)
                    values, object_count, marker = collect_scoped(row)
                    if marker:
                        matched_file = True
                        family_objects += object_count
                        if values:
                            scoped_value_rows += 1
                            prior.update(values)
        except OSError as exc:
            raise ValueError("could not read a JSONL file in the audit scope") from exc
        family_files += int(matched_file)
        any_integer_overlap_files += int(file_overlap)
        exact_literal_files += int(literal_overlap)

    all_files.sort(key=lambda row: row[0])
    eligible_manifest = sorted((rel, size, sha)
                               for _path, size, rel, sha in eligible)
    overlap = targets & prior
    return {
        "schema": "sentientos.ordinary_chat_jsonl_archive_exposure_audit:v2",
        "root": str(root),
        "cutoff_utc": cutoff.astimezone(timezone.utc).isoformat(),
        "auditor_script_sha256": "sha256:" + hashlib.sha256(
            Path(__file__).read_bytes()).hexdigest(),
        "preflight_sha256": "sha256:" + hashlib.sha256(preflight.read_bytes()).hexdigest(),
        "target_count": len(targets),
        "target_values_digest": digest(sorted(targets)),
        "jsonl_current_file_count": len(all_files),
        "jsonl_at_cutoff_file_count": len(eligible),
        "jsonl_at_cutoff_bytes": sum(size for _path, size, _rel, _sha in eligible),
        "historical_file_set_reconstructed_from_current_mtime": True,
        "historical_file_set_completeness_established": False,
        "jsonl_at_cutoff_path_size_sha256_manifest_digest": digest(eligible_manifest),
        "family_marker_file_count_at_cutoff": family_files,
        "family_scoped_object_count_at_cutoff": family_objects,
        "family_scoped_probe_row_count_at_cutoff": scoped_value_rows,
        "unique_prior_family_probe_input_count": len(prior),
        "prior_family_probe_inputs_digest": digest(sorted(prior)),
        "frozen_target_overlap_count": len(overlap),
        "frozen_target_overlap_digest": digest(sorted(overlap)),
        "any_structured_integer_overlap_count": len(any_integer_overlap),
        "any_structured_integer_overlap_file_count": any_integer_overlap_files,
        "any_integer_overlap_is_not_evidence_of_task_exposure": True,
        "exact_probe_number_literal_value_count": len(exact_literal_values),
        "exact_probe_number_literal_file_count": exact_literal_files,
        "literal_overlap_is_not_evidence_of_task_exposure": True,
        "malformed_jsonl_record_count": malformed_rows,
        "structured_family_scan_does_not_cover_unmarked_free_text": True,
        "probe_values_or_record_contents_emitted": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--cutoff", required=True,
                        help="UTC timestamp, e.g. 2026-12-11T11:54:00Z")
    parser.add_argument("--preflight", type=Path, required=True)
    args = parser.parse_args()
    cutoff = datetime.fromisoformat(args.cutoff.replace("Z", "+00:00"))
    result = audit(args.root, cutoff, args.preflight)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
