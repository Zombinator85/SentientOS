"""Capture and verify exact transfer-study implementation bytes before targets.

The precommit is created by the same CPU coordinator that generates the plan.
It binds the source claims, target-generation seed, exposure inventory, and a
private byte-exact implementation archive. It grants no inference authority.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import stat
from typing import Any, Mapping

from work.context_bound_history_v8_source_bundle import (
    MAX_ARCHIVE_BYTES, build_source_archive, manifest_digest,
    verify_source_archive, verify_source_bundle_file,
)


SCHEMA = "sentientos.ordinary_chat_transfer_source_precommit:v1"


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _private_parent(path: Path) -> Path:
    if os.name != "posix" or not hasattr(os, "O_NOFOLLOW"):
        raise ValueError("transfer_source_precommit_requires_posix_custody")
    absolute = Path(os.path.abspath(path))
    if any(parent.is_symlink() for parent in (absolute, *absolute.parents)):
        raise ValueError("transfer_source_precommit_path_symlink")
    try:
        parent = absolute.parent.resolve(strict=True)
        metadata = parent.stat()
    except (OSError, ValueError) as exc:
        raise ValueError("transfer_source_precommit_parent_invalid") from exc
    if (not stat.S_ISDIR(metadata.st_mode)
            or metadata.st_uid != os.getuid()
            or stat.S_IMODE(metadata.st_mode) != 0o700):
        raise ValueError("transfer_source_precommit_parent_not_private")
    if absolute.parent.resolve(strict=True) != parent:
        raise ValueError("transfer_source_precommit_parent_changed")
    return parent


def _write_new_private(path: Path, raw: bytes) -> None:
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def _read_private(path: Path, *, root: Path, maximum: int) -> bytes:
    absolute = Path(os.path.abspath(path))
    if any(parent.is_symlink() for parent in (absolute, *absolute.parents)):
        raise ValueError("transfer_source_precommit_receipt_symlink")
    try:
        resolved = absolute.resolve(strict=True)
        resolved.relative_to(root.resolve(strict=True))
        parent_before = os.stat(resolved.parent, follow_symlinks=False)
    except (OSError, ValueError) as exc:
        raise ValueError("transfer_source_precommit_receipt_outside_custody") from exc
    descriptor = os.open(resolved, os.O_RDONLY | os.O_NOFOLLOW
        | getattr(os, "O_CLOEXEC", 0))
    with os.fdopen(descriptor, "rb") as stream:
        before = os.fstat(stream.fileno())
        raw = stream.read(maximum + 1)
        after = os.fstat(stream.fileno())
    try:
        named = os.stat(resolved, follow_symlinks=False)
        parent_after = os.stat(resolved.parent, follow_symlinks=False)
    except OSError as exc:
        raise ValueError("transfer_source_precommit_receipt_changed") from exc
    if (len(raw) > maximum or not stat.S_ISREG(before.st_mode)
            or before.st_nlink != 1 or stat.S_IMODE(before.st_mode) != 0o600
            or (before.st_dev, before.st_ino, before.st_size,
                before.st_mtime_ns, before.st_ctime_ns)
                != (after.st_dev, after.st_ino, after.st_size,
                    after.st_mtime_ns, after.st_ctime_ns)
            or (after.st_dev, after.st_ino, after.st_size)
                != (named.st_dev, named.st_ino, named.st_size)
            or len(raw) != after.st_size
            or (parent_before.st_dev, parent_before.st_ino)
                != (parent_after.st_dev, parent_after.st_ino)
            or stat.S_IMODE(parent_after.st_mode) != 0o700
            or not stat.S_ISDIR(parent_after.st_mode)):
        raise ValueError("transfer_source_precommit_receipt_changed")
    return raw


def _strict_object(raw: bytes) -> dict[str, Any]:
    def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("transfer_source_precommit_duplicate_key")
            result[key] = value
        return result
    try:
        value = json.loads(raw.decode("utf-8", "strict"),
            object_pairs_hook=unique,
            parse_constant=lambda _value: (_ for _ in ()).throw(
                ValueError("transfer_source_precommit_nonfinite_value")))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("transfer_source_precommit_receipt_invalid") from exc
    if not isinstance(value, dict) or _canonical(value) != raw:
        raise ValueError("transfer_source_precommit_receipt_noncanonical")
    return value


def create_source_precommit(*, repository_root: Path,
        archive_path: Path, receipt_path: Path, seed: int,
        source_support_digest: str, prior_exposure_inputs_digest: str,
        source_model_content_sha256: str) -> dict[str, Any]:
    """Persist and reverify source bytes before the caller creates targets."""
    from work.capture_ordinary_chat_independent_transfer_preflight import (
        CAPTURE_SOURCE_FILES,
    )

    archive_path, receipt_path = Path(archive_path), Path(receipt_path)
    parent = _private_parent(archive_path)
    if (_private_parent(receipt_path) != parent
            or archive_path.name == receipt_path.name
            or archive_path.exists() or receipt_path.exists()
            or archive_path.is_symlink() or receipt_path.is_symlink()
            or type(seed) is not int or not 0 <= seed < 2**128
            or not isinstance(source_support_digest, str)
            or not isinstance(prior_exposure_inputs_digest, str)
            or not isinstance(source_model_content_sha256, str)):
        raise ValueError("transfer_source_precommit_inputs_invalid")
    repository = Path(repository_root).resolve(strict=True)
    archive_raw, files = build_source_archive(repository, CAPTURE_SOURCE_FILES)
    expected_hashes = {row["path"]: row["sha256"] for row in files}
    descriptor = {
        "schema_version": "sentientos.context_bound_history_v8_source_bundle:v1",
        "archive_path": str(archive_path.resolve(strict=False)),
        "archive_sha256": hashlib.sha256(archive_raw).hexdigest(),
        "archive_size_bytes": len(archive_raw),
        "files": files,
        "manifest_digest": manifest_digest(files),
    }
    verify_source_archive(archive_raw, descriptor=descriptor,
        expected_hashes=expected_hashes)
    if len(archive_raw) > MAX_ARCHIVE_BYTES:
        raise ValueError("transfer_source_precommit_archive_too_large")

    _write_new_private(archive_path, archive_raw)
    body = {
        "schema_version": SCHEMA,
        "status": "implementation_bytes_verified_before_target_generation",
        "seed_commitment": _digest({"seed": seed}),
        "source_support_digest": source_support_digest,
        "prior_exposure_inputs_digest": prior_exposure_inputs_digest,
        "source_model_content_sha256": source_model_content_sha256,
        "implementation_source_bundle": descriptor,
        "target_generation_started": False,
        "scoring_key_generated": False,
        "inference_performed": False,
        "learning_established": False,
        "authority": False,
    }
    receipt = {**body, "precommit_digest": _digest(body)}
    raw_receipt = _canonical(receipt)
    _write_new_private(receipt_path, raw_receipt)
    verify_source_precommit_file(path=receipt_path,
        archive_path=archive_path, repository_root=repository,
        expected_source_support_digest=source_support_digest,
        expected_prior_exposure_inputs_digest=prior_exposure_inputs_digest,
        expected_seed_commitment=_digest({"seed": seed}),
        expected_source_model_content_sha256=source_model_content_sha256,
        expected_receipt_digest=receipt["precommit_digest"])
    return {
        "receipt_path": str(receipt_path.resolve(strict=True)),
        "receipt_file_sha256": hashlib.sha256(raw_receipt).hexdigest(),
        "receipt_digest": receipt["precommit_digest"],
        "implementation_source_bundle": descriptor,
        "source_support_digest": source_support_digest,
    }


def verify_source_precommit_file(*, path: Path, archive_path: Path,
        repository_root: Path, expected_source_support_digest: str,
        expected_prior_exposure_inputs_digest: str,
        expected_seed_commitment: str,
        expected_source_model_content_sha256: str,
        expected_receipt_digest: str) -> dict[str, Any]:
    """Reverify receipt, archive, roster, and present implementation bytes."""
    from work.capture_ordinary_chat_independent_transfer_preflight import (
        CAPTURE_SOURCE_FILES,
    )

    path, archive_path = Path(path), Path(archive_path)
    parent = _private_parent(path)
    if (_private_parent(archive_path) != parent
            or path.parent.resolve(strict=True) != archive_path.parent.resolve(strict=True)):
        raise ValueError("transfer_source_precommit_artifact_parent_mismatch")
    raw = _read_private(path, root=parent, maximum=1_000_000)
    receipt = _strict_object(raw)
    body = {key: value for key, value in receipt.items()
        if key != "precommit_digest"}
    descriptor = receipt.get("implementation_source_bundle")
    if (set(receipt) != {
            "schema_version", "status", "seed_commitment",
            "source_support_digest", "prior_exposure_inputs_digest",
            "source_model_content_sha256", "implementation_source_bundle",
            "target_generation_started", "scoring_key_generated",
            "inference_performed", "learning_established", "authority",
            "precommit_digest"}
            or receipt.get("schema_version") != SCHEMA
            or receipt.get("status") !=
                "implementation_bytes_verified_before_target_generation"
            or receipt.get("target_generation_started") is not False
            or receipt.get("scoring_key_generated") is not False
            or receipt.get("inference_performed") is not False
            or receipt.get("learning_established") is not False
            or receipt.get("authority") is not False
            or receipt.get("source_support_digest") != expected_source_support_digest
            or receipt.get("prior_exposure_inputs_digest")
                != expected_prior_exposure_inputs_digest
            or receipt.get("seed_commitment") != expected_seed_commitment
            or receipt.get("source_model_content_sha256")
                != expected_source_model_content_sha256
            or receipt.get("precommit_digest") != _digest(body)
            or receipt.get("precommit_digest") != expected_receipt_digest
            or not isinstance(descriptor, Mapping)
            or descriptor.get("archive_path")
                != str(archive_path.resolve(strict=True))):
        raise ValueError("transfer_source_precommit_receipt_binding_invalid")
    expected_hashes = {row["path"]: row["sha256"]
        for row in descriptor.get("files", []) if isinstance(row, Mapping)}
    verify_source_bundle_file(path=archive_path, descriptor=descriptor,
        expected_hashes=expected_hashes, custody_root=parent,
        expected_parent=parent)

    repository = Path(repository_root).resolve(strict=True)
    current_hashes = {name: hashlib.sha256(
        (repository / name).read_bytes()).hexdigest()
        for name in CAPTURE_SOURCE_FILES}
    if current_hashes != expected_hashes:
        raise ValueError("transfer_source_precommit_current_source_mismatch")
    return receipt


def verify_plan_source_precommit(*, plan: Mapping[str, Any],
        repository_root: Path) -> dict[str, Any]:
    """Verify a v3 plan's persisted pre-target source receipt and code bytes."""
    from work.build_ordinary_chat_independent_transfer_plan import (
        _canonical_digest, _validate_source_supports,
    )

    binding = plan.get("source_precommit")
    tasks = plan.get("tasks")
    if (not isinstance(binding, Mapping) or not isinstance(tasks, list)
            or plan.get("schema") !=
                "sentientos.ordinary_chat_independent_transfer_plan_draft:v3"
            or plan.get("source_precommit_verified_before_target_generation")
                is not True):
        raise ValueError("transfer_source_precommit_plan_binding_invalid")
    source_supports = []
    for task in tasks:
        record_binding = task.get("support_record_binding")
        examples = task.get("support_examples")
        if not isinstance(record_binding, Mapping) or not isinstance(examples, list):
            raise ValueError("transfer_source_precommit_plan_support_invalid")
        source_supports.append({**dict(record_binding), "examples": examples})
    normalized = _validate_source_supports(source_supports)
    support_digest = _canonical_digest(normalized)
    model_content_digests = {row.get("source_model_content_sha256")
        for row in normalized}
    if len(model_content_digests) != 1:
        raise ValueError("transfer_source_precommit_plan_model_identity_invalid")
    archive = binding.get("implementation_source_bundle")
    receipt_path = binding.get("receipt_path")
    archive_path = (archive.get("archive_path")
        if isinstance(archive, Mapping) else None)
    receipt_file_sha256 = binding.get("receipt_file_sha256")
    if (not isinstance(receipt_path, str) or not isinstance(archive_path, str)
            or not isinstance(receipt_file_sha256, str)
            or len(receipt_file_sha256) != 64
            or any(char not in "0123456789abcdef" for char in receipt_file_sha256)):
        raise ValueError("transfer_source_precommit_plan_paths_invalid")
    if binding.get("source_support_digest") != support_digest:
        raise ValueError("transfer_source_precommit_plan_support_digest_mismatch")
    receipt_raw = _read_private(Path(receipt_path),
        root=Path(receipt_path).parent, maximum=1_000_000)
    if hashlib.sha256(receipt_raw).hexdigest() != receipt_file_sha256:
        raise ValueError("transfer_source_precommit_plan_receipt_file_mismatch")
    receipt = verify_source_precommit_file(
        path=Path(receipt_path), archive_path=Path(archive_path),
        repository_root=Path(repository_root),
        expected_source_support_digest=support_digest,
        expected_prior_exposure_inputs_digest=plan.get(
            "prior_exposure_inputs_digest"),
        expected_seed_commitment=plan.get("trial_order_seed_commitment"),
        expected_source_model_content_sha256=next(iter(model_content_digests)),
        expected_receipt_digest=binding.get("receipt_digest"))
    if receipt.get("implementation_source_bundle") != dict(archive):
        raise ValueError("transfer_source_precommit_plan_archive_mismatch")
    return receipt
