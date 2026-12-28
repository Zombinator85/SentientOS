"""Expose qualified archive entries as unqualified cycle candidates.

Source qualification and target applicability are separate. This adapter
returns only typed program candidates and source digests; it does not copy
source receipts or assert that a procedure transfers to a fresh task.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from collections.abc import Mapping, Sequence
from typing import Any

from sentientos.experimental_procedural_skill_archive import (
    verify_experimental_procedure_archive,
)


INVENTORY_SCHEMA = "sentientos.boolean_procedure_cycle_library_candidates:v1"
INVENTORY_SCHEMA_V2 = "sentientos.boolean_procedure_cycle_library_candidates:v2"
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")
_CONTEXT = re.compile(r"ctx_[0-9a-f]{64}\Z")
_SELECTION_RULE = (
    "qualified_source_programs_exact_type_inlined_to_at_most_16_ops_"
    "sorted_by_skill_id_"
    "deduplicated_by_program_digest")
_SELECTION_RULE_V2 = (
    "qualified_source_programs_exact_type_inlined_to_at_most_16_ops_"
    "source_skill_id_allowlist_applied_before_type_filter_"
    "sorted_by_skill_id_deduplicated_by_program_digest")
_MAX_CANDIDATE_OPERATIONS = 16


class CycleLibraryCandidateError(ValueError):
    """A qualified source archive cannot supply a safe cycle candidate set."""


def write_cycle_library_candidate_inventory(*, inventory: Mapping[str, Any],
        path: str | os.PathLike[str]) -> None:
    """Persist an answer-free, immutable projection for isolated library arms.

    The caller must first verify the private qualified archive and build this
    inventory from it. Atomic no-clobber publication prevents readers from
    observing a partial file or replacing a projection already pinned by an
    experiment. In production the destination
    is inside the custodian-owned, setgid library directory, so its group and
    read-only mode are inherited from that directory policy.
    """
    checked = verify_cycle_library_candidate_inventory(
        inventory=inventory,
        expected_archive_digest=inventory.get("procedure_archive_digest"),
        input_type=inventory.get("input_type"),
        output_type=inventory.get("output_type"))
    target = os.fspath(path)
    parent = os.path.dirname(target) or "."
    payload = _canonical(checked) + b"\n"
    try:
        descriptor, temporary = tempfile.mkstemp(
            prefix=".cycle-library-inventory-", dir=parent)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
            os.fchmod(stream.fileno(), 0o440)
        os.link(temporary, target)
    except FileExistsError as exc:
        raise CycleLibraryCandidateError(
            "cycle_library_inventory_already_exists") from exc
    except OSError as exc:
        raise CycleLibraryCandidateError(
            "cycle_library_inventory_write_failed") from exc
    finally:
        if "temporary" in locals():
            try:
                os.unlink(temporary)
            except OSError:
                pass


def load_cycle_library_candidate_inventory(*, path: str | os.PathLike[str],
        expected_archive_digest: str, input_type: str,
        output_type: str) -> dict[str, Any]:
    """Load and validate the sanitized projection, never the private archive."""
    try:
        with open(path, "rb") as stream:
            raw = stream.read(16 * 1024 * 1024 + 1)
        if len(raw) > 16 * 1024 * 1024:
            raise CycleLibraryCandidateError(
                "cycle_library_inventory_size_invalid")
        inventory = json.loads(raw.decode("utf-8"))
    except CycleLibraryCandidateError:
        raise
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise CycleLibraryCandidateError(
            "cycle_library_inventory_unavailable") from exc
    return verify_cycle_library_candidate_inventory(
        inventory=inventory, expected_archive_digest=expected_archive_digest,
        input_type=input_type, output_type=output_type)


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _inline_program(program: Any, *, depth: int = 0) -> list[dict[str, Any]]:
    """Remove qualified procedure-call wrappers without changing operations."""
    if (depth > 8 or not isinstance(program, list)
            or not program):
        raise CycleLibraryCandidateError("cycle_library_program_not_inlinable")
    flattened: list[dict[str, Any]] = []
    for operation in program:
        if (isinstance(operation, Mapping)
                and operation.get("op") == "procedure_call"):
            if (set(operation) != {"op", "skill"}
                    or not isinstance(operation.get("skill"), Mapping)):
                raise CycleLibraryCandidateError(
                    "cycle_library_program_not_inlinable")
            flattened.extend(_inline_program(
                operation["skill"].get("program"), depth=depth + 1))
        elif isinstance(operation, Mapping):
            flattened.append(dict(operation))
        else:
            raise CycleLibraryCandidateError(
                "cycle_library_program_not_inlinable")
        if len(flattened) > _MAX_CANDIDATE_OPERATIONS:
            raise CycleLibraryCandidateError(
                "cycle_library_program_operation_limit")
    return flattened


def build_cycle_library_candidate_inventory(*, archive: Mapping[str, Any],
        expected_archive_digest: str, input_type: str,
        output_type: str,
        source_skill_id_allowlist: Sequence[str] | None = None
        ) -> dict[str, Any]:
    """Select typed source programs as candidates without asserting transfer.

    The source archive's target-validated procedures remain qualified only in
    their source evidence scope. Every returned program must still pass the
    cycle's independent acquisition and qualification scorer on its target.
    A cross-family entry is therefore a candidate, not an applicability claim.
    Supplying ``source_skill_id_allowlist`` emits a v2 inventory that binds a
    sorted, exact source-ID set. This lets static and cumulative arms derive
    different candidate sets from the same expanded archive digest.
    """
    try:
        checked = verify_experimental_procedure_archive(archive)
    except Exception as exc:
        raise CycleLibraryCandidateError(
            "cycle_library_archive_invalid") from exc
    if (not isinstance(expected_archive_digest, str)
            or checked.get("archive_digest") != expected_archive_digest):
        raise CycleLibraryCandidateError(
            "cycle_library_archive_digest_mismatch")
    if input_type not in {"integer", "text", "sequence_text"} or output_type not in {
            "integer", "text", "sequence_text", "boolean"}:
        raise CycleLibraryCandidateError("cycle_library_type_filter_invalid")

    allowed_ids = None
    if source_skill_id_allowlist is not None:
        if (not isinstance(source_skill_id_allowlist, Sequence)
                or isinstance(source_skill_id_allowlist, (str, bytes))
                or any(not isinstance(item, str) or not _ID.fullmatch(item)
                    for item in source_skill_id_allowlist)):
            raise CycleLibraryCandidateError(
                "cycle_library_source_allowlist_invalid")
        allowed_ids = sorted(source_skill_id_allowlist)
        if len(allowed_ids) != len(set(allowed_ids)):
            raise CycleLibraryCandidateError(
                "cycle_library_source_allowlist_repeated")
        skills_by_id = {skill["skill_id"]: skill
            for skill in checked["procedures"]}
        if any(skill_id not in skills_by_id for skill_id in allowed_ids):
            raise CycleLibraryCandidateError(
                "cycle_library_source_allowlist_unknown_skill")
        if any(skills_by_id[skill_id]["input_type"] != input_type
                or skills_by_id[skill_id]["output_type"] != output_type
                for skill_id in allowed_ids):
            raise CycleLibraryCandidateError(
                "cycle_library_source_allowlist_type_mismatch")

    candidates: list[dict[str, Any]] = []
    skipped_skill_ids: list[str] = []
    seen_programs: set[str] = set()
    for skill in checked["procedures"]:
        if allowed_ids is not None and skill["skill_id"] not in allowed_ids:
            continue
        if (skill["input_type"] != input_type
                or skill["output_type"] != output_type):
            continue
        try:
            candidate_program = _inline_program(skill["program"])
        except CycleLibraryCandidateError:
            skipped_skill_ids.append(skill["skill_id"])
            continue
        program_digest = _digest(candidate_program)
        if program_digest in seen_programs:
            continue
        seen_programs.add(program_digest)
        candidates.append({
            "source_skill_id": skill["skill_id"],
            "source_skill_digest": skill["skill_digest"],
            "source_task_family_id": skill["task_family_id"],
            "source_context_id": skill["recurrence_context_id"],
            "candidate_program": candidate_program,
            "candidate_program_digest": program_digest,
            "source_qualification_status": "target_validated",
            "target_applicability_established": False,
        })

    semantic = {
        "schema_version": (INVENTORY_SCHEMA if allowed_ids is None
            else INVENTORY_SCHEMA_V2),
        "procedure_archive_digest": checked["archive_digest"],
        "input_type": input_type,
        "output_type": output_type,
        "selection_rule": (_SELECTION_RULE if allowed_ids is None
            else _SELECTION_RULE_V2),
        "archive_procedure_count": len(checked["procedures"]),
        "skipped_uninlinable_skill_ids": skipped_skill_ids,
        "candidate_count": len(candidates),
        "candidates": candidates,
        "source_receipts_included": False,
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "target_applicability_established": False,
        "authority": False,
    }
    if allowed_ids is not None:
        semantic["source_skill_id_allowlist"] = allowed_ids
    return {**semantic, "inventory_digest": _digest(semantic)}


def verify_cycle_library_candidate_inventory(*, inventory: Mapping[str, Any],
        expected_archive_digest: str, input_type: str,
        output_type: str) -> dict[str, Any]:
    """Check the closed answer-free candidate packet and its exact digest."""
    if not isinstance(inventory, Mapping):
        raise CycleLibraryCandidateError("cycle_library_inventory_invalid")
    schema = inventory.get("schema_version")
    required = {"schema_version", "procedure_archive_digest", "input_type",
        "output_type", "selection_rule", "archive_procedure_count",
        "skipped_uninlinable_skill_ids", "candidate_count", "candidates",
        "source_receipts_included", "answer_values_recorded",
        "heldout_answers_accessed", "target_applicability_established",
        "authority", "inventory_digest"}
    if schema == INVENTORY_SCHEMA_V2:
        required.add("source_skill_id_allowlist")
    if (set(inventory) != required
            or schema not in {INVENTORY_SCHEMA, INVENTORY_SCHEMA_V2}
            or not isinstance(expected_archive_digest, str)
            or not _DIGEST.fullmatch(expected_archive_digest)
            or inventory.get("procedure_archive_digest") != expected_archive_digest
            or inventory.get("input_type") != input_type
            or inventory.get("output_type") != output_type
            or inventory.get("selection_rule") != (
                _SELECTION_RULE if schema == INVENTORY_SCHEMA
                else _SELECTION_RULE_V2)
            or type(inventory.get("archive_procedure_count")) is not int
            or inventory["archive_procedure_count"] < 0
            or not isinstance(inventory.get("skipped_uninlinable_skill_ids"), list)
            or any(not isinstance(item, str)
                or not _ID.fullmatch(item)
                for item in inventory["skipped_uninlinable_skill_ids"])
            or inventory["skipped_uninlinable_skill_ids"] != sorted(set(
                inventory["skipped_uninlinable_skill_ids"]))
            or type(inventory.get("candidate_count")) is not int
            or inventory["candidate_count"] < 0
            or not isinstance(inventory.get("candidates"), list)
            or len(inventory["candidates"]) != inventory["candidate_count"]
            or inventory.get("source_receipts_included") is not False
            or inventory.get("answer_values_recorded") is not False
            or inventory.get("heldout_answers_accessed") is not False
            or inventory.get("target_applicability_established") is not False
            or inventory.get("authority") is not False
            or not isinstance(inventory.get("inventory_digest"), str)
            or not _DIGEST.fullmatch(inventory["inventory_digest"])):
        raise CycleLibraryCandidateError("cycle_library_inventory_invalid")
    allowed_ids = None
    if schema == INVENTORY_SCHEMA_V2:
        allowed_ids = inventory.get("source_skill_id_allowlist")
        if (not isinstance(allowed_ids, list)
                or any(not isinstance(item, str) or not _ID.fullmatch(item)
                    for item in allowed_ids)
                or allowed_ids != sorted(set(allowed_ids))):
            raise CycleLibraryCandidateError(
                "cycle_library_source_allowlist_invalid")
        if any(item not in allowed_ids
                for item in inventory["skipped_uninlinable_skill_ids"]):
            raise CycleLibraryCandidateError(
                "cycle_library_source_allowlist_invalid")
    previous = ""
    seen_programs: set[str] = set()
    for candidate in inventory["candidates"]:
        if (not isinstance(candidate, Mapping)
                or set(candidate) != {"source_skill_id", "source_skill_digest",
                    "source_task_family_id", "source_context_id",
                    "candidate_program", "candidate_program_digest",
                    "source_qualification_status",
                    "target_applicability_established"}
                or not isinstance(candidate.get("source_skill_id"), str)
                or not _ID.fullmatch(candidate["source_skill_id"])
                or (allowed_ids is not None
                    and candidate["source_skill_id"] not in allowed_ids)
                or candidate["source_skill_id"] <= previous
                or not isinstance(candidate.get("source_skill_digest"), str)
                or not _DIGEST.fullmatch(candidate["source_skill_digest"])
                or not isinstance(candidate.get("source_task_family_id"), str)
                or not candidate["source_task_family_id"]
                or not isinstance(candidate.get("source_context_id"), str)
                or not _CONTEXT.fullmatch(candidate["source_context_id"])
                or candidate.get("source_qualification_status")
                    != "target_validated"
                or candidate.get("target_applicability_established") is not False
                or not isinstance(candidate.get("candidate_program"), list)
                or not isinstance(candidate.get("candidate_program_digest"), str)
                or candidate.get("candidate_program_digest")
                    != _digest(candidate["candidate_program"])
                or candidate["candidate_program_digest"] in seen_programs):
            raise CycleLibraryCandidateError(
                "cycle_library_inventory_candidate_invalid")
        previous = candidate["source_skill_id"]
        seen_programs.add(candidate["candidate_program_digest"])
    semantic = {key: value for key, value in inventory.items()
        if key != "inventory_digest"}
    if inventory["inventory_digest"] != _digest(semantic):
        raise CycleLibraryCandidateError("cycle_library_inventory_digest_mismatch")
    return dict(inventory)
