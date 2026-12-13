"""Inventory published probe inputs for the ordinary-chat transfer family.

The inventory contains input values only, plus source artifact fingerprints.
It scans committed experiment JSON under ``artifacts/experiments`` and does not
claim coverage of private resident history. Use the output as one reviewed
component of the prior-exposure inventory, never as proof of completeness.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path
from typing import Any

TASK_FAMILY_ID = "rootless_integer_affine_transfer_novel_range_v8"
SCHEMA = "sentientos.ordinary_chat_prior_probe_exposure_inventory:v1"
PROBE_FIELDS = frozenset({"probe_input", "probe_inputs"})


def _canonical_digest(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=True).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def _input_values(value: Any, *, scalar: bool) -> list[int]:
    values: list[int] = []
    def visit(item: Any) -> None:
        if type(item) is int:
            values.append(item)
        elif isinstance(item, list):
            for child in item:
                visit(child)
        elif isinstance(item, dict):
            if scalar:
                raise ValueError("scalar probe_input field is not an integer")
            for child in item.values():
                visit(child)
        else:
            raise ValueError("probe input field contains a noninteger value")
    visit(value)
    return values


def _collect_scoped(document: Any) -> tuple[set[int], int, bool]:
    values: set[int] = set()
    scoped_objects = 0
    family_literal = False

    def visit(item: Any, active: bool = False) -> None:
        nonlocal scoped_objects, family_literal
        if isinstance(item, dict):
            family = item.get("task_family_id")
            family_list = item.get("task_family_ids")
            has_family = (family == TASK_FAMILY_ID
                or isinstance(family_list, list) and TASK_FAMILY_ID in family_list)
            family_literal |= has_family
            active = active or has_family
            if active:
                scoped_objects += 1
                for key, value in item.items():
                    if key in PROBE_FIELDS:
                        raw_values = _input_values(value, scalar=key == "probe_input")
                        if any(abs(number) > 1_000_000 for number in raw_values):
                            raise ValueError("published probe input exceeds task bounds")
                        values.update(raw_values)
            for child in item.values():
                visit(child, active)
        elif isinstance(item, list):
            for child in item:
                visit(child, active)

    visit(document)
    return values, scoped_objects, family_literal


def _committed_json_artifacts(repository_root: Path
        ) -> tuple[str, list[tuple[str, bytes]]]:
    """Read experiment JSON from one immutable Git tree, never the index/worktree."""
    revision = subprocess.run(["git", "rev-parse", "--verify", "HEAD^{commit}"],
        cwd=repository_root, check=True, capture_output=True,
        text=True).stdout.strip()
    tree = subprocess.run(["git", "ls-tree", "-r", "-z", "--full-tree",
        revision, "--", "artifacts/experiments"], cwd=repository_root,
        check=True, capture_output=True).stdout
    objects: list[tuple[str, str, str]] = []
    for entry in tree.split(b"\0"):
        if not entry:
            continue
        metadata, raw_path = entry.split(b"\t", 1)
        mode, object_type, object_id = metadata.decode("ascii").split()
        if not raw_path.lower().endswith(b".json"):
            continue
        if object_type != "blob" or mode not in {"100644", "100755"}:
            raise ValueError("committed experiment JSON is not a regular blob")
        objects.append((object_id, raw_path.decode("utf-8"), mode))

    if not objects:
        return revision, []
    batch = subprocess.run(["git", "cat-file", "--batch"], cwd=repository_root,
        input="".join(f"{object_id}\n" for object_id, _path, _mode
            in objects).encode("ascii"), check=True, capture_output=True).stdout
    result: list[tuple[str, bytes]] = []
    cursor = 0
    for expected_id, path, _mode in objects:
        header_end = batch.find(b"\n", cursor)
        if header_end < 0:
            raise ValueError("committed artifact object header is truncated")
        header = batch[cursor:header_end].decode("ascii").split()
        if len(header) != 3 or header[0] != expected_id or header[1] != "blob":
            raise ValueError("committed artifact object identity is invalid")
        try:
            size = int(header[2])
        except ValueError as exc:
            raise ValueError("committed artifact object size is invalid") from exc
        payload_start = header_end + 1
        payload_end = payload_start + size
        if (size < 0 or payload_end >= len(batch)
                or batch[payload_end:payload_end + 1] != b"\n"):
            raise ValueError("committed artifact object payload is truncated")
        result.append((path, batch[payload_start:payload_end]))
        cursor = payload_end + 1
    if cursor != len(batch):
        raise ValueError("committed artifact object batch has trailing data")
    return revision, result


def collect_inventory(repository_root: Path) -> dict[str, Any]:
    root = repository_root.resolve(strict=True)
    revision, artifact_blobs = _committed_json_artifacts(root)
    artifact_blobs.sort(key=lambda row: row[0])
    entries: list[dict[str, Any]] = []
    all_inputs: set[int] = set()
    literal_file_count = 0
    unscoped_literal_file_count = 0
    recognized_value_count = 0

    for artifact_path, raw in artifact_blobs:
        if TASK_FAMILY_ID.encode("ascii") not in raw:
            continue
        literal_file_count += 1
        try:
            document = json.loads(raw)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise ValueError("published family artifact is not valid JSON") from exc
        values, scoped_objects, family_literal = _collect_scoped(document)
        has_probe_fields = any(field.encode("ascii") in raw
            for field in PROBE_FIELDS)
        if has_probe_fields and (not family_literal or not scoped_objects):
            unscoped_literal_file_count += 1
        ordered = sorted(values)
        recognized_value_count += len(ordered)
        all_inputs.update(values)
        entries.append({
            "artifact": artifact_path,
            "artifact_sha256": "sha256:" + hashlib.sha256(raw).hexdigest(),
            "scoped_object_count": scoped_objects,
            "distinct_probe_input_count": len(ordered),
            "probe_input_values_digest": _canonical_digest(ordered),
        })

    source_manifest = {
        "schema": "sentientos.ordinary_chat_prior_probe_exposure_source_manifest:v1",
        "task_family_id": TASK_FAMILY_ID,
        "collector_script_sha256": "sha256:" + hashlib.sha256(
            Path(__file__).read_bytes()).hexdigest(),
        "repository_revision": revision,
        "artifact_root": "artifacts/experiments",
        "tracked_json_artifact_count": len(artifact_blobs),
        "family_literal_artifact_count": literal_file_count,
        "unscoped_literal_artifact_count": unscoped_literal_file_count,
        "recognized_probe_input_value_count_with_repeats": recognized_value_count,
        "unique_prior_probe_input_count": len(all_inputs),
        "unique_prior_probe_inputs_digest": _canonical_digest(sorted(all_inputs)),
        "source_artifacts": entries,
    }
    return {
        "schema": SCHEMA,
        "status": "committed_repository_artifacts_only_resident_history_not_scanned",
        **source_manifest,
        "source_manifest": source_manifest,
        "source_manifest_digest": _canonical_digest(source_manifest),
        "recognized_probe_input_value_count_with_repeats": recognized_value_count,
        "unique_prior_probe_input_count": len(all_inputs),
        "unique_prior_probe_inputs": sorted(all_inputs),
        "unique_prior_probe_inputs_digest": _canonical_digest(sorted(all_inputs)),
        "source_artifacts": entries,
    }


def _write_private(path: Path, document: dict[str, Any]) -> None:
    if path.exists() or path.is_symlink():
        raise ValueError("inventory output must be a new file")
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(document, sort_keys=True, indent=2) + "\n"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    fd = os.open(path, flags, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(payload)
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository-root", type=Path,
        default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, required=True,
        help="new private JSON file outside the repository")
    args = parser.parse_args()
    root = args.repository_root.resolve(strict=True)
    output = args.output.absolute()
    if output == root or root in output.parents:
        raise ValueError("inventory output must remain outside the repository")
    result = collect_inventory(root)
    _write_private(output, result)
    print(json.dumps({key: result[key] for key in (
        "status", "repository_revision", "tracked_json_artifact_count",
        "family_literal_artifact_count", "unscoped_literal_artifact_count",
        "recognized_probe_input_value_count_with_repeats",
        "unique_prior_probe_input_count",
        "source_manifest_digest",
        "unique_prior_probe_inputs_digest")}, sort_keys=True))


if __name__ == "__main__":
    main()
