"""Append-only experimental archive for independently qualified procedures.

The archive is a serializable workbench artifact, not resident cognition or
ordinary memory. Every load rechecks procedure qualification and its disclosed
source-acquisition feedback ledger through external evidence verifiers.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from work.bounded_executable_procedure_composition import (
    verify_qualified_executable_procedure,
)


SCHEMA = "sentientos.qualified_procedure_archive:v1"
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_IDENTIFIER = re.compile(r"[A-Za-z0-9_.:-]{1,128}\Z")
_MAX_ENTRIES = 10_000


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _archive_body(archive_id: str,
        entries: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    return {"schema_version": SCHEMA, "archive_id": archive_id,
        "entries": [dict(entry) for entry in entries],
        "resident_writeback_performed": False,
        "authority": False}


def _seal(archive_id: str,
        entries: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    body = _archive_body(archive_id, entries)
    return {**body, "archive_digest": _digest(body)}


def _proof_matches(proof: Any, evidence_ref: Mapping[str, Any],
        bindings: Mapping[str, Any]) -> bool:
    return (isinstance(proof, Mapping)
        and set(proof) == {"evidence_id", "evidence_digest", "verified",
            "bindings"}
        and proof.get("evidence_id") == evidence_ref.get("evidence_id")
        and proof.get("evidence_digest") == evidence_ref.get("evidence_digest")
        and proof.get("verified") is True
        and proof.get("bindings") == dict(bindings))


def _verify_entry_evidence(entry: Mapping[str, Any], *,
        qualification_evidence_verifier: Any,
        source_acquisition_evidence_verifier: Any) -> None:
    procedure = entry["procedure"]
    verify_qualified_executable_procedure(procedure,
        evidence_verifier=qualification_evidence_verifier)
    evidence_ref = entry["source_acquisition_evidence_ref"]
    bindings = {
        "qualified_procedure_digest": procedure["qualified_procedure_digest"],
        "source_task_digest": procedure["target_task_digest"],
        "source_task_family_id": procedure["target_task_family_id"],
        "source_recurrence_context_id":
            procedure["target_recurrence_context_id"],
        "active_model_identity_digest":
            procedure["active_model_identity_digest"],
        "source_acquisition_feedback_count":
            entry["source_acquisition_feedback_count"],
    }
    proof = source_acquisition_evidence_verifier(
        evidence_ref=dict(evidence_ref), expected_bindings=bindings)
    if not _proof_matches(proof, evidence_ref, bindings):
        raise ValueError("qualified_procedure_archive_acquisition_evidence_invalid")


def create_qualified_procedure_archive(*, archive_id: str) -> dict[str, Any]:
    """Create a sealed empty workbench archive with an immutable identity."""
    if (not isinstance(archive_id, str)
            or _IDENTIFIER.fullmatch(archive_id) is None):
        raise ValueError("qualified_procedure_archive_id_invalid")
    return _seal(archive_id, [])


def verify_qualified_procedure_archive(*, archive: Mapping[str, Any],
        qualification_evidence_verifier: Any,
        source_acquisition_evidence_verifier: Any) -> dict[str, Any]:
    """Verify append lineage, exact archive digest, and every external receipt."""
    expected_keys = {"schema_version", "archive_id", "entries",
        "resident_writeback_performed", "authority", "archive_digest"}
    if (not isinstance(archive, Mapping) or set(archive) != expected_keys
            or archive.get("schema_version") != SCHEMA
            or archive.get("resident_writeback_performed") is not False
            or archive.get("authority") is not False
            or not isinstance(archive.get("archive_id"), str)
            or _IDENTIFIER.fullmatch(archive["archive_id"]) is None
            or not isinstance(archive.get("entries"), list)
            or len(archive["entries"]) > _MAX_ENTRIES
            or not isinstance(archive.get("archive_digest"), str)
            or _DIGEST.fullmatch(archive["archive_digest"]) is None
            or not callable(qualification_evidence_verifier)
            or not callable(source_acquisition_evidence_verifier)):
        raise ValueError("qualified_procedure_archive_invalid")
    entries = archive["entries"]
    prefix: list[dict[str, Any]] = []
    previous_digest = _seal(archive["archive_id"], prefix)["archive_digest"]
    procedure_digests: set[str] = set()
    for generation, raw_entry in enumerate(entries, start=1):
        if (not isinstance(raw_entry, Mapping)
                or set(raw_entry) != {"generation", "previous_archive_digest",
                    "procedure", "source_acquisition_feedback_count",
                    "source_acquisition_evidence_ref"}
                or raw_entry.get("generation") != generation
                or raw_entry.get("previous_archive_digest") != previous_digest
                or not isinstance(raw_entry.get("procedure"), Mapping)
                or type(raw_entry.get("source_acquisition_feedback_count")) is not int
                or raw_entry["source_acquisition_feedback_count"] < 0):
            raise ValueError("qualified_procedure_archive_lineage_invalid")
        evidence_ref = raw_entry.get("source_acquisition_evidence_ref")
        if (not isinstance(evidence_ref, Mapping)
                or set(evidence_ref) != {"evidence_id", "evidence_digest",
                    "evidence_type"}
                or evidence_ref.get("evidence_type") not in {
                    "source_acquisition_feedback_ledger",
                    "verified_strategy_feedback_trace"}
                or not isinstance(evidence_ref.get("evidence_id"), str)
                or _IDENTIFIER.fullmatch(evidence_ref["evidence_id"]) is None
                or not isinstance(evidence_ref.get("evidence_digest"), str)
                or _DIGEST.fullmatch(evidence_ref["evidence_digest"]) is None):
            raise ValueError("qualified_procedure_archive_evidence_ref_invalid")
        procedure = raw_entry["procedure"]
        procedure_digest = procedure.get("qualified_procedure_digest")
        if (not isinstance(procedure_digest, str)
                or _DIGEST.fullmatch(procedure_digest) is None
                or procedure_digest in procedure_digests):
            raise ValueError("qualified_procedure_archive_duplicate_or_invalid_procedure")
        _verify_entry_evidence(raw_entry,
            qualification_evidence_verifier=qualification_evidence_verifier,
            source_acquisition_evidence_verifier=
                source_acquisition_evidence_verifier)
        procedure_digests.add(procedure_digest)
        prefix.append(dict(raw_entry))
        previous_digest = _seal(archive["archive_id"], prefix)["archive_digest"]
    semantic = _archive_body(archive["archive_id"], entries)
    if archive["archive_digest"] != _digest(semantic):
        raise ValueError("qualified_procedure_archive_digest_mismatch")
    return {
        "schema_version": "sentientos.qualified_procedure_archive_verification:v1",
        "archive_id": archive["archive_id"],
        "archive_digest": archive["archive_digest"],
        "generation_count": len(entries),
        "qualification_receipts_reverified": True,
        "source_acquisition_receipts_reverified": True,
        "resident_writeback_performed": False,
        "authority": False,
    }


def append_qualified_procedure_archive(*, archive: Mapping[str, Any],
        procedure: Mapping[str, Any],
        source_acquisition_feedback_count: int,
        source_acquisition_evidence_ref: Mapping[str, Any],
        qualification_evidence_verifier: Any,
        source_acquisition_evidence_verifier: Any) -> dict[str, Any]:
    """Return a new archive generation without mutating the provided archive."""
    verify_qualified_procedure_archive(archive=archive,
        qualification_evidence_verifier=qualification_evidence_verifier,
        source_acquisition_evidence_verifier=
            source_acquisition_evidence_verifier)
    if (not isinstance(procedure, Mapping)
            or type(source_acquisition_feedback_count) is not int
            or source_acquisition_feedback_count < 0
            or not isinstance(source_acquisition_evidence_ref, Mapping)):
        raise ValueError("qualified_procedure_archive_append_invalid")
    entry = {
        "generation": len(archive["entries"]) + 1,
        "previous_archive_digest": archive["archive_digest"],
        "procedure": dict(procedure),
        "source_acquisition_feedback_count":
            source_acquisition_feedback_count,
        "source_acquisition_evidence_ref":
            dict(source_acquisition_evidence_ref),
    }
    candidate = _seal(archive["archive_id"], [*archive["entries"], entry])
    verify_qualified_procedure_archive(archive=candidate,
        qualification_evidence_verifier=qualification_evidence_verifier,
        source_acquisition_evidence_verifier=
            source_acquisition_evidence_verifier)
    return candidate


def qualified_procedure_archive_source_rows(
        archive: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Project answer-free procedure/acquisition rows for a target selector.

    The caller must verify the archive and attach any target-specific transfer
    evidence separately. No source is selected by this projection.
    """
    if not isinstance(archive, Mapping) or not isinstance(archive.get("entries"), list):
        raise ValueError("qualified_procedure_archive_invalid")
    return [{
        "procedure": dict(entry["procedure"]),
        "source_acquisition_feedback_count":
            entry["source_acquisition_feedback_count"],
        "source_acquisition_evidence_ref":
            dict(entry["source_acquisition_evidence_ref"]),
        "transfer_evidence_ref": None,
    } for entry in archive["entries"]]


def persist_qualified_procedure_archive(*, path: str | Path,
        archive: Mapping[str, Any],
        qualification_evidence_verifier: Any,
        source_acquisition_evidence_verifier: Any) -> dict[str, Any]:
    """Create an immutable archive file; refuse overwrite with new content.

    Parent directories must already exist. The archive is reverified before
    writing and created exclusively with restrictive POSIX mode bits where
    supported. A path containing a different archive is never replaced.
    """
    verification = verify_qualified_procedure_archive(archive=archive,
        qualification_evidence_verifier=qualification_evidence_verifier,
        source_acquisition_evidence_verifier=
            source_acquisition_evidence_verifier)
    target = Path(path)
    if not target.parent.is_dir():
        raise ValueError("qualified_procedure_archive_parent_missing")
    if target.is_symlink():
        raise ValueError("qualified_procedure_archive_path_is_symlink")
    payload = _canonical(dict(archive)) + b"\n"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    try:
        descriptor = os.open(target, flags, 0o600)
    except FileExistsError:
        try:
            existing = target.read_bytes()
        except OSError as error:
            raise ValueError("qualified_procedure_archive_existing_path_invalid") \
                from error
        if existing != payload:
            raise ValueError("qualified_procedure_archive_immutable_path_conflict")
        return {
            "schema_version":
                "sentientos.qualified_procedure_archive_persistence:v1",
            "archive_digest": verification["archive_digest"],
            "already_present": True,
            "file_created": False,
            "resident_writeback_performed": False,
            "authority": False,
        }
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        try:
            target.unlink()
        except OSError:
            pass
        raise
    return {
        "schema_version":
            "sentientos.qualified_procedure_archive_persistence:v1",
        "archive_digest": verification["archive_digest"],
        "already_present": False,
        "file_created": True,
        "resident_writeback_performed": False,
        "authority": False,
    }


def load_qualified_procedure_archive(*, path: str | Path,
        qualification_evidence_verifier: Any,
        source_acquisition_evidence_verifier: Any
        ) -> tuple[dict[str, Any], dict[str, Any]]:
    """Load a serialized archive and reverify all lineage and receipts."""
    target = Path(path)
    if target.is_symlink():
        raise ValueError("qualified_procedure_archive_path_is_symlink")
    try:
        raw = target.read_bytes()
        archive = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("qualified_procedure_archive_file_invalid") from error
    if not isinstance(archive, Mapping):
        raise ValueError("qualified_procedure_archive_file_invalid")
    verification = verify_qualified_procedure_archive(archive=archive,
        qualification_evidence_verifier=qualification_evidence_verifier,
        source_acquisition_evidence_verifier=
            source_acquisition_evidence_verifier)
    return dict(archive), verification
