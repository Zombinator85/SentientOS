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
import re
import shutil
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


def _git_prefix(repository_root: Path) -> list[str]:
    """Use native Git when WSL cannot parse a Windows worktree gitfile."""
    gitfile = repository_root / ".git"
    if os.name != "nt" and gitfile.is_file():
        try:
            pointer = gitfile.read_text(encoding="utf-8").strip()
        except (OSError, UnicodeError):
            pointer = ""
        target = pointer.removeprefix("gitdir: ").replace("\\", "/")
        if re.match(r"^[A-Za-z]:/", target):
            git_executable = shutil.which("git.exe")
            if git_executable is None:
                raise ValueError("windows_worktree_requires_native_git")
            converted = subprocess.run(["wslpath", "-w", str(repository_root)],
                check=True, capture_output=True, text=True, encoding="utf-8",
                errors="strict", timeout=10)
            return [git_executable, "-C", converted.stdout.strip()]
    return ["git", "-C", str(repository_root)]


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


def collect_inventory(repository_root: Path) -> dict[str, Any]:
    root = repository_root.resolve(strict=True)
    git = _git_prefix(root)
    completed = subprocess.run([*git, "ls-files", "-z", "--",
        "artifacts/experiments"], check=True, capture_output=True)
    tracked = [root / Path(name.decode("utf-8"))
        for name in completed.stdout.split(b"\0") if name]
    artifact_paths = sorted(path for path in tracked
        if path.suffix.lower() == ".json" and path.is_file())
    entries: list[dict[str, Any]] = []
    all_inputs: set[int] = set()
    literal_file_count = 0
    unscoped_literal_file_count = 0
    recognized_value_count = 0

    for path in artifact_paths:
        raw = path.read_bytes()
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
            "artifact": path.relative_to(root).as_posix(),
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
        "repository_revision": subprocess.run([*git, "rev-parse", "HEAD"],
            check=True, capture_output=True, text=True).stdout.strip(),
        "artifact_root": "artifacts/experiments",
        "tracked_json_artifact_count": len(artifact_paths),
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
