from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest

from work.context_bound_history_v8_source_bundle import (
    SCHEMA,
    build_source_archive,
    manifest_digest,
    verify_source_archive,
    verify_source_bundle_file,
)


pytestmark = pytest.mark.no_legacy_skip


@pytest.mark.skipif(os.name != "posix" or not hasattr(os, "O_NOFOLLOW"),
    reason="source bundle custody requires POSIX no-follow opens")
def test_source_archive_binds_exact_roster_and_bytes(tmp_path: Path) -> None:
    repository = tmp_path / "repository"
    (repository / "work").mkdir(parents=True)
    source_path = repository / "work" / "example.py"
    source_bytes = b"VALUE = 41 + 1\n"
    source_path.write_bytes(source_bytes)

    archive, files = build_source_archive(repository,
        ["work/example.py"])
    expected = {"work/example.py": hashlib.sha256(source_bytes).hexdigest()}
    descriptor = {
        "schema_version": SCHEMA,
        "archive_path": str(tmp_path / "unused.zip"),
        "archive_sha256": hashlib.sha256(archive).hexdigest(),
        "archive_size_bytes": len(archive),
        "files": files,
        "manifest_digest": manifest_digest(files),
    }

    verify_source_archive(archive, descriptor=descriptor,
        expected_hashes=expected)
    with pytest.raises(ValueError, match="manifest_roster_mismatch"):
        verify_source_archive(archive, descriptor=descriptor,
            expected_hashes={"work/other.py": expected["work/example.py"]})


@pytest.mark.skipif(os.name != "posix" or not hasattr(os, "O_NOFOLLOW"),
    reason="source bundle custody requires POSIX no-follow opens")
def test_source_bundle_survives_source_removal_and_rejects_tampering(
        tmp_path: Path) -> None:
    repository = tmp_path / "repository"
    (repository / "work").mkdir(parents=True)
    source_path = repository / "work" / "example.py"
    source_bytes = b"VALUE = 42\n"
    source_path.write_bytes(source_bytes)
    archive, files = build_source_archive(repository,
        ["work/example.py"])
    expected = {"work/example.py": hashlib.sha256(source_bytes).hexdigest()}

    custody = tmp_path / "custody"
    bundle_directory = custody / "cohort"
    bundle_directory.mkdir(parents=True, mode=0o700)
    bundle_path = bundle_directory / "precommit.source.zip"
    bundle_path.write_bytes(archive)
    bundle_path.chmod(0o600)
    descriptor = {
        "schema_version": SCHEMA,
        "archive_path": str(bundle_path),
        "archive_sha256": hashlib.sha256(archive).hexdigest(),
        "archive_size_bytes": len(archive),
        "files": files,
        "manifest_digest": manifest_digest(files),
    }
    source_path.unlink()
    source_path.parent.rmdir()
    repository.rmdir()
    verify_source_bundle_file(path=bundle_path, descriptor=descriptor,
        expected_hashes=expected, custody_root=custody,
        expected_parent=bundle_directory)

    bundle_path.chmod(0o600)
    bundle_path.write_bytes(archive + b"tamper")
    bundle_path.chmod(0o600)
    with pytest.raises(ValueError, match="archive_binding_invalid"):
        verify_source_bundle_file(path=bundle_path, descriptor=descriptor,
            expected_hashes=expected, custody_root=custody,
            expected_parent=bundle_directory)
