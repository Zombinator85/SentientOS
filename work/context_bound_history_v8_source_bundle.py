"""Create and verify private, byte-exact source bundles for V8 cohorts."""
from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import stat
from typing import Any, Mapping, Sequence
import zipfile
import zlib


SCHEMA = "sentientos.context_bound_history_v8_source_bundle:v1"
MAX_ARCHIVE_BYTES = 16_000_000
MAX_SOURCE_BYTES = 12_000_000
MAX_MEMBER_BYTES = 4_000_000


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _valid_relative_path(value: Any) -> bool:
    if not isinstance(value, str) or not value or "\\" in value:
        return False
    path = PurePosixPath(value)
    return (not path.is_absolute() and str(path) == value
        and all(part not in {"", ".", ".."} for part in path.parts))


def build_source_archive(repository: Path,
        relative_paths: Sequence[str]) -> tuple[bytes, list[dict[str, Any]]]:
    """Read each pinned file once and return its deterministic ZIP snapshot."""
    if not hasattr(os, "O_NOFOLLOW"):
        raise ValueError("v8_source_bundle_nofollow_unsupported")
    repository = Path(os.path.abspath(repository)).resolve(strict=True)
    if (not repository.is_dir() or not relative_paths
            or len(set(relative_paths)) != len(relative_paths)
            or any(not _valid_relative_path(item) for item in relative_paths)):
        raise ValueError("v8_source_bundle_roster_invalid")

    files: dict[str, bytes] = {}
    manifest: list[dict[str, Any]] = []
    total_size = 0
    for relative in relative_paths:
        source = repository.joinpath(*PurePosixPath(relative).parts)
        if any(parent.is_symlink() for parent in (source, *source.parents)
                if parent != repository.parent):
            raise ValueError("v8_source_bundle_source_symlink")
        try:
            resolved = source.resolve(strict=True)
            resolved.relative_to(repository)
        except (OSError, ValueError) as exc:
            raise ValueError("v8_source_bundle_source_outside_repository") from exc
        metadata = resolved.lstat()
        if not stat.S_ISREG(metadata.st_mode):
            raise ValueError("v8_source_bundle_source_not_regular")
        descriptor = os.open(resolved, os.O_RDONLY | os.O_NOFOLLOW
            | getattr(os, "O_CLOEXEC", 0))
        with os.fdopen(descriptor, "rb") as stream:
            opened = os.fstat(stream.fileno())
            if ((opened.st_dev, opened.st_ino)
                    != (metadata.st_dev, metadata.st_ino)
                    or not stat.S_ISREG(opened.st_mode)
                    or opened.st_size != metadata.st_size):
                raise ValueError("v8_source_bundle_source_identity_changed")
            raw = stream.read(MAX_MEMBER_BYTES + 1)
            after = os.fstat(stream.fileno())
        path_after = resolved.lstat()
        total_size += len(raw)
        if len(raw) > MAX_MEMBER_BYTES or total_size > MAX_SOURCE_BYTES:
            raise ValueError("v8_source_bundle_source_size_limit")
        if ((after.st_dev, after.st_ino) != (metadata.st_dev, metadata.st_ino)
                or after.st_size != metadata.st_size
                or (path_after.st_dev, path_after.st_ino)
                    != (metadata.st_dev, metadata.st_ino)
                or len(raw) != metadata.st_size
                or source.resolve(strict=True) != resolved):
            raise ValueError("v8_source_bundle_source_identity_changed")
        files[relative] = raw
        manifest.append({"path": relative,
            "size_bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest()})

    output = io.BytesIO()
    with zipfile.ZipFile(output, mode="w",
            compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for row in manifest:
            info = zipfile.ZipInfo(row["path"], date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o600) << 16
            archive.writestr(info, files[row["path"]],
                compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    raw_archive = output.getvalue()
    if len(raw_archive) > MAX_ARCHIVE_BYTES:
        raise ValueError("v8_source_bundle_archive_size_limit")
    return raw_archive, manifest


def manifest_digest(files: Sequence[Mapping[str, Any]]) -> str:
    body = {"schema_version": SCHEMA, "files": list(files)}
    return hashlib.sha256(_canonical(body)).hexdigest()


def verify_source_archive(raw_archive: bytes, *,
        descriptor: Mapping[str, Any],
        expected_hashes: Mapping[str, str]) -> None:
    """Check archive bytes, exact member roster, sizes, and every source hash."""
    if (not isinstance(raw_archive, bytes)
            or len(raw_archive) > MAX_ARCHIVE_BYTES
            or descriptor.get("schema_version") != SCHEMA
            or descriptor.get("archive_size_bytes") != len(raw_archive)
            or descriptor.get("archive_sha256")
                != hashlib.sha256(raw_archive).hexdigest()):
        raise ValueError("v8_source_bundle_archive_binding_invalid")
    files = descriptor.get("files")
    if (not isinstance(files, list)
            or not files
            or len(files) > 256
            or len(files) != len(expected_hashes)
            or descriptor.get("manifest_digest") != manifest_digest(files)):
        raise ValueError("v8_source_bundle_manifest_invalid")
    paths: list[str] = []
    total_size = 0
    for row in files:
        if (not isinstance(row, dict)
                or not _valid_relative_path(row.get("path"))
                or type(row.get("size_bytes")) is not int
                or row["size_bytes"] < 0
                or row["size_bytes"] > MAX_MEMBER_BYTES
                or not isinstance(row.get("sha256"), str)
                or len(row["sha256"]) != 64
                or any(char not in "0123456789abcdef" for char in row["sha256"])):
            raise ValueError("v8_source_bundle_manifest_row_invalid")
        paths.append(row["path"])
        total_size += row["size_bytes"]
    if (len(paths) != len(set(paths)) or total_size > MAX_SOURCE_BYTES
            or set(paths) != set(expected_hashes)
            or any(expected_hashes.get(row["path"]) != row["sha256"]
                for row in files)):
        raise ValueError("v8_source_bundle_manifest_roster_mismatch")

    try:
        with zipfile.ZipFile(io.BytesIO(raw_archive), mode="r") as archive:
            infos = archive.infolist()
            if ([item.filename for item in infos] != paths
                    or len(infos) != len(paths)):
                raise ValueError("v8_source_bundle_archive_roster_mismatch")
            for info, row in zip(infos, files, strict=True):
                mode = info.external_attr >> 16
                if ((mode & 0o170000) != stat.S_IFREG
                        or info.file_size != row["size_bytes"]
                        or info.file_size > MAX_MEMBER_BYTES
                        or info.flag_bits & 0x1):
                    raise ValueError("v8_source_bundle_archive_member_invalid")
                content = archive.read(info)
                if (len(content) != row["size_bytes"]
                        or hashlib.sha256(content).hexdigest() != row["sha256"]):
                    raise ValueError("v8_source_bundle_archive_content_mismatch")
    except (OSError, RuntimeError, zipfile.BadZipFile, EOFError,
            zlib.error) as exc:
        raise ValueError("v8_source_bundle_archive_unreadable") from exc


def verify_source_bundle_file(*, path: Path,
        descriptor: Mapping[str, Any], expected_hashes: Mapping[str, str],
        custody_root: Path, expected_parent: Path) -> None:
    """Read a private bundle file without following symlinks or leaving custody."""
    if not hasattr(os, "O_NOFOLLOW"):
        raise ValueError("v8_source_bundle_nofollow_unsupported")
    absolute = Path(os.path.abspath(path))
    if any(parent.is_symlink() for parent in (absolute, *absolute.parents)):
        raise ValueError("v8_source_bundle_file_symlink")
    try:
        resolved = absolute.resolve(strict=True)
        resolved.relative_to(Path(custody_root).resolve(strict=True))
        expected_parent_resolved = Path(expected_parent).resolve(strict=True)
    except (OSError, ValueError) as exc:
        raise ValueError("v8_source_bundle_file_outside_custody") from exc
    if resolved.parent != expected_parent_resolved:
        raise ValueError("v8_source_bundle_file_parent_mismatch")
    metadata = resolved.lstat()
    if (not stat.S_ISREG(metadata.st_mode)
            or stat.S_IMODE(metadata.st_mode) & 0o077
            or stat.S_IMODE(resolved.parent.stat().st_mode) & 0o077
            or metadata.st_size > MAX_ARCHIVE_BYTES):
        raise ValueError("v8_source_bundle_file_not_private")
    descriptor_fd = os.open(resolved, os.O_RDONLY
        | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0))
    with os.fdopen(descriptor_fd, "rb") as stream:
        opened = os.fstat(stream.fileno())
        if ((opened.st_dev, opened.st_ino) != (metadata.st_dev, metadata.st_ino)
                or not stat.S_ISREG(opened.st_mode)
                or stat.S_IMODE(opened.st_mode) & 0o077
                or opened.st_size != metadata.st_size):
            raise ValueError("v8_source_bundle_file_identity_changed")
        raw = stream.read(MAX_ARCHIVE_BYTES + 1)
        after = os.fstat(stream.fileno())
    path_after = resolved.lstat()
    if ((after.st_dev, after.st_ino) != (metadata.st_dev, metadata.st_ino)
            or after.st_size != metadata.st_size
            or stat.S_IMODE(after.st_mode) & 0o077
            or (path_after.st_dev, path_after.st_ino)
                != (metadata.st_dev, metadata.st_ino)
            or stat.S_IMODE(path_after.st_mode) & 0o077
            or len(raw) != metadata.st_size
            or str(resolved) != descriptor.get("archive_path")):
        raise ValueError("v8_source_bundle_file_identity_changed")
    verify_source_archive(raw, descriptor=descriptor,
        expected_hashes=expected_hashes)
