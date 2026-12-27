"""Verify a completed prior run as provenance for typed-sequence candidates.

This is an evidence check only. It does not freeze a target cohort, publish a
library inventory, or establish that an archived procedure applies to any new
task. Every candidate still needs fresh target acquisition and qualification.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from typing import Any

from sentientos.experimental_procedural_skill_archive import (
    verify_experimental_procedure_archive,
)
from tools.boolean_procedure_cycle_library import (
    build_cycle_library_candidate_inventory,
)


_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_ARCHIVE_SELECTOR = re.compile(r"[a-z][a-z0-9_]{0,31}\Z")
_SCHEMA = "sentientos.typed_sequence_external_source_evidence:v1"


class TypedSequenceExternalSourceError(ValueError):
    """A saved archive is not sufficiently bound to its prior CPU run."""


def _canonical_digest(value: Mapping[str, Any], *, field: str) -> str:
    semantic = {key: item for key, item in value.items() if key != field}
    raw = json.dumps(semantic, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _file_digest(value: Any, *, label: str) -> str:
    if not isinstance(value, str) or _DIGEST.fullmatch(value) is None:
        raise TypedSequenceExternalSourceError(
            f"typed_sequence_external_{label}_digest_invalid")
    return value


def _verify_typed_sequence_external_source(*, archive: Mapping[str, Any],
        protocol: Mapping[str, Any], run_results: Mapping[str, Any],
        run_receipt: Mapping[str, Any], archive_file_sha256: str,
        results_file_sha256: str, archive_selector: str = "warm"
        ) -> dict[str, Any]:
    """Verify a prior CPU run and its qualified text-to-text source archive.

    The input mappings are custodian-side evidence. The returned packet only
    contains digests, counts, fixed boolean claims, and a candidate inventory
    digest. It excludes procedures, examples, answers, and raw receipts.
    """
    if (not all(isinstance(value, Mapping) for value in
            (archive, protocol, run_results, run_receipt))
            or not isinstance(archive_selector, str)
            or _ARCHIVE_SELECTOR.fullmatch(archive_selector) is None):
        raise TypedSequenceExternalSourceError(
            "typed_sequence_external_source_input_invalid")

    try:
        checked_archive = verify_experimental_procedure_archive(archive)
    except Exception as exc:
        raise TypedSequenceExternalSourceError(
            "typed_sequence_external_archive_invalid") from exc

    protocol_digest = _file_digest(protocol.get("protocol_digest"),
        label="protocol")
    results_digest = _file_digest(run_results.get("results_digest"),
        label="results")
    receipt_digest = _file_digest(run_receipt.get("receipt_digest"),
        label="receipt")
    archive_file_sha256 = _file_digest(archive_file_sha256,
        label="archive_file")
    results_file_sha256 = _file_digest(results_file_sha256,
        label="results_file")

    if (_canonical_digest(protocol, field="protocol_digest")
            != protocol_digest
            or _canonical_digest(run_results, field="results_digest")
                != results_digest
            or _canonical_digest(run_receipt, field="receipt_digest")
                != receipt_digest):
        raise TypedSequenceExternalSourceError(
            "typed_sequence_external_self_digest_mismatch")
    if (run_receipt.get("schema_version")
            != "sentientos.acquired_conditional_depth3_run_receipt:v1"
            or run_results.get("schema_version")
                != "sentientos.acquired_conditional_depth3_run_results:v1"
            or protocol.get("schema_version")
                != "sentientos.acquired_conditional_depth3_protocol:v1"
            or run_receipt.get("complete") is not True
            or run_receipt.get("protocol_digest") != protocol_digest
            or run_results.get("protocol_digest") != protocol_digest
            or checked_archive.get("source_protocol_digest") != protocol_digest
            or not isinstance(protocol.get("experiment_id"), str)
            or run_receipt.get("experiment_id") != protocol.get("experiment_id")
            or run_results.get("experiment_id") != protocol.get("experiment_id")):
        raise TypedSequenceExternalSourceError(
            "typed_sequence_external_run_binding_invalid")

    for label, record in (("protocol", protocol),
            ("results", run_results), ("receipt", run_receipt)):
        if (record.get("cuda_used") is not False
                or (label != "protocol"
                    and record.get("model_inference") is not False)):
            raise TypedSequenceExternalSourceError(
                "typed_sequence_external_non_cpu_run")
    if (run_receipt.get("answer_key_opened") is not False
            or run_results.get("answer_key_opened") is not False
            or run_receipt.get("heldout_values_read") is not False
            or run_results.get("heldout_values_read") is not False):
        raise TypedSequenceExternalSourceError(
            "typed_sequence_external_answer_boundary_invalid")

    if (run_receipt.get("results_digest") != results_digest
            or run_receipt.get("results_sha256") != results_file_sha256):
        raise TypedSequenceExternalSourceError(
            "typed_sequence_external_results_binding_invalid")

    archive_field = f"{archive_selector}_digest"
    archive_sha_field = f"{archive_selector}_sha256"
    for record in (run_results, run_receipt):
        bindings = record.get("source_archives")
        if (not isinstance(bindings, Mapping)
                or bindings.get(archive_field) != checked_archive["archive_digest"]
                or bindings.get(archive_sha_field) != archive_file_sha256):
            raise TypedSequenceExternalSourceError(
                "typed_sequence_external_archive_not_in_run")

    source_acquisition = run_results.get("source_acquisition")
    source_count = run_receipt.get("source_count")
    if (not isinstance(source_acquisition, list)
            or type(source_count) is not int
            or source_count != len(source_acquisition)
            or any(not isinstance(row, Mapping)
                or row.get("qualification_passed") is not True
                or row.get("status") != "selected_unique"
                or type(row.get("labels_used")) is not int
                or row["labels_used"] < 0
                or type(row.get("qualification_rows")) is not int
                or row["qualification_rows"] < 1
                for row in source_acquisition)):
        raise TypedSequenceExternalSourceError(
            "typed_sequence_external_source_acquisition_invalid")

    inventory = build_cycle_library_candidate_inventory(
        archive=checked_archive,
        expected_archive_digest=checked_archive["archive_digest"],
        input_type="text", output_type="text")
    shapes = [row.get("candidate_program")
        for row in inventory["candidates"]]
    one_step_count = sum(1 for program in shapes
        if isinstance(program, list) and len(program) == 1
        and program[0].get("op") == "text_replace_after_token")
    two_step_count = sum(1 for program in shapes
        if isinstance(program, list) and len(program) == 2
        and program[0].get("op") == "text_replace_after_token"
        and program[1].get("op") in {"text_suffix", "text_replace_after_token"})
    if not one_step_count or not two_step_count:
        raise TypedSequenceExternalSourceError(
            "typed_sequence_external_required_shapes_missing")

    semantic = {
        "schema_version": _SCHEMA,
        "experiment_id": protocol["experiment_id"],
        "protocol_digest": protocol_digest,
        "run_receipt_digest": receipt_digest,
        "run_results_digest": results_digest,
        "archive_digest": checked_archive["archive_digest"],
        "archive_file_sha256": archive_file_sha256,
        "results_file_sha256": results_file_sha256,
        "archive_selector": archive_selector,
        "candidate_inventory_digest": inventory["inventory_digest"],
        "candidate_count": inventory["candidate_count"],
        "one_step_conditional_rewrite_count": one_step_count,
        "two_step_conditional_rewrite_count": two_step_count,
        "source_task_count": source_count,
        "historical_process_cost_complete": False,
        "production_eligible": checked_archive.get("production_eligible"),
        "fresh_target_qualification_required": True,
        "model_inference": False,
        "cuda_used": False,
        "authority": False,
    }
    evidence_digest = "sha256:" + hashlib.sha256(json.dumps(semantic,
        sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        allow_nan=False).encode("utf-8")).hexdigest()
    return {**semantic, "evidence_digest": evidence_digest}


def _decode_evidence(raw: bytes, *, label: str) -> dict[str, Any]:
    if not isinstance(raw, bytes) or not raw or len(raw) > 32 * 1024 * 1024:
        raise TypedSequenceExternalSourceError(
            f"typed_sequence_external_{label}_size_invalid")

    def closed_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate field")
            result[key] = value
        return result

    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=closed_object)
    except (UnicodeError, ValueError, json.JSONDecodeError) as exc:
        raise TypedSequenceExternalSourceError(
            f"typed_sequence_external_{label}_invalid") from exc
    if not isinstance(value, dict):
        raise TypedSequenceExternalSourceError(
            f"typed_sequence_external_{label}_invalid")
    return value


def verify_typed_sequence_external_source(*, archive_bytes: bytes,
        protocol_bytes: bytes, run_results_bytes: bytes,
        run_receipt_bytes: bytes, archive_selector: str = "warm"
        ) -> dict[str, Any]:
    """Verify exact bytes of a prior CPU run and its qualified source archive.

    Callers must obtain these bytes from custody-checked regular files. The
    returned packet excludes procedures, examples, answers, and raw receipts.
    """
    archive = _decode_evidence(archive_bytes, label="archive")
    protocol = _decode_evidence(protocol_bytes, label="protocol")
    run_results = _decode_evidence(run_results_bytes, label="results")
    run_receipt = _decode_evidence(run_receipt_bytes, label="receipt")
    archive_file_sha256 = "sha256:" + hashlib.sha256(archive_bytes).hexdigest()
    results_file_sha256 = "sha256:" + hashlib.sha256(
        run_results_bytes).hexdigest()
    return _verify_typed_sequence_external_source(archive=archive,
        protocol=protocol, run_results=run_results,
        run_receipt=run_receipt, archive_file_sha256=archive_file_sha256,
        results_file_sha256=results_file_sha256,
        archive_selector=archive_selector)
