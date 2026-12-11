"""Combine public and private v8 exposure inventories without answer material.

The JSONL ledger scan is intentionally fail-closed: any v8 family marker in a
JSONL file requires a dedicated scoped parser before this collector can certify
coverage. The output bundle contains probe inputs and must remain owner-private.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
from typing import Any

FAMILY = "rootless_integer_affine_transfer_novel_range_v8"
FAMILY_BYTES = FAMILY.encode("ascii")
SCHEMA = "sentientos.ordinary_chat_prior_probe_exposure_complete_manifest:v1"
BUNDLE_SCHEMA = "sentientos.ordinary_chat_prior_probe_exposure_bundle:v1"
SOURCE_CLASSES = [
    "committed_repository_artifacts",
    "private_v8_source_and_target_plans",
    "private_affine_transfer_plan_variants",
    "private_jsonl_ledgers",
]
MAX_FILE_BYTES = 8_000_000
MAX_TOTAL_BYTES = 1_073_741_824
MAX_FILE_COUNT = 100_000


def _digest(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=True, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _private_digest(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _read_json(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 16_000_000:
        raise ValueError("exposure_bundle_input_invalid")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("exposure_bundle_json_invalid")
    return value


def _private_root(path: Path) -> Path:
    resolved = path.resolve(strict=True)
    if path.is_symlink() or not resolved.is_dir() or path.absolute() != resolved:
        raise ValueError("exposure_bundle_private_root_invalid")
    current = resolved
    while current != current.parent:
        if not current.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
            return resolved
        current = current.parent
    raise ValueError("exposure_bundle_private_root_not_owner_only")


def _verify_published(document: dict[str, Any]) -> tuple[dict[str, Any], set[int]]:
    manifest = document.get("source_manifest")
    if (document.get("schema") !=
            "sentientos.ordinary_chat_prior_probe_exposure_source_manifest:v1"
            or document.get("task_family_id") != FAMILY
            or document.get("status") !=
                "committed_repository_artifacts_only_resident_history_not_scanned"
            or not isinstance(manifest, dict)
            or document.get("source_manifest_digest") != _digest(manifest)
            or manifest.get("schema") !=
                "sentientos.ordinary_chat_prior_probe_exposure_source_manifest:v1"
            or manifest.get("task_family_id") != FAMILY
            or manifest.get("unscoped_literal_artifact_count") != 0
            or not isinstance(manifest.get("repository_revision"), str)
            or len(manifest["repository_revision"]) != 40
            or any(c not in "0123456789abcdef" for c in manifest["repository_revision"])):
        raise ValueError("published_exposure_manifest_invalid")
    values = document.get("unique_prior_probe_inputs")
    if (not isinstance(values, list)
            or any(type(value) is not int or not 0 <= value <= 1_000_000
                for value in values)
            or values != sorted(set(values))
            or document.get("unique_prior_probe_input_count") != len(values)
            or document.get("unique_prior_probe_inputs_digest") != _digest(values)
            or manifest.get("unique_prior_probe_inputs_digest") != _digest(values)
            or manifest.get("unique_prior_probe_input_count") != len(values)):
        raise ValueError("published_exposure_inputs_invalid")
    return manifest, set(values)


def _verify_private(document: dict[str, Any]) -> set[int]:
    body = {key: value for key, value in document.items() if key != "inventory_digest"}
    values = document.get("private_probe_inputs")
    if (document.get("schema") !=
            "sentientos.ordinary_chat_private_probe_exposure_inventory:v1"
            or document.get("task_family_id") != FAMILY
            or document.get("status") !=
                "verified_private_v8_and_related_affine_inputs_collected"
            or document.get("inventory_digest") != _private_digest(body)
            or document.get("answers_or_answer_keys_included") is not False
            or document.get("model_inference_performed") is not False
            or document.get("authority") is not False
            or document.get("unscoped_family_probe_artifact_count") != 0
            or not isinstance(values, list)
            or any(type(value) is not int or not 0 <= value <= 1_000_000
                for value in values)
            or values != sorted(set(values))
            or document.get("private_probe_input_count") != len(values)
            or document.get("private_probe_inputs_digest") != _digest(values)):
        raise ValueError("private_exposure_inventory_invalid")
    return set(values)


def _scan_jsonl(root: Path) -> tuple[int, int, str]:
    root = root.resolve(strict=True)
    if not root.is_dir() or root.is_symlink():
        raise ValueError("jsonl_archive_root_invalid")
    paths: list[Path] = []
    for current, dirs, files in os.walk(root, followlinks=False):
        current_path = Path(current)
        if current_path.is_symlink() or any((current_path / name).is_symlink()
                for name in dirs):
            raise ValueError("jsonl_archive_symlink_invalid")
        dirs[:] = sorted(dirs)
        paths.extend(current_path / name for name in files
            if name.lower().endswith(".jsonl"))
        if len(paths) > MAX_FILE_COUNT:
            raise ValueError("jsonl_archive_file_limit_exceeded")
    paths.sort(key=lambda path: path.relative_to(root).as_posix())
    entries: list[str] = []
    total_bytes = 0
    for path in paths:
        if path.is_symlink() or not path.is_file():
            raise ValueError("jsonl_archive_file_invalid")
        size = path.stat().st_size
        if size > MAX_FILE_BYTES:
            raise ValueError("jsonl_archive_file_size_limit_exceeded")
        total_bytes += size
        if total_bytes > MAX_TOTAL_BYTES:
            raise ValueError("jsonl_archive_total_size_limit_exceeded")
        digest = hashlib.sha256()
        marker_found = False
        overlap = b""
        with path.open("rb") as stream:
            while True:
                chunk = stream.read(1024 * 1024)
                if not chunk:
                    break
                searchable = overlap + chunk
                marker_found |= FAMILY_BYTES in searchable
                overlap = searchable[-(len(FAMILY_BYTES) - 1):]
                digest.update(chunk)
        if marker_found:
            raise ValueError("jsonl_family_marker_requires_scoped_parser")
        relative = path.relative_to(root).as_posix()
        entries.append(relative + "\t" + digest.hexdigest())
    manifest_raw = ("\n".join(entries) + ("\n" if entries else "")).encode("utf-8")
    return len(paths), total_bytes, "sha256:" + hashlib.sha256(manifest_raw).hexdigest()


def collect(*, published_path: Path, private_path: Path, archive_root: Path
        ) -> dict[str, Any]:
    published_manifest, published_values = _verify_published(
        _read_json(published_path))
    private_document = _read_json(private_path)
    private_values = _verify_private(private_document)
    file_count, total_bytes, jsonl_digest = _scan_jsonl(archive_root)
    values = sorted(published_values | private_values)
    manifest = {
        "schema": SCHEMA,
        "task_family_id": FAMILY,
        "coverage_status": "complete_all_registered_sources",
        "covered_source_classes": SOURCE_CLASSES,
        "repository_revision": published_manifest["repository_revision"],
        "published_source_manifest_digest": _digest(published_manifest),
        "private_inventory_digest": private_document["inventory_digest"],
        "jsonl_inventory_digest": jsonl_digest,
        "unscoped_probe_artifact_count": 0,
        "unique_prior_probe_input_count": len(values),
        "unique_prior_probe_inputs_digest": _digest(values),
        "answer_keys_included": False,
        "inference_performed": False,
    }
    return {
        "schema": BUNDLE_SCHEMA,
        "task_family_id": FAMILY,
        "complete_manifest": manifest,
        "complete_manifest_digest": _digest(manifest),
        "prior_exposure_inputs": values,
        "prior_exposure_inputs_digest": _digest(values),
        "jsonl_audit": {
            "file_count": file_count,
            "total_bytes": total_bytes,
            "family_marker_match_count": 0,
            "path_and_file_sha256_manifest_digest": jsonl_digest,
        },
        "answer_keys_included": False,
        "inference_performed": False,
        "authority": False,
    }


def _write_private(path: Path, document: dict[str, Any]) -> None:
    parent = _private_root(path.parent)
    if path.exists() or path.is_symlink():
        raise ValueError("exposure_bundle_output_must_be_new")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write((json.dumps(document, ensure_ascii=False,
                sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8"))
            stream.flush()
            os.fsync(stream.fileno())
        directory_fd = os.open(parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
            | getattr(os, "O_NOFOLLOW", 0))
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--published-inventory", type=Path, required=True)
    parser.add_argument("--private-inventory", type=Path, required=True)
    parser.add_argument("--archive-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if os.name == "nt":
        parser.error("private exposure bundles require POSIX custody; run under WSL")
    bundle = collect(published_path=args.published_inventory,
        private_path=args.private_inventory, archive_root=args.archive_root)
    _write_private(args.output, bundle)
    print(json.dumps({
        "schema": bundle["schema"],
        "prior_exposure_input_count": len(bundle["prior_exposure_inputs"]),
        "prior_exposure_inputs_digest": bundle["prior_exposure_inputs_digest"],
        "jsonl_file_count": bundle["jsonl_audit"]["file_count"],
        "jsonl_total_bytes": bundle["jsonl_audit"]["total_bytes"],
        "jsonl_manifest_digest": bundle["jsonl_audit"][
            "path_and_file_sha256_manifest_digest"],
        "bundle_written": True,
        "answer_keys_included": False,
        "inference_performed": False,
        "authority": False,
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
