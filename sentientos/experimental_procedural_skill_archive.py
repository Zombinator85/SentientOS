"""Archive selection and private persistence for qualified procedures.

File persistence is immutable, exclusive, and experiment-scoped. It does not
write resident memory, promote authority, or infer that metadata relevance
means a procedure applies to a target. Callers may bind one qualified
procedure to an explicit transfer hypothesis, but the resulting candidate
remains unqualified until validated on disjoint target evidence. Composed
candidates require the same independent target validation.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from .experimental_procedural_skill import (
    COMPOSITION_SCHEMA_VERSION,
    ExperimentalProcedureError,
    _execute_program,
    _inline_procedure_calls,
    _MAX_COMPOSITION_DEPTH,
    _MAX_COMPOSITION_OPERATIONS,
    _MAX_COMPOSITION_PROCEDURES,
    _MAX_PROGRAM,
    _type_of,
    _validate_program,
    _verify_context_protocol,
    execute_experimental_candidate,
    execute_experimental_procedure,
    _program_digest,
    verify_experimental_procedure,
)
from .experimental_candidate_equivalence import normalize_candidate_program

ARCHIVE_SCHEMA_VERSION = "sentientos.experimental_procedural_skill_archive:v1"
SELECTION_SCHEMA_VERSION = "sentientos.experimental_procedure_archive_selection:v1"
COMPOSITION_SEARCH_SCHEMA_VERSION = "sentientos.experimental_procedure_composition_search:v1"
LEARNER_COMPOSITION_SEARCH_SCHEMA_VERSION = (
    "sentientos.experimental_learner_composition_search:v1")
INDEXED_LEARNER_COMPOSITION_SEARCH_SCHEMA_VERSION = (
    "sentientos.experimental_learner_composition_search:v2_indexed")
COMPOSITION_FILTER_SCHEMA_VERSION = "sentientos.experimental_procedure_composition_filter:v1"
COMPOSITION_FILTER_EQUIVALENCE_SCHEMA_VERSION = (
    "sentientos.experimental_procedure_composition_filter:v2_equivalence_reuse")
COMPOSITION_FILTER_EQUIVALENCE_V2_SCHEMA_VERSION = (
    "sentientos.experimental_procedure_composition_filter:v3_equivalence_reuse")
CONTEXT_EXECUTION_SCHEMA_VERSION = "sentientos.context_bound_procedure_execution:v1"
SINGLE_PROCEDURE_TRANSFER_SCHEMA_VERSION = (
    "sentientos.single_procedure_context_transfer:v1")
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_CONTEXT = re.compile(r"ctx_[0-9a-f]{64}\Z")
_MAX_ARCHIVE_SKILLS = 4096
_MAX_SOURCE_DIGESTS = 128
_DEFAULT_COMPOSITION_PAIR_EVALUATIONS = 4096
# Callers may opt into larger, still bounded cross-generation archives.
_MAX_COMPOSITION_PAIR_EVALUATIONS = 16384
_MAX_CONTEXT_TRANSFER_PROTOCOLS = 4096


class ExperimentalProcedureArchiveError(ValueError):
    """Invalid or ineligible experimental procedure archive data."""


def _canonical(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False,
    ).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _persist_archive_file(*, path: str | Path, archive: Mapping[str, Any],
        archive_digest: str, archive_kind: str) -> dict[str, Any]:
    target = Path(path)
    if not target.parent.is_dir():
        raise ExperimentalProcedureArchiveError("archive_parent_missing")
    if target.is_symlink():
        raise ExperimentalProcedureArchiveError("archive_path_is_symlink")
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
            raise ExperimentalProcedureArchiveError(
                "archive_existing_path_invalid") from error
        if existing != payload:
            raise ExperimentalProcedureArchiveError(
                "archive_immutable_path_conflict")
        return {"schema_version":
                "sentientos.experimental_procedure_archive_persistence:v1",
            "archive_kind": archive_kind,
            "archive_digest": archive_digest, "already_present": True,
            "file_created": False, "resident_writeback_performed": False,
            "authority": False}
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
    return {"schema_version":
            "sentientos.experimental_procedure_archive_persistence:v1",
        "archive_kind": archive_kind, "archive_digest": archive_digest,
        "already_present": False, "file_created": True,
        "resident_writeback_performed": False, "authority": False}


def _read_archive_file(path: str | Path, *, archive_kind: str
        ) -> dict[str, Any]:
    target = Path(path)
    if target.is_symlink():
        raise ExperimentalProcedureArchiveError("archive_path_is_symlink")
    try:
        archive = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ExperimentalProcedureArchiveError(
            "archive_file_invalid") from error
    if not isinstance(archive, Mapping):
        raise ExperimentalProcedureArchiveError("archive_file_invalid")
    return dict(archive)


def _digest_preserved_composition(semantic: Mapping[str, Any],
        skill_json_cache: dict[str, bytes]) -> str:
    program = semantic.get("program")
    if (not isinstance(program, list) or len(program) != 2
            or any(not isinstance(operation, Mapping)
                or set(operation) != {"op", "skill"}
                or operation.get("op") != "procedure_call"
                or not isinstance(operation.get("skill"), Mapping)
                for operation in program)):
        return _digest(semantic)
    encoded_program = []
    for operation in program:
        skill = operation["skill"]
        digest = skill.get("skill_digest")
        raw_skill = _canonical(skill)
        cached = skill_json_cache.get(digest) if isinstance(digest, str) else None
        if cached != raw_skill:
            if isinstance(digest, str):
                skill_json_cache[digest] = raw_skill
        else:
            raw_skill = cached
        encoded_program.append(b'{"op":"procedure_call","skill":'
            + raw_skill + b"}")
    program_json = b"[" + b",".join(encoded_program) + b"]"
    encoded_semantic = b"{" + b",".join(
        _canonical(key) + b":" + (program_json if key == "program"
            else _canonical(semantic[key]))
        for key in sorted(semantic)
    ) + b"}"
    return "sha256:" + hashlib.sha256(encoded_semantic).hexdigest()


def _check_digest(value: Any, error: str) -> str:
    if not isinstance(value, str) or _DIGEST.fullmatch(value) is None:
        raise ExperimentalProcedureArchiveError(error)
    return value


def _check_context(value: Any) -> str:
    if not isinstance(value, str) or _CONTEXT.fullmatch(value) is None:
        raise ExperimentalProcedureArchiveError("archive_context_invalid")
    return value


def _check_identity(value: Any, field: str) -> str:
    if (not isinstance(value, str) or not value or len(value) > 256
            or value.strip() != value):
        raise ExperimentalProcedureArchiveError(field + "_invalid")
    return value


def build_experimental_procedure_archive(
    *,
    archive_id: str,
    procedures: Sequence[Mapping[str, Any]],
    source_protocol_digest: str,
    source_artifact_digests: Sequence[str] = (),
    version: int = 1,
) -> dict[str, Any]:
    """Build a content-addressed bundle from target-validated procedures."""
    archive_id = _check_identity(archive_id, "archive_id")
    source_protocol_digest = _check_digest(
        source_protocol_digest, "archive_source_protocol_digest_invalid")
    if type(version) is not int or not 1 <= version <= 1_000_000:
        raise ExperimentalProcedureArchiveError("archive_version_invalid")
    if (not isinstance(procedures, Sequence)
            or isinstance(procedures, (str, bytes))
            or not 1 <= len(procedures) <= _MAX_ARCHIVE_SKILLS):
        raise ExperimentalProcedureArchiveError("archive_procedures_invalid")
    if (not isinstance(source_artifact_digests, Sequence)
            or isinstance(source_artifact_digests, (str, bytes))
            or len(source_artifact_digests) > _MAX_SOURCE_DIGESTS):
        raise ExperimentalProcedureArchiveError("archive_source_digests_invalid")
    source_digests = sorted(_check_digest(item,
        "archive_source_digest_invalid") for item in source_artifact_digests)
    if len(source_digests) != len(set(source_digests)):
        raise ExperimentalProcedureArchiveError("archive_source_digest_repeated")
    validated = []
    seen_ids, seen_digests = set(), set()
    for raw in procedures:
        skill = verify_experimental_procedure(raw)
        if skill["qualification_status"] != "target_validated":
            raise ExperimentalProcedureArchiveError(
                "archive_procedure_not_target_validated")
        if skill["skill_id"] in seen_ids or skill["skill_digest"] in seen_digests:
            raise ExperimentalProcedureArchiveError("archive_procedure_repeated")
        seen_ids.add(skill["skill_id"])
        seen_digests.add(skill["skill_digest"])
        validated.append(skill)
    validated.sort(key=lambda item: item["skill_id"])
    semantic = {
        "schema_version": ARCHIVE_SCHEMA_VERSION,
        "archive_id": archive_id,
        "version": version,
        "procedures": validated,
        "source_protocol_digest": source_protocol_digest,
        "source_artifact_digests": source_digests,
        "authority": False,
        "production_eligible": False,
        "persistent_write_performed": False,
    }
    return {**semantic, "archive_digest": _digest(semantic)}


def verify_experimental_procedure_archive(
    archive: Mapping[str, Any],
) -> dict[str, Any]:
    """Verify archive digest, provenance shape, and every stored skill."""
    if not isinstance(archive, Mapping):
        raise ExperimentalProcedureArchiveError("archive_invalid")
    required = {"schema_version", "archive_id", "version", "procedures",
        "source_protocol_digest", "source_artifact_digests", "authority",
        "production_eligible", "persistent_write_performed", "archive_digest"}
    if set(archive) != required:
        raise ExperimentalProcedureArchiveError("archive_fields_invalid")
    semantic = {key: value for key, value in archive.items()
        if key != "archive_digest"}
    if (set(archive) != set(semantic) | {"archive_digest"}
            or archive.get("schema_version") != ARCHIVE_SCHEMA_VERSION
            or archive.get("archive_digest") != _digest(semantic)
            or archive.get("authority") is not False
            or archive.get("production_eligible") is not False
            or archive.get("persistent_write_performed") is not False):
        raise ExperimentalProcedureArchiveError("archive_digest_or_posture_invalid")
    _check_identity(archive.get("archive_id"), "archive_id")
    _check_digest(archive.get("source_protocol_digest"),
        "archive_source_protocol_digest_invalid")
    if type(archive.get("version")) is not int or not 1 <= archive["version"] <= 1_000_000:
        raise ExperimentalProcedureArchiveError("archive_version_invalid")
    source_digests = archive.get("source_artifact_digests")
    procedures = archive.get("procedures")
    if (not isinstance(source_digests, list)
            or len(source_digests) > _MAX_SOURCE_DIGESTS
            or not isinstance(procedures, list)
            or not 1 <= len(procedures) <= _MAX_ARCHIVE_SKILLS):
        raise ExperimentalProcedureArchiveError("archive_contents_invalid")
    checked_sources = [_check_digest(item, "archive_source_digest_invalid")
        for item in source_digests]
    if checked_sources != sorted(set(checked_sources)):
        raise ExperimentalProcedureArchiveError("archive_source_digest_order_invalid")
    seen_ids, seen_digests = set(), set()
    previous_id = None
    for raw in procedures:
        skill = verify_experimental_procedure(raw)
        if skill["qualification_status"] != "target_validated":
            raise ExperimentalProcedureArchiveError(
                "archive_procedure_not_target_validated")
        if skill["skill_id"] in seen_ids or skill["skill_digest"] in seen_digests:
            raise ExperimentalProcedureArchiveError("archive_procedure_repeated")
        if previous_id is not None and skill["skill_id"] < previous_id:
            raise ExperimentalProcedureArchiveError("archive_procedure_order_invalid")
        previous_id = skill["skill_id"]
        seen_ids.add(skill["skill_id"])
        seen_digests.add(skill["skill_digest"])
    return dict(archive)


def select_experimental_procedure_skills(
    *,
    archive: Mapping[str, Any],
    task_family_id: str,
    input_type: str,
    output_type: str,
    allowed_source_context_ids: Sequence[str] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Select by exact typed metadata; this does not assert target applicability."""
    verified = verify_experimental_procedure_archive(archive)
    task_family_id = _check_identity(task_family_id, "task_family_id")
    if input_type not in {"integer", "text", "sequence_text"}:
        raise ExperimentalProcedureArchiveError("archive_input_type_invalid")
    if output_type not in {"integer", "text", "sequence_text", "boolean"}:
        raise ExperimentalProcedureArchiveError("archive_output_type_invalid")
    allowed_contexts = None
    if allowed_source_context_ids is not None:
        if (not isinstance(allowed_source_context_ids, Sequence)
                or isinstance(allowed_source_context_ids, (str, bytes))):
            raise ExperimentalProcedureArchiveError("archive_context_allowlist_invalid")
        allowed_contexts = sorted({_check_context(item)
            for item in allowed_source_context_ids})
    selected = [skill for skill in verified["procedures"]
        if skill["task_family_id"] == task_family_id
        and skill["input_type"] == input_type
        and skill["output_type"] == output_type
        and (allowed_contexts is None
            or skill["recurrence_context_id"] in allowed_contexts)]
    filter_semantic = {
        "task_family_id": task_family_id,
        "input_type": input_type,
        "output_type": output_type,
        "allowed_source_context_ids": allowed_contexts,
    }
    receipt_semantic = {
        "schema_version": SELECTION_SCHEMA_VERSION,
        "archive_digest": verified["archive_digest"],
        "filter": filter_semantic,
        "filter_digest": _digest(filter_semantic),
        "archive_entries_scanned": len(verified["procedures"]),
        "archive_skills_verified": len(verified["procedures"]),
        "selected_skill_ids": [skill["skill_id"] for skill in selected],
        "selected_skill_digests": [skill["skill_digest"] for skill in selected],
        "selected_count": len(selected),
        "authority": False,
        "applicability_established": False,
        "persistent_write_performed": False,
    }
    copied = [json.loads(_canonical(skill)) for skill in selected]
    return copied, {**receipt_semantic, "selection_digest": _digest(receipt_semantic)}


def verify_procedure_archive_selection(
    receipt: Mapping[str, Any],
    *,
    archive: Mapping[str, Any],
    selected: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Verify a selection receipt against the archive and returned skills."""
    verified = verify_experimental_procedure_archive(archive)
    if (not isinstance(receipt, Mapping)
            or not isinstance(selected, Sequence)
            or isinstance(selected, (str, bytes))):
        raise ExperimentalProcedureArchiveError("archive_selection_invalid")
    required = {"schema_version", "archive_digest", "filter", "filter_digest",
        "archive_entries_scanned", "archive_skills_verified", "selected_skill_ids",
        "selected_skill_digests", "selected_count", "authority",
        "applicability_established", "persistent_write_performed",
        "selection_digest"}
    if set(receipt) != required:
        raise ExperimentalProcedureArchiveError("archive_selection_fields_invalid")
    filter_value = receipt.get("filter")
    if (not isinstance(filter_value, Mapping)
            or set(filter_value) != {"task_family_id", "input_type", "output_type",
                "allowed_source_context_ids"}
            or receipt.get("filter_digest") != _digest(filter_value)):
        raise ExperimentalProcedureArchiveError("archive_selection_filter_invalid")
    expected_skills, expected_receipt = select_experimental_procedure_skills(
        archive=verified,
        task_family_id=filter_value["task_family_id"],
        input_type=filter_value["input_type"],
        output_type=filter_value["output_type"],
        allowed_source_context_ids=filter_value["allowed_source_context_ids"])
    if dict(receipt) != expected_receipt:
        raise ExperimentalProcedureArchiveError("archive_selection_binding_invalid")
    if [dict(skill) for skill in selected] != expected_skills:
        raise ExperimentalProcedureArchiveError("archive_selection_membership_invalid")
    return dict(receipt)


def build_single_procedure_context_transfer_protocol(
    *,
    experiment_id: str,
    source_procedure: Mapping[str, Any],
    target_recurrence_context_id: str,
) -> dict[str, Any]:
    """Declare one qualified procedure and a distinct target context for testing.

    This protocol records the transfer hypothesis; it does not establish that
    the procedure applies in the target context or qualify it for execution.
    """
    experiment = _check_identity(experiment_id, "experiment_id")
    skill = verify_experimental_procedure(source_procedure)
    if skill["qualification_status"] != "target_validated":
        raise ExperimentalProcedureArchiveError(
            "archive_transfer_source_not_target_validated")
    target_context = _check_context(target_recurrence_context_id)
    source_context = skill["recurrence_context_id"]
    if source_context == target_context:
        raise ExperimentalProcedureArchiveError(
            "archive_transfer_target_must_be_distinct")
    semantic = {
        "schema_version": SINGLE_PROCEDURE_TRANSFER_SCHEMA_VERSION,
        "experiment_id": experiment,
        "source_skill_digest": skill["skill_digest"],
        "source_recurrence_context_id": source_context,
        "target_recurrence_context_id": target_context,
        "authority": False,
    }
    return {**semantic, "protocol_digest": _digest(semantic)}


def bind_experimental_procedure_to_transfer_context(
    *,
    archive: Mapping[str, Any],
    source_skill_digest: str,
    protocol: Mapping[str, Any],
) -> dict[str, Any]:
    """Create an unqualified candidate for independent fresh-context validation."""
    verified_archive = verify_experimental_procedure_archive(archive)
    source_digest = _check_digest(
        source_skill_digest, "archive_transfer_source_digest_invalid")
    if not isinstance(protocol, Mapping):
        raise ExperimentalProcedureArchiveError(
            "archive_transfer_protocol_invalid")
    protocol_semantic = {key: value for key, value in protocol.items()
        if key != "protocol_digest"}
    if (set(protocol) != set(protocol_semantic) | {"protocol_digest"}
            or set(protocol_semantic) != {
                "schema_version", "experiment_id", "source_skill_digest",
                "source_recurrence_context_id", "target_recurrence_context_id",
                "authority"}
            or protocol.get("schema_version")
                != SINGLE_PROCEDURE_TRANSFER_SCHEMA_VERSION
            or protocol.get("authority") is not False
            or protocol.get("protocol_digest") != _digest(protocol_semantic)):
        raise ExperimentalProcedureArchiveError(
            "archive_transfer_protocol_digest_invalid")
    _check_identity(protocol.get("experiment_id"), "experiment_id")
    _check_context(protocol.get("source_recurrence_context_id"))
    target_context = _check_context(
        protocol.get("target_recurrence_context_id"))
    if (protocol["source_skill_digest"] != source_digest
            or protocol["source_recurrence_context_id"] == target_context):
        raise ExperimentalProcedureArchiveError(
            "archive_transfer_protocol_binding_invalid")
    matches = [skill for skill in verified_archive["procedures"]
        if skill["skill_digest"] == source_digest]
    if len(matches) != 1:
        raise ExperimentalProcedureArchiveError(
            "archive_transfer_source_not_unique")
    skill = matches[0]
    if (skill["qualification_status"] != "target_validated"
            or skill["recurrence_context_id"]
                != protocol["source_recurrence_context_id"]):
        raise ExperimentalProcedureArchiveError(
            "archive_transfer_source_binding_invalid")
    candidate_semantic = {
        "schema_version": COMPOSITION_SCHEMA_VERSION,
        "candidate_id": "single_skill_transfer_" + _digest({
            "skill_digest": source_digest,
            "protocol_digest": protocol["protocol_digest"],
        })[7:27],
        "task_family_id": skill["task_family_id"],
        "input_type": skill["input_type"],
        "output_type": skill["output_type"],
        "program": [{"op": "procedure_call", "skill": skill}],
        "source_skill_ids": [skill["skill_id"]],
        "source_skill_digests": [skill["skill_digest"]],
        "source_context_ids": [skill["recurrence_context_id"]],
        "target_recurrence_context_id": target_context,
        "context_transfer_protocol_digest": protocol["protocol_digest"],
        "qualification_status": "candidate",
        "epistemic_status": "provisional_single_skill_context_transfer",
        "authority": False,
        "production_eligible": False,
        "persistent_write_performed": False,
    }
    _validate_program(candidate_semantic["program"],
        candidate_semantic["input_type"], candidate_semantic["output_type"])
    return {**candidate_semantic,
        "candidate_digest": _digest(candidate_semantic)}


def execute_context_bound_experimental_procedure(
    *,
    archive: Mapping[str, Any],
    task_family_id: str,
    input_type: str,
    output_type: str,
    target_recurrence_context_id: str,
    value: Any,
) -> tuple[Any | None, dict[str, Any]]:
    """Execute only one qualified procedure with an exact typed context match.

    The context match is a bounded dispatch condition, not proof that the
    procedure applies to the target or that its source evidence is true. This
    experiment-only path never writes the archive, resident memory, or authority.
    Missing or ambiguous matches abstain without invoking the procedure.
    """
    family = _check_identity(task_family_id, "task_family_id")
    context = _check_context(target_recurrence_context_id)
    if not isinstance(input_type, str) or input_type not in {
            "integer", "text", "sequence_text"}:
        raise ExperimentalProcedureArchiveError("archive_input_type_invalid")
    if not isinstance(output_type, str) or output_type not in {
            "integer", "text", "sequence_text", "boolean"}:
        raise ExperimentalProcedureArchiveError("archive_output_type_invalid")
    _type_of(value, input_type)
    checked_archive = verify_experimental_procedure_archive(archive)
    selected, selection = select_experimental_procedure_skills(
        archive=checked_archive,
        task_family_id=family,
        input_type=input_type,
        output_type=output_type,
        allowed_source_context_ids=[context],
    )
    verify_procedure_archive_selection(
        selection, archive=checked_archive, selected=selected)
    result = None
    status = "abstained_no_unique_context_match"
    if len(selected) == 1:
        skill = selected[0]
        if (skill.get("qualification_status") != "target_validated"
                or skill.get("recurrence_context_id") != context):
            raise ExperimentalProcedureArchiveError(
                "archive_context_execution_selection_invalid")
        result = execute_experimental_procedure(skill, value)
        status = "executed_unique_context_match"
    semantic = {
        "schema_version": CONTEXT_EXECUTION_SCHEMA_VERSION,
        "archive_digest": checked_archive["archive_digest"],
        "selection_digest": selection["selection_digest"],
        "task_family_id": family,
        "input_type": input_type,
        "output_type": output_type,
        "target_recurrence_context_id": context,
        "selected_skill_digests": [skill["skill_digest"] for skill in selected],
        "selected_count": len(selected),
        "status": status,
        "context_match_established": len(selected) == 1,
        "applicability_established": False,
        "execution_performed": len(selected) == 1,
        "input_digest": _digest(value),
        "output_digest": _digest(result) if len(selected) == 1 else None,
        "authority": False,
        "production_eligible": False,
        "persistent_write_performed": False,
    }
    return result, {**semantic, "execution_digest": _digest(semantic)}


def verify_context_bound_experimental_procedure_execution(
    receipt: Mapping[str, Any],
    *,
    archive: Mapping[str, Any],
    task_family_id: str,
    input_type: str,
    output_type: str,
    target_recurrence_context_id: str,
    value: Any,
    observed_output: Any,
) -> dict[str, Any]:
    """Replay a context-bound execution receipt and verify its returned value."""
    if not isinstance(receipt, Mapping):
        raise ExperimentalProcedureArchiveError(
            "context_execution_receipt_invalid")
    semantic = {key: item for key, item in receipt.items()
        if key != "execution_digest"}
    if (set(receipt) != set(semantic) | {"execution_digest"}
            or receipt.get("schema_version") != CONTEXT_EXECUTION_SCHEMA_VERSION
            or receipt.get("execution_digest") != _digest(semantic)):
        raise ExperimentalProcedureArchiveError(
            "context_execution_receipt_digest_invalid")
    expected_output, expected_receipt = execute_context_bound_experimental_procedure(
        archive=archive,
        task_family_id=task_family_id,
        input_type=input_type,
        output_type=output_type,
        target_recurrence_context_id=target_recurrence_context_id,
        value=value,
    )
    if observed_output != expected_output or dict(receipt) != expected_receipt:
        raise ExperimentalProcedureArchiveError(
            "context_execution_receipt_replay_mismatch")
    return dict(receipt)


def _compose_verified_archive_pair(*, left: Mapping[str, Any], right: Mapping[str, Any],
        candidate_id: str, context_transfer_protocol: Mapping[str, Any] | None,
        preserve_components: bool, size_cache: dict[str, tuple[int, int]],
        skill_json_cache: dict[str, bytes] | None = None) -> dict[str, Any]:
    """Compose entries already verified by the enclosing archive search.

    The archive boundary performs deep source verification once. Reusing those
    normalized entries avoids repeating the recursive evidence-tree check for
    every ordered pair while preserving context, type, qualification, and size
    checks for each candidate.
    """
    if (left.get("qualification_status") != "target_validated"
            or right.get("qualification_status") != "target_validated"):
        raise ExperimentalProcedureError("procedure_component_source_unqualified")
    if left.get("output_type") != right.get("input_type"):
        raise ExperimentalProcedureError("procedure_type_boundary_mismatch")
    contexts = [left["recurrence_context_id"], right["recurrence_context_id"]]
    if contexts[0] == contexts[1]:
        if context_transfer_protocol is not None:
            raise ExperimentalProcedureError("procedure_unneeded_context_protocol")
        target, protocol_digest = contexts[0], None
    else:
        if context_transfer_protocol is None:
            raise ExperimentalProcedureError("procedure_cross_context_blocked")
        protocol = _verify_context_protocol(context_transfer_protocol, contexts)
        target, protocol_digest = protocol["target_recurrence_context_id"], protocol["protocol_digest"]
    if not isinstance(candidate_id, str) or not candidate_id or len(candidate_id) > 256:
        raise ExperimentalProcedureError("procedure_candidate_identity_invalid")

    def tree_size(skill: Mapping[str, Any]) -> tuple[int, int]:
        digest = skill["skill_digest"]
        if digest in size_cache:
            return size_cache[digest]
        procedures, operations = 1, 0
        for op in skill["program"]:
            operations += 1
            if op["op"] == "procedure_call":
                child_procedures, child_operations = tree_size(op["skill"])
                procedures += child_procedures
                operations += child_operations
        size_cache[digest] = (procedures, operations)
        return procedures, operations

    left_procedures, left_operations = tree_size(left)
    right_procedures, right_operations = tree_size(right)
    program = ([{"op": "procedure_call", "skill": left},
        {"op": "procedure_call", "skill": right}]
        if preserve_components else _inline_procedure_calls(
            [*left["program"], *right["program"]]))
    procedures = (left_procedures + right_procedures if preserve_components
        else left_procedures + right_procedures - 2)
    operations = (2 + left_operations + right_operations if preserve_components
        else left_operations + right_operations)
    if (len(program) > _MAX_PROGRAM or procedures > _MAX_COMPOSITION_PROCEDURES
            or operations > _MAX_COMPOSITION_OPERATIONS):
        raise ExperimentalProcedureError("procedure_composition_size_exceeded")
    semantic = {
        "schema_version": COMPOSITION_SCHEMA_VERSION,
        "candidate_id": candidate_id,
        "task_family_id": (left["task_family_id"] if left["task_family_id"] == right["task_family_id"]
            else "typed_cross_family_composition"),
        "input_type": left["input_type"], "output_type": right["output_type"],
        "program": program,
        "source_skill_ids": [left["skill_id"], right["skill_id"]],
        "source_skill_digests": [left["skill_digest"], right["skill_digest"]],
        "source_context_ids": contexts,
        "target_recurrence_context_id": target,
        "context_transfer_protocol_digest": protocol_digest,
        "qualification_status": "candidate",
        "epistemic_status": "provisional_experimental_composition",
        "authority": False, "production_eligible": False,
        "persistent_write_performed": False,
    }
    candidate_digest = (_digest_preserved_composition(semantic, skill_json_cache)
        if preserve_components and skill_json_cache is not None
        else _digest(semantic))
    return {**semantic, "candidate_digest": candidate_digest}


def search_experimental_procedure_compositions(
    *,
    archive: Mapping[str, Any],
    input_type: str,
    output_type: str,
    allowed_task_family_ids: Sequence[str] | None = None,
    context_transfer_protocols: Sequence[Mapping[str, Any]] = (),
    max_pair_evaluations: int = _DEFAULT_COMPOSITION_PAIR_EVALUATIONS,
    allow_same_context_pairs: bool = True,
    preserve_components: bool = False,
    copy_candidates: bool = True,
    event_observer: Any = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Enumerate bounded, type-compatible ordered skill pairs from an archive.

    The search does not accept source skill IDs and does not rank by target
    examples. It applies only declared type/family filters and supplied
    experiment-scoped context-transfer protocols. Same-context pairs are
    admitted by default; callers may explicitly exclude them for bounded
    cross-stage composition. Returned candidates remain provisional; target
    applicability and qualification require separate evidence.

    Set copy_candidates=False only for read-only internal consumers; then
    nested verified source records are shared between returned candidates.
    When supplied, event_observer receives answer-free notifications at the
    point each ordered pair is visited. The caller is responsible for
    persisting and independently verifying those notifications.
    """
    verified = verify_experimental_procedure_archive(archive)
    if input_type not in {"integer", "text", "sequence_text"}:
        raise ExperimentalProcedureArchiveError("archive_input_type_invalid")
    if output_type not in {"integer", "text", "sequence_text", "boolean"}:
        raise ExperimentalProcedureArchiveError("archive_output_type_invalid")
    if (type(max_pair_evaluations) is not int
            or not 1 <= max_pair_evaluations <= _MAX_COMPOSITION_PAIR_EVALUATIONS):
        raise ExperimentalProcedureArchiveError("composition_search_bound_invalid")
    if (type(allow_same_context_pairs) is not bool
            or type(preserve_components) is not bool
            or type(copy_candidates) is not bool
            or (event_observer is not None and not callable(event_observer))):
        raise ExperimentalProcedureArchiveError("composition_search_context_policy_invalid")

    families = None
    if allowed_task_family_ids is not None:
        if (not isinstance(allowed_task_family_ids, Sequence)
                or isinstance(allowed_task_family_ids, (str, bytes))
                or len(allowed_task_family_ids) > 64):
            raise ExperimentalProcedureArchiveError("composition_search_family_filter_invalid")
        families = sorted({_check_identity(item, "task_family_id")
            for item in allowed_task_family_ids})

    if (not isinstance(context_transfer_protocols, Sequence)
            or isinstance(context_transfer_protocols, (str, bytes))
            or len(context_transfer_protocols) > _MAX_CONTEXT_TRANSFER_PROTOCOLS):
        raise ExperimentalProcedureArchiveError("composition_search_protocols_invalid")
    protocols_by_pair: dict[tuple[str, str], Mapping[str, Any]] = {}
    for protocol in context_transfer_protocols:
        if not isinstance(protocol, Mapping):
            raise ExperimentalProcedureArchiveError("composition_search_protocol_invalid")
        pair = protocol.get("allowed_source_context_pair")
        if (not isinstance(pair, list) or len(pair) != 2
                or pair[0] == pair[1]):
            raise ExperimentalProcedureArchiveError("composition_search_protocol_pair_invalid")
        checked_contexts = sorted((
            _check_context(pair[0]), _check_context(pair[1])))
        checked_pair = (checked_contexts[0], checked_contexts[1])
        if checked_pair in protocols_by_pair:
            raise ExperimentalProcedureArchiveError("composition_search_protocol_pair_repeated")
        protocols_by_pair[checked_pair] = protocol

    procedures = verified["procedures"]

    def family_ok(skill: Mapping[str, Any]) -> bool:
        return (families is None
            or skill["task_family_id"] in families)
    first_skills = [skill for skill in procedures
        if skill["input_type"] == input_type and family_ok(skill)]
    second_skills = [skill for skill in procedures
        if skill["output_type"] == output_type and family_ok(skill)]
    pair_evaluations = len(first_skills) * len(second_skills)
    if pair_evaluations > max_pair_evaluations:
        raise ExperimentalProcedureArchiveError("composition_search_pair_limit_exceeded")

    candidates: list[dict[str, Any]] = []
    verified_size_cache: dict[str, tuple[int, int]] = {}
    verified_skill_json_cache: dict[str, bytes] = {}
    type_compatible_pairs = 0
    context_protocol_digests: set[str] = set()
    skipped_context_pairs = 0
    skipped_same_context_pairs = 0
    pair_index = 0
    for first in first_skills:
        for second in second_skills:
            if event_observer is not None:
                event_observer("pair_evaluation", {
                    "pair_index": pair_index,
                    "first_skill_digest": first["skill_digest"],
                    "second_skill_digest": second["skill_digest"],
                })
            pair_index += 1
            if first["output_type"] != second["input_type"]:
                continue
            type_compatible_pairs += 1
            contexts: tuple[str, str] = (_check_context(first["recurrence_context_id"]),
                _check_context(second["recurrence_context_id"]))
            pair_protocol: Mapping[str, Any] | None = None
            if contexts[0] == contexts[1]:
                if not allow_same_context_pairs:
                    skipped_same_context_pairs += 1
                    continue
            else:
                pair_protocol = protocols_by_pair.get((min(contexts), max(contexts)))
                if pair_protocol is None:
                    skipped_context_pairs += 1
                    continue
            candidate_key = {
                "archive_digest": verified["archive_digest"],
                "first_skill_id": first["skill_id"],
                "first_skill_digest": first["skill_digest"],
                "second_skill_id": second["skill_id"],
                "second_skill_digest": second["skill_digest"],
            }
            candidate_id = "archive-composition-" + hashlib.sha256(
                _canonical(candidate_key)).hexdigest()
            try:
                candidate = _compose_verified_archive_pair(
                    left=first, right=second, candidate_id=candidate_id,
                    context_transfer_protocol=pair_protocol,
                    preserve_components=preserve_components,
                    size_cache=verified_size_cache,
                    skill_json_cache=verified_skill_json_cache)
            except ExperimentalProcedureError as exc:
                raise ExperimentalProcedureArchiveError(
                    "composition_search_supplied_protocol_invalid") from exc
            if (candidate["input_type"] != input_type
                    or candidate["output_type"] != output_type):
                raise ExperimentalProcedureArchiveError("composition_search_type_invariant_failed")
            if pair_protocol is not None:
                context_protocol_digests.add(pair_protocol.get("protocol_digest", ""))
            candidates.append(candidate)

    candidates.sort(key=lambda item: str(item["candidate_id"]))
    filter_semantic = {
        "input_type": input_type,
        "output_type": output_type,
        "allowed_task_family_ids": families,
        "max_pair_evaluations": max_pair_evaluations,
        "context_transfer_protocol_digests": sorted(context_protocol_digests),
    }
    if not allow_same_context_pairs:
        filter_semantic["allow_same_context_pairs"] = False
    if preserve_components:
        filter_semantic["preserve_components"] = True
    receipt_semantic = {
        "schema_version": COMPOSITION_SEARCH_SCHEMA_VERSION,
        "archive_digest": verified["archive_digest"],
        "filter": filter_semantic,
        "filter_digest": _digest(filter_semantic),
        "archive_entries_scanned": len(procedures),
        "eligible_first_skill_ids": [skill["skill_id"] for skill in first_skills],
        "eligible_second_skill_ids": [skill["skill_id"] for skill in second_skills],
        "ordered_pair_evaluations": pair_evaluations,
        "type_compatible_pair_count": type_compatible_pairs,
        "context_protocol_skipped_pair_count": skipped_context_pairs,
        "candidate_count": len(candidates),
        "candidate_ids": [item["candidate_id"] for item in candidates],
        "candidate_digests": [item["candidate_digest"] for item in candidates],
        "authority": False,
        "applicability_established": False,
        "persistent_write_performed": False,
    }
    if not allow_same_context_pairs:
        receipt_semantic["same_context_pair_skipped_count"] = skipped_same_context_pairs
    copied = ([json.loads(_canonical(candidate)) for candidate in candidates]
        if copy_candidates else candidates)
    return copied, {**receipt_semantic,
        "search_digest": _digest(receipt_semantic)}

def verify_experimental_procedure_composition_search(
    receipt: Mapping[str, Any],
    *,
    archive: Mapping[str, Any],
    candidates: Sequence[Mapping[str, Any]],
    input_type: str,
    output_type: str,
    allowed_task_family_ids: Sequence[str] | None = None,
    context_transfer_protocols: Sequence[Mapping[str, Any]] = (),
    max_pair_evaluations: int = _DEFAULT_COMPOSITION_PAIR_EVALUATIONS,
    allow_same_context_pairs: bool = True,
    preserve_components: bool = False,
) -> dict[str, Any]:
    """Recompute a bounded composition search and verify its exact receipt."""
    if (not isinstance(receipt, Mapping)
            or not isinstance(candidates, Sequence)
            or isinstance(candidates, (str, bytes))
            or any(not isinstance(candidate, Mapping)
                for candidate in candidates)):
        raise ExperimentalProcedureArchiveError("composition_search_result_invalid")
    expected_candidates, expected_receipt = search_experimental_procedure_compositions(
        archive=archive,
        input_type=input_type,
        output_type=output_type,
        allowed_task_family_ids=allowed_task_family_ids,
        context_transfer_protocols=context_transfer_protocols,
        max_pair_evaluations=max_pair_evaluations,
        allow_same_context_pairs=allow_same_context_pairs,
        preserve_components=preserve_components,
    )
    if dict(receipt) != expected_receipt:
        raise ExperimentalProcedureArchiveError("composition_search_receipt_mismatch")
    if ([dict(candidate) for candidate in candidates]
            != expected_candidates):
        raise ExperimentalProcedureArchiveError("composition_search_candidates_mismatch")
    return dict(receipt)


def filter_experimental_procedure_composition_candidates(
    *,
    search_receipt: Mapping[str, Any],
    candidates: Sequence[Mapping[str, Any]],
    target_recurrence_context_id: str,
    labeled_examples: Sequence[Mapping[str, Any]],
    reuse_proven_equivalent_programs: bool = False,
    equivalence_normalization_version: int = 1,
    event_observer: Any = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Filter provisional compositions by the feedback released so far.

    This function performs exact deterministic execution against the supplied
    labeled examples. It does not inspect held-out answers, admit knowledge, or
    establish general applicability.
    """
    if (not isinstance(search_receipt, Mapping)
            or not isinstance(candidates, Sequence)
            or isinstance(candidates, (str, bytes))
            or any(not isinstance(candidate, Mapping) for candidate in candidates)):
        raise ExperimentalProcedureArchiveError("composition_filter_candidates_invalid")
    if event_observer is not None and not callable(event_observer):
        raise ExperimentalProcedureArchiveError(
            "composition_filter_event_observer_invalid")
    if type(reuse_proven_equivalent_programs) is not bool:
        raise ExperimentalProcedureArchiveError(
            "composition_filter_equivalence_mode_invalid")
    if (type(equivalence_normalization_version) is not int
            or equivalence_normalization_version not in {1, 2}
            or (not reuse_proven_equivalent_programs
                and equivalence_normalization_version != 1)):
        raise ExperimentalProcedureArchiveError(
            "composition_filter_equivalence_version_invalid")
    search_semantic = {key: value for key, value in search_receipt.items()
        if key != "search_digest"}
    if (search_receipt.get("schema_version") not in {
            COMPOSITION_SEARCH_SCHEMA_VERSION,
                LEARNER_COMPOSITION_SEARCH_SCHEMA_VERSION,
                INDEXED_LEARNER_COMPOSITION_SEARCH_SCHEMA_VERSION}
            or search_receipt.get("search_digest") != _digest(search_semantic)
            or search_receipt.get("authority") is not False
            or search_receipt.get("applicability_established") is not False
            or search_receipt.get("persistent_write_performed") is not False):
        raise ExperimentalProcedureArchiveError("composition_filter_search_receipt_invalid")
    search_filter = search_receipt.get("filter")
    if (not isinstance(search_filter, Mapping)
            or search_filter.get("input_type") not in {"integer", "text", "sequence_text"}
            or search_filter.get("output_type") not in {"integer", "text", "sequence_text", "boolean"}
            or search_receipt.get("filter_digest") != _digest(search_filter)):
        raise ExperimentalProcedureArchiveError("composition_filter_search_types_invalid")
    target_context = _check_context(target_recurrence_context_id)
    if (not isinstance(labeled_examples, Sequence)
            or isinstance(labeled_examples, (str, bytes))
            or not 1 <= len(labeled_examples) <= 64):
        raise ExperimentalProcedureArchiveError("composition_filter_feedback_invalid")

    input_type = search_filter["input_type"]
    output_type = search_filter["output_type"]
    examples: list[dict[str, Any]] = []
    seen_inputs: set[bytes] = set()
    for row in labeled_examples:
        if (not isinstance(row, Mapping)
                or set(row) != {"input", "expected_output", "recurrence_context_id"}
                or row["recurrence_context_id"] != target_context):
            raise ExperimentalProcedureArchiveError("composition_filter_feedback_row_invalid")
        try:
            _type_of(row["input"], input_type)
            _type_of(row["expected_output"], output_type)
        except ExperimentalProcedureError as exc:
            raise ExperimentalProcedureArchiveError(
                "composition_filter_feedback_type_invalid") from exc
        encoded_input = _canonical(row["input"])
        if encoded_input in seen_inputs:
            raise ExperimentalProcedureArchiveError("composition_filter_feedback_repeated")
        seen_inputs.add(encoded_input)
        examples.append({"input": row["input"],
            "expected_output": row["expected_output"],
            "recurrence_context_id": target_context})

    if event_observer is not None:
        for index, row in enumerate(examples):
            event_observer("source_feedback_label", {
                "feedback_index": index,
                "input_digest": _digest(row["input"]),
                "expected_output_digest": _digest(row["expected_output"]),
                "recurrence_context_id": target_context,
            })

    candidate_ids = search_receipt.get("candidate_ids")
    candidate_digests = search_receipt.get("candidate_digests")
    if (not isinstance(candidate_ids, list)
            or not isinstance(candidate_digests, list)
            or len(candidate_ids) != len(candidates)
            or len(candidate_digests) != len(candidates)
            or type(search_receipt.get("candidate_count")) is not int
            or search_receipt.get("candidate_count") != len(candidates)):
        raise ExperimentalProcedureArchiveError("composition_filter_inventory_mismatch")
    if (any(not isinstance(item, str) or not item for item in candidate_ids)
            or any(not isinstance(item, str) or not item for item in candidate_digests)):
        raise ExperimentalProcedureArchiveError("composition_filter_inventory_invalid")
    if (len(set(candidate_ids)) != len(candidate_ids)
            or len(set(candidate_digests)) != len(candidate_digests)):
        raise ExperimentalProcedureArchiveError("composition_filter_inventory_repeated")

    survivors: list[dict[str, Any]] = []
    context_excluded = 0
    evaluated = 0
    example_evaluations = 0
    output_mismatches = 0
    execution_rejections: list[dict[str, str]] = []
    candidate_results: list[dict[str, Any]] = []
    equivalence_cache: dict[tuple[str, str, str], tuple[bool, bool,
        str | None]] = {}
    equivalence_reuse_count = 0
    verified_component_cache: dict[
        str, tuple[bytes, dict[str, Any], tuple[int, int, int]]
    ] = {}
    def component_complexity(skill: Mapping[str, Any]
            ) -> tuple[int, int, int]:
        procedures, operations = 1, len(skill["program"])
        nested_depth = 0
        for operation in skill["program"]:
            if operation["op"] == "procedure_call":
                child_procedures, child_operations, child_depth = (
                    component_complexity(operation["skill"]))
                procedures += child_procedures
                operations += child_operations
                nested_depth = max(nested_depth, child_depth + 1)
            elif operation["op"] == "sequence_map_text":
                operations += len(operation["program"])
                nested_depth = max(nested_depth, 1)
        return procedures, operations, nested_depth

    for index, candidate in enumerate(candidates):
        semantic = {key: value for key, value in candidate.items()
            if key != "candidate_digest"}
        candidate_digest = candidate.get("candidate_digest")
        if (candidate.get("candidate_id") != candidate_ids[index]
                or candidate_digest != candidate_digests[index]
                or candidate_digest != _digest(semantic)
                or candidate.get("schema_version") != "sentientos.experimental_procedure_composition:v1"
                or candidate.get("qualification_status") != "candidate"
                or candidate.get("authority") is not False
                or candidate.get("production_eligible") is not False
                or candidate.get("persistent_write_performed") is not False
                or candidate.get("input_type") != input_type
                or candidate.get("output_type") != output_type):
            raise ExperimentalProcedureArchiveError("composition_filter_candidate_binding_invalid")
        if _check_context(candidate.get("target_recurrence_context_id")) != target_context:
            context_excluded += 1
            candidate_results.append({"candidate_id": candidate["candidate_id"],
                "candidate_digest": candidate_digest, "status": "excluded_context"})
            continue
        evaluated += 1
        matched = True
        output_mismatch = False
        rejection_reason: str | None = None
        equivalence_key: tuple[str, str, str] | None = None
        try:
            raw_program = candidate["program"]
            component_ops = (raw_program if isinstance(raw_program, list)
                and len(raw_program) == 2
                and all(isinstance(op, Mapping)
                    and set(op) == {"op", "skill"}
                    and op.get("op") == "procedure_call"
                    for op in raw_program) else None)
            if component_ops is None:
                program = _validate_program(raw_program,
                    candidate["input_type"], candidate["output_type"])
            else:
                component_skills = []
                component_complexities = []
                for operation in component_ops:
                    raw_skill = operation["skill"]
                    if not isinstance(raw_skill, Mapping):
                        raise ExperimentalProcedureError(
                            "procedure_candidate_component_invalid")
                    raw_bytes = _canonical(raw_skill)
                    digest = raw_skill.get("skill_digest")
                    cached = (verified_component_cache.get(digest)
                        if isinstance(digest, str) else None)
                    if cached is not None and cached[0] == raw_bytes:
                        skill, complexity = cached[1], cached[2]
                    else:
                        skill = verify_experimental_procedure(raw_skill)
                        complexity = component_complexity(skill)
                        if isinstance(digest, str):
                            verified_component_cache[digest] = (
                                raw_bytes, skill, complexity)
                    if skill["qualification_status"] != "target_validated":
                        raise ExperimentalProcedureError(
                            "procedure_component_source_unqualified")
                    component_skills.append(skill)
                    component_complexities.append(complexity)
                if (component_skills[0]["output_type"]
                        != component_skills[1]["input_type"]
                        or component_skills[0]["input_type"] != input_type
                        or component_skills[1]["output_type"] != output_type):
                    raise ExperimentalProcedureError(
                        "procedure_type_boundary_mismatch")
                if (len(component_ops) > _MAX_PROGRAM
                        or 1 + max(item[2]
                            for item in component_complexities)
                            > _MAX_COMPOSITION_DEPTH
                        or sum(item[0] for item in component_complexities)
                            > _MAX_COMPOSITION_PROCEDURES
                        or len(component_ops) + sum(item[1]
                            for item in component_complexities)
                            > _MAX_COMPOSITION_OPERATIONS):
                    raise ExperimentalProcedureError(
                        "procedure_composition_size_exceeded")
                program = [{"op": "procedure_call", "skill": skill}
                    for skill in component_skills]
            component_skills = [op["skill"] for op in program
                if op["op"] == "procedure_call"]
            if component_skills and (
                    [skill["skill_digest"] for skill in component_skills]
                        != candidate.get("source_skill_digests")
                    or [skill["skill_id"] for skill in component_skills]
                        != candidate.get("source_skill_ids")
                    or [skill["recurrence_context_id"] for skill in component_skills]
                        != candidate.get("source_context_ids")):
                raise ExperimentalProcedureError(
                    "procedure_candidate_component_binding_mismatch")
        except ExperimentalProcedureError as exc:
            rejection_reason = str(exc)[:128]
            matched = False
        cached_outcome = None
        if matched and reuse_proven_equivalent_programs:
            normalized = normalize_candidate_program(program,
                normalization_version=equivalence_normalization_version)
            equivalence_key = (input_type, output_type,
                normalized["normalized_program_digest"])
            cached_outcome = equivalence_cache.get(equivalence_key)
        if cached_outcome is not None:
            equivalence_reuse_count += 1
            matched, output_mismatch, rejection_reason = cached_outcome
        else:
            for feedback_index, row in enumerate(examples if matched else ()):
                if event_observer is not None:
                    event_observer("candidate_example_evaluation", {
                        "candidate_digest": candidate_digest,
                        "feedback_index": feedback_index,
                    })
                example_evaluations += 1
                try:
                    observed = _execute_program(row["input"], program,
                        candidate["input_type"], candidate["output_type"])
                except ExperimentalProcedureError as exc:
                    rejection_reason = str(exc)[:128]
                    matched = False
                    break
                if _canonical(observed) != _canonical(row["expected_output"]):
                    output_mismatch = True
                    matched = False
                    break
            if equivalence_key is not None:
                equivalence_cache[equivalence_key] = (
                    matched, output_mismatch, rejection_reason)
        if output_mismatch:
            output_mismatches += 1
        if rejection_reason is not None:
            execution_rejections.append({"candidate_id": candidate["candidate_id"],
                "reason": rejection_reason})
        if matched:
            survivors.append(dict(candidate))
            candidate_results.append({"candidate_id": candidate["candidate_id"],
                "candidate_digest": candidate_digest, "status": "survived"})
        else:
            candidate_results.append({"candidate_id": candidate["candidate_id"],
                "candidate_digest": candidate_digest, "status": "eliminated"})

    feedback_semantic = [{"input_digest": _digest(row["input"]),
        "expected_output_digest": _digest(row["expected_output"]),
        "recurrence_context_id": target_context} for row in examples]
    distinct_program_digests = sorted({_program_digest(item["program"])
        for item in survivors})
    receipt_semantic = {
        "schema_version": (
            COMPOSITION_FILTER_EQUIVALENCE_V2_SCHEMA_VERSION
            if reuse_proven_equivalent_programs
                and equivalence_normalization_version == 2 else
            COMPOSITION_FILTER_EQUIVALENCE_SCHEMA_VERSION
            if reuse_proven_equivalent_programs else
            COMPOSITION_FILTER_SCHEMA_VERSION),
        "search_digest": search_receipt["search_digest"],
        "target_recurrence_context_id": target_context,
        "feedback_count": len(examples),
        "feedback_digest": _digest(feedback_semantic),
        "search_candidate_count": len(candidates),
        "context_excluded_candidate_count": context_excluded,
        "candidate_count_evaluated": evaluated,
        "candidate_example_evaluations": example_evaluations,
        **({"candidate_execution_reuse_count": equivalence_reuse_count,
            "equivalence_classes_executed": len(equivalence_cache)}
            if reuse_proven_equivalent_programs else {}),
        **({"equivalence_normalization_version": 2}
            if reuse_proven_equivalent_programs
                and equivalence_normalization_version == 2 else {}),
        "output_mismatch_count": output_mismatches,
        "execution_rejection_count": len(execution_rejections),
        "execution_rejections": execution_rejections,
        "survivor_candidate_ids": [item["candidate_id"] for item in survivors],
        "survivor_candidate_digests": [item["candidate_digest"] for item in survivors],
        "distinct_survivor_program_digests": distinct_program_digests,
        "candidate_outcomes": candidate_results,
        "scope": "exact_fit_to_released_labeled_examples_only",
        "qualification_status": "candidate",
        "authority": False,
        "applicability_established": False,
        "persistent_write_performed": False,
    }
    copied = [json.loads(_canonical(candidate)) for candidate in survivors]
    return copied, {**receipt_semantic,
        "filter_digest": _digest(receipt_semantic)}


def verify_experimental_procedure_composition_filter(
    receipt: Mapping[str, Any],
    *,
    search_receipt: Mapping[str, Any],
    candidates: Sequence[Mapping[str, Any]],
    survivors: Sequence[Mapping[str, Any]],
    target_recurrence_context_id: str,
    labeled_examples: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Recompute the feedback filter and verify its exact survivor receipt."""
    if (not isinstance(receipt, Mapping)
            or not isinstance(survivors, Sequence)
            or isinstance(survivors, (str, bytes))
            or any(not isinstance(candidate, Mapping) for candidate in survivors)):
        raise ExperimentalProcedureArchiveError("composition_filter_result_invalid")
    schema_version = receipt.get("schema_version")
    if schema_version not in {COMPOSITION_FILTER_SCHEMA_VERSION,
            COMPOSITION_FILTER_EQUIVALENCE_SCHEMA_VERSION,
            COMPOSITION_FILTER_EQUIVALENCE_V2_SCHEMA_VERSION}:
        raise ExperimentalProcedureArchiveError(
            "composition_filter_receipt_schema_invalid")
    reuse_equivalent = schema_version != COMPOSITION_FILTER_SCHEMA_VERSION
    normalization_version = (2 if schema_version
        == COMPOSITION_FILTER_EQUIVALENCE_V2_SCHEMA_VERSION else 1)
    expected_survivors, expected_receipt = filter_experimental_procedure_composition_candidates(
        search_receipt=search_receipt,
        candidates=candidates,
        target_recurrence_context_id=target_recurrence_context_id,
        labeled_examples=labeled_examples,
        reuse_proven_equivalent_programs=reuse_equivalent,
        equivalence_normalization_version=normalization_version,
    )
    if dict(receipt) != expected_receipt:
        raise ExperimentalProcedureArchiveError("composition_filter_receipt_mismatch")
    if [dict(item) for item in survivors] != expected_survivors:
        raise ExperimentalProcedureArchiveError("composition_filter_survivors_mismatch")
    return dict(receipt)


LEARNER_ARCHIVE_SCHEMA_VERSION = (
    "sentientos.experimental_learner_procedure_archive:v1")
LEARNER_SELECTION_SCHEMA_VERSION = (
    "sentientos.experimental_learner_procedure_selection:v1")


def build_learner_procedure_archive(*, archive_id: str,
        projections: Sequence[Mapping[str, Any]],
        source_protocol_digest: str,
        source_artifact_digests: Sequence[str] = (),
        version: int = 1) -> dict[str, Any]:
    """Build a learner-visible archive containing only unqualified projections."""
    archive_id = _check_identity(archive_id, "archive_id")
    source_protocol_digest = _check_digest(
        source_protocol_digest, "archive_source_protocol_digest_invalid")
    if type(version) is not int or not 1 <= version <= 1_000_000:
        raise ExperimentalProcedureArchiveError("archive_version_invalid")
    if (not isinstance(projections, Sequence)
            or isinstance(projections, (str, bytes))
            or not 1 <= len(projections) <= _MAX_ARCHIVE_SKILLS):
        raise ExperimentalProcedureArchiveError("archive_projections_invalid")
    if (not isinstance(source_artifact_digests, Sequence)
            or isinstance(source_artifact_digests, (str, bytes))
            or len(source_artifact_digests) > _MAX_SOURCE_DIGESTS):
        raise ExperimentalProcedureArchiveError("archive_source_digests_invalid")
    source_digests = sorted(_check_digest(item,
        "archive_source_digest_invalid") for item in source_artifact_digests)
    if len(source_digests) != len(set(source_digests)):
        raise ExperimentalProcedureArchiveError("archive_source_digest_repeated")
    checked = []
    seen_ids, seen_digests = set(), set()
    for raw in projections:
        projection = verify_experimental_procedure(raw)
        if projection["qualification_status"] != "candidate":
            raise ExperimentalProcedureArchiveError(
                "learner_archive_projection_not_candidate")
        if any(op["op"] == "procedure_call" for op in projection["program"]):
            raise ExperimentalProcedureArchiveError(
                "learner_archive_nested_qualified_procedure")
        if projection["skill_id"] in seen_ids or projection["skill_digest"] in seen_digests:
            raise ExperimentalProcedureArchiveError("archive_procedure_repeated")
        seen_ids.add(projection["skill_id"])
        seen_digests.add(projection["skill_digest"])
        checked.append(projection)
    checked.sort(key=lambda item: item["skill_id"])
    semantic = {
        "schema_version": LEARNER_ARCHIVE_SCHEMA_VERSION,
        "archive_id": archive_id,
        "version": version,
        "projections": checked,
        "source_protocol_digest": source_protocol_digest,
        "source_artifact_digests": source_digests,
        "qualification_claim": False,
        "authority": False,
        "production_eligible": False,
        "persistent_write_performed": False,
    }
    return {**semantic, "archive_digest": _digest(semantic)}


LEARNER_ARCHIVE_EXTENSION_SCHEMA_VERSION = (
    "sentientos.experimental_learner_procedure_archive_extension:v1")


def extend_learner_procedure_archive(
        *,
        archive: Mapping[str, Any],
        projections: Sequence[Mapping[str, Any]],
        source_protocol_digest: str,
        source_artifact_digests: Sequence[str] = (),
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Append new candidate projections while binding the prior archive.

    This creates an in-memory archive revision only. Existing learner
    projections are carried forward byte-for-byte after verification, and the
    previous archive digest is included in the new archive's source artifacts.
    It does not qualify a projection or write resident memory.
    """
    prior = verify_learner_procedure_archive(archive)
    if prior["version"] >= 1_000_000:
        raise ExperimentalProcedureArchiveError(
            "learner_archive_version_exhausted")
    if (not isinstance(projections, Sequence)
            or isinstance(projections, (str, bytes))
            or not projections):
        raise ExperimentalProcedureArchiveError(
            "learner_archive_extension_projections_invalid")
    if (not isinstance(source_artifact_digests, Sequence)
            or isinstance(source_artifact_digests, (str, bytes))):
        raise ExperimentalProcedureArchiveError(
            "archive_source_digests_invalid")
    prior_projections = prior["projections"]
    prior_digests = [item["skill_digest"] for item in prior_projections]
    added_digests = sorted(
        verify_experimental_procedure(item)["skill_digest"]
        for item in projections)
    if set(prior_digests) & set(added_digests):
        raise ExperimentalProcedureArchiveError(
            "learner_archive_extension_projection_repeated")
    updated = build_learner_procedure_archive(
        archive_id=prior["archive_id"],
        projections=[*prior_projections, *projections],
        source_protocol_digest=source_protocol_digest,
        source_artifact_digests=[
            *prior["source_artifact_digests"], prior["archive_digest"],
            *source_artifact_digests,
        ],
        version=prior["version"] + 1,
    )
    receipt_body = {
        "schema_version": LEARNER_ARCHIVE_EXTENSION_SCHEMA_VERSION,
        "previous_archive_digest": prior["archive_digest"],
        "updated_archive_digest": updated["archive_digest"],
        "archive_id": updated["archive_id"],
        "previous_version": prior["version"],
        "updated_version": updated["version"],
        "retained_projection_digests": sorted(prior_digests),
        "added_projection_digests": added_digests,
        "source_protocol_digest": updated["source_protocol_digest"],
        "qualification_claim": False,
        "authority": False,
        "persistent_write_performed": False,
    }
    return updated, {**receipt_body,
        "extension_digest": _digest(receipt_body)}


def verify_learner_procedure_archive_extension(
        *,
        receipt: Mapping[str, Any],
        prior_archive: Mapping[str, Any],
        updated_archive: Mapping[str, Any],
        added_projections: Sequence[Mapping[str, Any]],
        source_protocol_digest: str,
        source_artifact_digests: Sequence[str] = (),
) -> dict[str, Any]:
    """Recompute an append receipt and prove prior projections were retained."""
    expected_archive, expected_receipt = extend_learner_procedure_archive(
        archive=prior_archive,
        projections=added_projections,
        source_protocol_digest=source_protocol_digest,
        source_artifact_digests=source_artifact_digests,
    )
    if (not isinstance(updated_archive, Mapping)
            or dict(updated_archive) != expected_archive
            or not isinstance(receipt, Mapping)
            or dict(receipt) != expected_receipt):
        raise ExperimentalProcedureArchiveError(
            "learner_archive_extension_binding_invalid")
    return dict(expected_receipt)


LEARNER_ARCHIVE_CORRECTION_SCHEMA_VERSION = (
    "sentientos.experimental_learner_procedure_archive_correction:v2")


def correct_learner_procedure_archive_projection(
        *,
        archive: Mapping[str, Any],
        superseded_projection_digest: str,
        replacement_projection: Mapping[str, Any],
        source_protocol_digest: str,
        source_artifact_digests: Sequence[str] = (),
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Replace one unqualified projection while preserving unrelated skills.

    The replacement must keep the same skill ID, family, types, recurrence
    context, and increment the skill version by exactly one. The previous
    archive digest is retained as lineage. This revises a learner-facing
    candidate only; it does not assert that the replacement is correct.
    """
    prior = verify_learner_procedure_archive(archive)
    old_digest = _check_digest(
        superseded_projection_digest,
        "learner_archive_correction_source_digest_invalid")
    correction_projection_scans = 0
    correction_dependency_edges_checked = 0
    matches = []
    for item in prior["projections"]:
        correction_projection_scans += 1
        if item["skill_digest"] == old_digest:
            matches.append(item)
    if len(matches) != 1:
        raise ExperimentalProcedureArchiveError(
            "learner_archive_correction_source_not_unique")
    old = matches[0]
    replacement = verify_experimental_procedure(replacement_projection)
    if (replacement["qualification_status"] != "candidate"
            or any(op["op"] == "procedure_call"
                for op in replacement["program"])):
        raise ExperimentalProcedureArchiveError(
            "learner_archive_correction_replacement_invalid")
    if (replacement["skill_id"] != old["skill_id"]
            or replacement["version"] != old["version"] + 1
            or any(replacement[field] != old[field] for field in (
                "task_family_id", "input_type", "output_type",
                "recurrence_context_id"))):
        raise ExperimentalProcedureArchiveError(
            "learner_archive_correction_scope_mismatch")
    if (not isinstance(source_artifact_digests, Sequence)
            or isinstance(source_artifact_digests, (str, bytes))):
        raise ExperimentalProcedureArchiveError(
            "archive_source_digests_invalid")
    invalidated_digests = {old_digest}
    changed = True
    while changed:
        changed = False
        for projection in prior["projections"]:
            correction_projection_scans += 1
            digest = projection["skill_digest"]
            if digest in invalidated_digests:
                continue
            depends_on_invalidated = False
            for dependency_digest in projection["dependency_skill_digests"]:
                correction_dependency_edges_checked += 1
                if dependency_digest in invalidated_digests:
                    depends_on_invalidated = True
                    break
            if depends_on_invalidated:
                invalidated_digests.add(digest)
                changed = True
    invalidated_dependents = sorted(invalidated_digests - {old_digest})
    if invalidated_digests.intersection(
            replacement["dependency_skill_digests"]):
        raise ExperimentalProcedureArchiveError(
            "learner_archive_correction_replacement_depends_on_invalidated_projection")
    unaffected = []
    for item in prior["projections"]:
        correction_projection_scans += 1
        if item["skill_digest"] not in invalidated_digests:
            unaffected.append(item)
    updated = build_learner_procedure_archive(
        archive_id=prior["archive_id"],
        projections=[*unaffected, replacement],
        source_protocol_digest=source_protocol_digest,
        source_artifact_digests=[
            *prior["source_artifact_digests"], prior["archive_digest"],
            *source_artifact_digests,
        ],
        version=prior["version"] + 1,
    )
    body = {
        "schema_version": LEARNER_ARCHIVE_CORRECTION_SCHEMA_VERSION,
        "previous_archive_digest": prior["archive_digest"],
        "updated_archive_digest": updated["archive_digest"],
        "archive_id": updated["archive_id"],
        "previous_version": prior["version"],
        "updated_version": updated["version"],
        "superseded_projection_digest": old_digest,
        "replacement_projection_digest": replacement["skill_digest"],
        "invalidated_dependent_projection_digests": invalidated_dependents,
        "preserved_unrelated_projection_digests": sorted(
            item["skill_digest"] for item in unaffected),
        "correction_projection_scans": correction_projection_scans,
        "correction_dependency_edges_checked":
            correction_dependency_edges_checked,
        "correction_projections_rebuilt": len(updated["projections"]),
        "source_protocol_digest": updated["source_protocol_digest"],
        "qualification_claim": False,
        "applicability_established": False,
        "authority": False,
        "persistent_write_performed": False,
    }
    return updated, {**body, "correction_digest": _digest(body)}


def verify_learner_procedure_archive_correction(
        *,
        receipt: Mapping[str, Any],
        prior_archive: Mapping[str, Any],
        updated_archive: Mapping[str, Any],
        superseded_projection_digest: str,
        replacement_projection: Mapping[str, Any],
        source_protocol_digest: str,
        source_artifact_digests: Sequence[str] = (),
) -> dict[str, Any]:
    """Recompute a correction receipt and verify unrelated projections remain."""
    expected_archive, expected_receipt = correct_learner_procedure_archive_projection(
        archive=prior_archive,
        superseded_projection_digest=superseded_projection_digest,
        replacement_projection=replacement_projection,
        source_protocol_digest=source_protocol_digest,
        source_artifact_digests=source_artifact_digests,
    )
    if (not isinstance(updated_archive, Mapping)
            or dict(updated_archive) != expected_archive
            or not isinstance(receipt, Mapping)
            or dict(receipt) != expected_receipt):
        raise ExperimentalProcedureArchiveError(
            "learner_archive_correction_binding_invalid")
    return dict(expected_receipt)


def verify_learner_procedure_archive(
        archive: Mapping[str, Any]) -> dict[str, Any]:
    """Verify a candidate-only learner archive without qualification evidence."""
    if not isinstance(archive, Mapping):
        raise ExperimentalProcedureArchiveError("learner_archive_invalid")
    required = {"schema_version", "archive_id", "version", "projections",
        "source_protocol_digest", "source_artifact_digests",
        "qualification_claim", "authority", "production_eligible",
        "persistent_write_performed", "archive_digest"}
    if set(archive) != required:
        raise ExperimentalProcedureArchiveError("learner_archive_fields_invalid")
    semantic = {key: value for key, value in archive.items()
        if key != "archive_digest"}
    semantic_bytes = _canonical(semantic)
    archive_digest = archive.get("archive_digest")
    computed_digest = "sha256:" + hashlib.sha256(semantic_bytes).hexdigest()
    if (archive.get("schema_version") != LEARNER_ARCHIVE_SCHEMA_VERSION
            or archive_digest != computed_digest
            or archive.get("qualification_claim") is not False
            or archive.get("authority") is not False
            or archive.get("production_eligible") is not False
            or archive.get("persistent_write_performed") is not False):
        raise ExperimentalProcedureArchiveError(
            "learner_archive_digest_or_posture_invalid")
    _check_identity(semantic.get("archive_id"), "archive_id")
    _check_digest(semantic.get("source_protocol_digest"),
        "archive_source_protocol_digest_invalid")
    if (type(semantic.get("version")) is not int
            or not 1 <= semantic["version"] <= 1_000_000):
        raise ExperimentalProcedureArchiveError("archive_version_invalid")
    sources, projections = (semantic.get("source_artifact_digests"),
        semantic.get("projections"))
    if (not isinstance(sources, list) or len(sources) > _MAX_SOURCE_DIGESTS
            or not isinstance(projections, list)
            or not 1 <= len(projections) <= _MAX_ARCHIVE_SKILLS):
        raise ExperimentalProcedureArchiveError("learner_archive_contents_invalid")
    checked_sources = [_check_digest(item, "archive_source_digest_invalid")
        for item in sources]
    if checked_sources != sorted(set(checked_sources)):
        raise ExperimentalProcedureArchiveError("archive_source_digest_order_invalid")
    seen_ids, seen_digests = set(), set()
    previous_id = None
    for raw in projections:
        projection = verify_experimental_procedure(raw)
        if projection["qualification_status"] != "candidate":
            raise ExperimentalProcedureArchiveError(
                "learner_archive_projection_not_candidate")
        if any(op["op"] == "procedure_call" for op in projection["program"]):
            raise ExperimentalProcedureArchiveError(
                "learner_archive_nested_qualified_procedure")
        if (projection["skill_id"] in seen_ids
                or projection["skill_digest"] in seen_digests):
            raise ExperimentalProcedureArchiveError("archive_procedure_repeated")
        if previous_id is not None and projection["skill_id"] < previous_id:
            raise ExperimentalProcedureArchiveError(
                "learner_archive_projection_order_invalid")
        previous_id = projection["skill_id"]
        seen_ids.add(projection["skill_id"])
        seen_digests.add(projection["skill_digest"])
    return dict(archive)


def persist_experimental_procedure_archive(path: str | Path,
        archive: Mapping[str, Any]) -> dict[str, Any]:
    """Persist an immutable experiment archive; never writes resident memory."""
    verified = verify_experimental_procedure_archive(archive)
    return _persist_archive_file(path=path, archive=verified,
        archive_digest=verified["archive_digest"], archive_kind="qualified")


def load_experimental_procedure_archive(path: str | Path
        ) -> tuple[dict[str, Any], dict[str, Any]]:
    """Load and verify a qualified experiment archive from an immutable file."""
    archive = _read_archive_file(path, archive_kind="qualified")
    verified = verify_experimental_procedure_archive(archive)
    receipt = {"schema_version":
            "sentientos.experimental_procedure_archive_load:v1",
        "archive_kind": "qualified", "archive_digest": verified["archive_digest"],
        "resident_writeback_performed": False, "authority": False}
    return verified, receipt


def persist_learner_procedure_archive(path: str | Path,
        archive: Mapping[str, Any]) -> dict[str, Any]:
    """Persist an immutable candidate-only archive; never writes resident memory."""
    verified = verify_learner_procedure_archive(archive)
    return _persist_archive_file(path=path, archive=verified,
        archive_digest=verified["archive_digest"], archive_kind="learner_candidate")


def load_learner_procedure_archive(path: str | Path
        ) -> tuple[dict[str, Any], dict[str, Any]]:
    """Load and verify a candidate-only experiment archive from file."""
    archive = _read_archive_file(path, archive_kind="learner_candidate")
    verified = verify_learner_procedure_archive(archive)
    receipt = {"schema_version":
            "sentientos.experimental_procedure_archive_load:v1",
        "archive_kind": "learner_candidate", "archive_digest": verified["archive_digest"],
        "resident_writeback_performed": False, "authority": False}
    return verified, receipt


def select_learner_procedure_skills(*, archive: Mapping[str, Any],
        task_family_id: str, input_type: str, output_type: str,
        allowed_source_context_ids: Sequence[str] | None = None
        ) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Select candidate projections by typed metadata; no qualification is implied."""
    verified = verify_learner_procedure_archive(archive)
    task_family_id = _check_identity(task_family_id, "task_family_id")
    if input_type not in {"integer", "text", "sequence_text"}:
        raise ExperimentalProcedureArchiveError("archive_input_type_invalid")
    if output_type not in {"integer", "text", "sequence_text", "boolean"}:
        raise ExperimentalProcedureArchiveError("archive_output_type_invalid")
    allowed_contexts = None
    if allowed_source_context_ids is not None:
        if (not isinstance(allowed_source_context_ids, Sequence)
                or isinstance(allowed_source_context_ids, (str, bytes))):
            raise ExperimentalProcedureArchiveError(
                "archive_context_allowlist_invalid")
        allowed_contexts = sorted({_check_context(item)
            for item in allowed_source_context_ids})
    selected = [projection for projection in verified["projections"]
        if projection["task_family_id"] == task_family_id
        and projection["input_type"] == input_type
        and projection["output_type"] == output_type
        and (allowed_contexts is None
            or projection["recurrence_context_id"] in allowed_contexts)]
    filter_semantic = {
        "task_family_id": task_family_id,
        "input_type": input_type,
        "output_type": output_type,
        "allowed_source_context_ids": allowed_contexts,
    }
    receipt_semantic = {
        "schema_version": LEARNER_SELECTION_SCHEMA_VERSION,
        "archive_digest": verified["archive_digest"],
        "filter": filter_semantic,
        "filter_digest": _digest(filter_semantic),
        "selected_skill_ids": [item["skill_id"] for item in selected],
        "selected_skill_digests": [item["skill_digest"] for item in selected],
        "selected_count": len(selected),
        "qualification_claim": False,
        "authority": False,
        "persistent_write_performed": False,
    }
    copied = [json.loads(_canonical(item)) for item in selected]
    return copied, {**receipt_semantic,
        "selection_digest": _digest(receipt_semantic)}
PREDICTION_SCHEMA_VERSION = (
    "sentientos.experimental_learner_procedure_prediction:v1")


def predict_learner_procedure_skills(
        *,
        archive: Mapping[str, Any],
        task_family_id: str,
        input_type: str,
        output_type: str,
        input_value: Any,
        allowed_source_context_ids: Sequence[str] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Record what each selected candidate predicts without deciding applicability.

    Every candidate is executed independently. Conflicting predictions remain
    visible as a conflict; consensus does not establish that the rules apply.
    This function has no production or persistent-memory effect.
    """
    _type_of(input_value, input_type)
    selected, selection = select_learner_procedure_skills(
        archive=archive,
        task_family_id=task_family_id,
        input_type=input_type,
        output_type=output_type,
        allowed_source_context_ids=allowed_source_context_ids,
    )
    predictions = [{
        "skill_id": skill["skill_id"],
        "skill_digest": skill["skill_digest"],
        "recurrence_context_id": skill["recurrence_context_id"],
        "predicted_output": execute_experimental_procedure(skill, input_value),
    } for skill in selected]
    distinct_outputs = {_canonical(item["predicted_output"])
        for item in predictions}
    status = ("no_candidate" if not predictions else
        "output_consensus" if len(distinct_outputs) == 1 else
        "output_conflict")
    body = {
        "schema_version": PREDICTION_SCHEMA_VERSION,
        "archive_digest": selection["archive_digest"],
        "selection_digest": selection["selection_digest"],
        "input_type": input_type,
        "input_digest": _digest({"input_type": input_type, "value": input_value}),
        "predictions": predictions,
        "prediction_count": len(predictions),
        "distinct_output_count": len(distinct_outputs),
        "status": status,
        "applicability_assessed": False,
        "application_selected": False,
        "authority": False,
        "persistent_write_performed": False,
    }
    return predictions, {**body, "prediction_digest": _digest(body)}


def verify_learner_procedure_predictions(
        *,
        predictions: Sequence[Mapping[str, Any]],
        receipt: Mapping[str, Any],
        archive: Mapping[str, Any],
        task_family_id: str,
        input_type: str,
        output_type: str,
        input_value: Any,
        allowed_source_context_ids: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Recompute candidate outputs and verify no applicability decision was made."""
    expected_predictions, expected_receipt = predict_learner_procedure_skills(
        archive=archive,
        task_family_id=task_family_id,
        input_type=input_type,
        output_type=output_type,
        input_value=input_value,
        allowed_source_context_ids=allowed_source_context_ids,
    )
    if (not isinstance(predictions, Sequence)
            or isinstance(predictions, (str, bytes))
            or [dict(item) for item in predictions] != expected_predictions
            or not isinstance(receipt, Mapping)
            or dict(receipt) != expected_receipt):
        raise ExperimentalProcedureArchiveError(
            "learner_procedure_prediction_binding_invalid")
    return dict(expected_receipt)
