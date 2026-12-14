"""Immutable publication and admission for resident strategy preflight pairs.

This is preparation tooling only. It verifies that a CPU preflight report and
its verifier output describe the same bytes and source-bound protocol; it does
not establish inference, learning, or authority.
"""
from __future__ import annotations

import hashlib
import json
import os
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from sentientos.private_file_custody import (
    PrivateFileCustodyError,
    publish_immutable_bytes,
)


class StrategyPreflightPairError(ValueError):
    """A preflight artifact could not be published or admitted."""


@contextmanager
def reserve_fresh_private_destination(path: Path) -> Iterator[None]:
    """Reserve one output name before expensive capture work begins.

    The reservation is a sibling marker created exclusively. Publication still
    goes through ``publish_fresh_private_bytes``, which independently rejects
    any output-path collision at commit time.
    """
    if not isinstance(path, Path):
        raise StrategyPreflightPairError("preflight_publication_input_invalid")
    path.parent.mkdir(parents=True, exist_ok=True)
    marker = path.with_name("." + path.name + ".capture-reservation")
    if path.exists() or path.is_symlink():
        raise StrategyPreflightPairError("preflight_output_path_already_exists")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(marker, flags, 0o600)
    except FileExistsError as exc:
        raise StrategyPreflightPairError(
            "preflight_output_destination_reserved") from exc
    marker_identity = os.fstat(descriptor)
    try:
        if path.exists() or path.is_symlink():
            raise StrategyPreflightPairError(
                "preflight_output_path_already_exists")
        yield
    finally:
        os.close(descriptor)
        try:
            current = marker.stat(follow_symlinks=False)
        except FileNotFoundError:
            current = None
        if (current is not None and current.st_dev == marker_identity.st_dev
                and current.st_ino == marker_identity.st_ino):
            marker.unlink()


def publish_fresh_private_bytes(path: Path, data: bytes, *,
        max_bytes: int) -> str:
    """Create a report once, refusing collisions and preserving existing bytes.

    POSIX/WSL uses SentientOS's immutable private-file publisher. Windows keeps
    its filesystem boundary and uses exclusive file creation.
    """
    if not isinstance(path, Path) or not isinstance(data, bytes):
        raise StrategyPreflightPairError("preflight_publication_input_invalid")
    if (type(max_bytes) is not int or max_bytes < 1
            or len(data) > max_bytes):
        raise StrategyPreflightPairError("preflight_output_size_invalid")
    if path.exists() or path.is_symlink():
        raise StrategyPreflightPairError("preflight_output_path_already_exists")

    if os.name == "posix":
        try:
            created = publish_immutable_bytes(path, data, max_bytes=max_bytes,
                collision_code="preflight_output_content_conflict")
        except PrivateFileCustodyError as exc:
            raise StrategyPreflightPairError(str(exc)) from exc
        if not created:
            raise StrategyPreflightPairError(
                "preflight_output_path_already_exists")
    elif os.name == "nt":
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with path.open("xb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
        except FileExistsError as exc:
            raise StrategyPreflightPairError(
                "preflight_output_path_already_exists") from exc
    else:
        raise StrategyPreflightPairError("preflight_publication_unsupported")
    return hashlib.sha256(data).hexdigest()


def _strict_json_object(raw: bytes) -> dict[str, Any]:
    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise StrategyPreflightPairError(
                    "preflight_pair_duplicate_json_key")
            result[key] = value
        return result

    try:
        value = json.loads(raw.decode("utf-8"),
            object_pairs_hook=unique_object,
            parse_constant=lambda item: (_ for _ in ()).throw(
                StrategyPreflightPairError("preflight_pair_json_constant")))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise StrategyPreflightPairError("preflight_pair_json_invalid") from exc
    if not isinstance(value, dict):
        raise StrategyPreflightPairError("preflight_pair_object_required")
    return value


def verify_report_receipt_pair(report_raw: bytes,
        verification_raw: bytes) -> dict[str, Any]:
    """Admit only a verifier receipt bound to these exact report bytes."""
    report = _strict_json_object(report_raw)
    verification = _strict_json_object(verification_raw)
    strategy = report.get("strategy_pair_protocol")
    if (not isinstance(strategy, dict)
            or strategy.get("exact_pair_verified") is not True
            or report.get("model_invoked") is not False
            or report.get("model_loaded") is not False
            or report.get("authority") is not False
            or report.get("learning_established") is not False):
        raise StrategyPreflightPairError("preflight_report_posture_invalid")
    if verification.get("preflight_report_digest") != (
            "sha256:" + hashlib.sha256(report_raw).hexdigest()):
        raise StrategyPreflightPairError(
            "preflight_verification_report_digest_mismatch")
    bindings = (
        ("task_digest", report.get("task_digest")),
        ("protocol_digest", report.get("protocol_digest")),
        ("private_task_plan_digest", report.get("private_task_plan_digest")),
        ("source_receipt_id", report.get("source_receipt_id")),
        ("source_receipt_digest", report.get("source_receipt_digest")),
        ("source_model_identity_digest",
            report.get("source_model_identity_digest")),
    )
    if any(not isinstance(expected, str) or not expected
            for _, expected in bindings):
        raise StrategyPreflightPairError("preflight_report_binding_invalid")
    if any(verification.get(key) != expected for key, expected in bindings):
        raise StrategyPreflightPairError(
            "preflight_verification_binding_mismatch")
    if any(verification.get(key) is not True for key in (
            "private_task_plan_reloaded", "selected_history_records_verified",
            "source_receipt_verified", "source_identity_migration_verified",
            "strategy_protocol_reloaded")):
        raise StrategyPreflightPairError("preflight_verification_incomplete")
    if any(verification.get(key) is not False for key in (
            "model_invoked", "model_loaded", "authority", "learning_established")):
        raise StrategyPreflightPairError("preflight_verification_posture_invalid")
    return {
        "schema_version": (
            "sentientos.resident_strategy_preflight_pair_admission:v1"),
        "status": "verified_exact_report_receipt_pair",
        "preflight_report_sha256": hashlib.sha256(report_raw).hexdigest(),
        "verification_file_sha256": hashlib.sha256(
            verification_raw).hexdigest(),
        "task_digest": report["task_digest"],
        "protocol_digest": report["protocol_digest"],
        "private_task_plan_digest": report["private_task_plan_digest"],
        "source_receipt_id": report["source_receipt_id"],
        "source_receipt_digest": report["source_receipt_digest"],
        "source_model_identity_digest": report["source_model_identity_digest"],
        "inference_performed": False,
        "learning_established": False,
        "authority": False,
    }

