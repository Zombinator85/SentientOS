"""Answer-free feedback attribution for experimental strategy outcomes.

This module binds the feedback-label count in a strategy outcome to an
independently verified, per-replay event trace. It does not run acquisition,
score a procedure, or grant runtime authority.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

from work.acquisition_strategy_history_ablation import (
    build_acquisition_strategy_outcome_record,
    select_experiment_acquisition_strategy,
    verify_acquisition_strategy_outcome_record,
)


_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")
_TRACE_SCHEMA = "sentientos.strategy_feedback_trace:v1"
_EXECUTION_SCHEMA = "sentientos.strategy_execution_receipt:v1"
_QUALIFICATION_SCORE_SCHEMA = "sentientos.strategy_qualification_score_receipt:v1"
_ATTRIBUTION_SCHEMA = "sentientos.strategy_feedback_attribution:v1"
_TRACE_EVIDENCE_TYPE = "verified_strategy_feedback_trace"
_EXECUTION_EVIDENCE_TYPE = "verified_strategy_execution_receipt"
_EVENT_KINDS = {
    "pair_evaluation",
    "candidate_example_evaluation",
    "source_feedback_label",
    "selection_work_unit",
    "history_prefix_recheck",
    "qualification",
}
_COST_EVENT_FIELDS = {
    "pair_evaluation": "pair_evaluations",
    "candidate_example_evaluation": "candidate_example_evaluations",
    "source_feedback_label": "feedback_label_count",
    "selection_work_unit": "selection_work_units",
}


class StrategyFeedbackEventCapture:
    """Collect strict, answer-free observer events for external custody.

    The captured payload is not itself an independently verified receipt. A
    custody implementation must persist it and return an evidence reference
    whose verifier independently checks the exact payload digest and bindings.
    """

    def __init__(self, *, maximum_events: int = 100_000) -> None:
        if type(maximum_events) is not int or maximum_events < 1:
            raise ValueError("strategy_feedback_event_capture_limit_invalid")
        self._maximum_events = maximum_events
        self._records: list[dict[str, Any]] = []

    def __call__(self, event_kind: str, details: Mapping[str, Any]) -> None:
        if (not isinstance(event_kind, str) or event_kind not in _EVENT_KINDS
                or not isinstance(details, Mapping)):
            raise ValueError("strategy_feedback_event_capture_input_invalid")
        if len(self._records) >= self._maximum_events:
            raise ValueError("strategy_feedback_event_capture_limit_exceeded")
        data = dict(details)
        if event_kind == "pair_evaluation":
            valid = (set(data) == {"pair_index", "first_skill_digest",
                    "second_skill_digest"}
                and type(data.get("pair_index")) is int
                and data["pair_index"] >= 0
                and _valid_digest(data.get("first_skill_digest"))
                and _valid_digest(data.get("second_skill_digest")))
        elif event_kind == "candidate_example_evaluation":
            valid = (set(data) == {"candidate_digest", "feedback_index"}
                and _valid_digest(data.get("candidate_digest"))
                and type(data.get("feedback_index")) is int
                and data["feedback_index"] >= 0)
        elif event_kind == "source_feedback_label":
            valid = (set(data) == {"feedback_index", "input_digest",
                    "expected_output_digest", "recurrence_context_id"}
                and type(data.get("feedback_index")) is int
                and data["feedback_index"] >= 0
                and _valid_digest(data.get("input_digest"))
                and _valid_digest(data.get("expected_output_digest"))
                and isinstance(data.get("recurrence_context_id"), str)
                and re.fullmatch(r"ctx_[0-9a-f]{64}",
                    data["recurrence_context_id"]) is not None)
        elif event_kind == "history_prefix_recheck":
            valid = (set(data) == {"prefix_digest", "bundle_count",
                    "elapsed_ns"}
                and _valid_digest(data.get("prefix_digest"))
                and type(data.get("bundle_count")) is int
                and data["bundle_count"] >= 0
                and type(data.get("elapsed_ns")) is int
                and data["elapsed_ns"] >= 0)
        elif event_kind == "selection_work_unit":
            if data.get("work_kind") in {
                    "verified_history_outcome",
                    "verified_permission_inventory"}:
                valid = (set(data) == {"work_kind", "record_digest"}
                    and _valid_digest(data.get("record_digest")))
            elif data.get("work_kind") == "constructed_strategy_estimate":
                valid = (set(data) == {"work_kind",
                        "strategy_revision_digest", "observation_count"}
                    and _valid_digest(data.get("strategy_revision_digest"))
                    and type(data.get("observation_count")) is int
                    and data["observation_count"] >= 2)
            else:
                valid = False
        else:  # qualification
            valid = (set(data) == {"program_digest", "target_task_digest",
                    "qualification_evidence_digest",
                    "qualification_probe_count"}
                and _valid_digest(data.get("program_digest"))
                and _valid_digest(data.get("target_task_digest"))
                and _valid_digest(data.get("qualification_evidence_digest"))
                and type(data.get("qualification_probe_count")) is int
                and data["qualification_probe_count"] > 0)
        if not valid:
            raise ValueError("strategy_feedback_event_capture_detail_invalid")
        index = len(self._records)
        semantic = {"event_index": index, "event_kind": event_kind,
            "details": data}
        self._records.append({**semantic,
            "event_digest": _digest(semantic)})

    def event_rows(self) -> list[dict[str, Any]]:
        return [{"event_index": row["event_index"],
            "event_digest": row["event_digest"],
            "event_kind": row["event_kind"], "occurred": True}
            for row in self._records]

    def evidence_payload(self) -> dict[str, Any]:
        records = json.loads(_canonical(self._records))
        rows = self.event_rows()
        semantic = {"schema_version":
                "sentientos.strategy_feedback_observed_events:v1",
            "event_records": records, "event_rows": rows,
            "event_rows_digest": _digest(rows),
            "answer_values_recorded": False,
            "heldout_answers_accessed": False}
        return {**semantic, "payload_digest": _digest(semantic)}


def verify_strategy_feedback_event_capture_payload(
        payload: Mapping[str, Any]) -> dict[str, Any]:
    """Recompute a persisted answer-free observer payload before custody use."""
    expected_keys = {"schema_version", "event_records", "event_rows",
        "event_rows_digest", "answer_values_recorded",
        "heldout_answers_accessed", "payload_digest"}
    if (not isinstance(payload, Mapping) or set(payload) != expected_keys
            or payload.get("schema_version")
                != "sentientos.strategy_feedback_observed_events:v1"
            or not isinstance(payload.get("event_records"), list)
            or not isinstance(payload.get("event_rows"), list)
            or payload.get("answer_values_recorded") is not False
            or payload.get("heldout_answers_accessed") is not False
            or not _valid_digest(payload.get("event_rows_digest"))
            or not _valid_digest(payload.get("payload_digest"))):
        raise ValueError("strategy_feedback_event_capture_payload_invalid")
    records = payload["event_records"]
    replay = StrategyFeedbackEventCapture(maximum_events=max(1, len(records)))
    for index, record in enumerate(records):
        if (not isinstance(record, Mapping)
                or set(record) != {"event_index", "event_kind", "details",
                    "event_digest"}
                or record.get("event_index") != index
                or not _valid_digest(record.get("event_digest"))):
            raise ValueError("strategy_feedback_event_capture_record_invalid")
        replay(record["event_kind"], record["details"])
        if replay._records[-1]["event_digest"] != record["event_digest"]:
            raise ValueError("strategy_feedback_event_capture_digest_mismatch")
    expected = replay.evidence_payload()
    if dict(payload) != expected:
        raise ValueError("strategy_feedback_event_capture_payload_mismatch")
    return expected


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _valid_digest(value: Any) -> bool:
    return isinstance(value, str) and _DIGEST.fullmatch(value) is not None


def _valid_evidence_ref(value: Any) -> bool:
    return (isinstance(value, Mapping)
        and set(value) == {"evidence_id", "evidence_digest", "evidence_type"}
        and value.get("evidence_type") == _TRACE_EVIDENCE_TYPE
        and isinstance(value.get("evidence_id"), str)
        and _IDENTIFIER.fullmatch(value["evidence_id"]) is not None
        and _valid_digest(value.get("evidence_digest")))


def _proof_matches(proof: Any, evidence_ref: Mapping[str, Any],
        bindings: Mapping[str, Any]) -> bool:
    return (isinstance(proof, Mapping)
        and set(proof) == {"evidence_id", "evidence_digest", "verified",
            "bindings"}
        and proof.get("evidence_id") == evidence_ref.get("evidence_id")
        and proof.get("evidence_digest") == evidence_ref.get("evidence_digest")
        and proof.get("verified") is True
        and proof.get("bindings") == dict(bindings))


def _validated_event_rows(event_rows: Any) -> tuple[list[dict[str, Any]], int]:
    if not isinstance(event_rows, Sequence) or isinstance(
            event_rows, (str, bytes, bytearray)):
        raise ValueError("strategy_feedback_trace_events_invalid")
    clean: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, row in enumerate(event_rows):
        if (not isinstance(row, Mapping)
                or set(row) != {"event_index", "event_digest", "event_kind",
                    "occurred"}
                or type(row.get("event_index")) is not int
                or row.get("event_index") != index
                or not _valid_digest(row.get("event_digest"))
                or row["event_digest"] in seen
                or row.get("event_kind") not in _EVENT_KINDS
                or type(row.get("occurred")) is not bool):
            raise ValueError("strategy_feedback_trace_event_invalid")
        seen.add(row["event_digest"])
        clean.append({
            "event_index": index,
            "event_digest": row["event_digest"],
            "event_kind": row["event_kind"],
            "occurred": row["occurred"],
        })
    return clean, sum(row["event_kind"] == "source_feedback_label"
        and row["occurred"] for row in clean)


def _event_cost_counts(event_rows: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    return {field: sum(row["event_kind"] == kind and row["occurred"]
        for row in event_rows) for kind, field in _COST_EVENT_FIELDS.items()}


def build_strategy_feedback_trace_receipt(*, record_id: str,
        strategy_id: str, strategy_revision_digest: str,
        source_task_digest: str, task_profile_digest: str,
        procedure_archive_digest: str, event_rows: Sequence[Mapping[str, Any]],
        evidence_ref: Mapping[str, Any], evidence_verifier: Any
        ) -> dict[str, Any]:
    """Derive a feedback count from a verified answer-free replay trace.

    Each occurring ``source_feedback_label`` row counts as one label. The
    evidence verifier must independently bind the row digest and count to the
    runner's saved trace; callers cannot establish that by constructing this
    receipt alone.
    """
    if (not isinstance(record_id, str)
            or _IDENTIFIER.fullmatch(record_id) is None
            or not isinstance(strategy_id, str)
            or _IDENTIFIER.fullmatch(strategy_id) is None
            or any(not _valid_digest(value) for value in (
                strategy_revision_digest, source_task_digest,
                task_profile_digest, procedure_archive_digest))
            or not _valid_evidence_ref(evidence_ref)
            or not callable(evidence_verifier)):
        raise ValueError("strategy_feedback_trace_input_invalid")
    clean_rows, feedback_count = _validated_event_rows(event_rows)
    cost_counts = _event_cost_counts(clean_rows)
    semantic = {
        "schema_version": _TRACE_SCHEMA,
        "record_id": record_id,
        "strategy_id": strategy_id,
        "strategy_revision_digest": strategy_revision_digest,
        "source_task_digest": source_task_digest,
        "task_profile_digest": task_profile_digest,
        "procedure_archive_digest": procedure_archive_digest,
        "event_count": len(clean_rows),
        "feedback_label_count": feedback_count,
        "cost_counts": cost_counts,
        "event_rows": clean_rows,
        "event_rows_digest": _digest(clean_rows),
        "evidence_ref": dict(evidence_ref),
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    receipt = {**semantic, "record_digest": _digest(semantic)}
    bindings = {key: receipt[key] for key in (
        "record_id", "strategy_id", "strategy_revision_digest",
        "source_task_digest", "task_profile_digest",
        "procedure_archive_digest", "event_count", "feedback_label_count",
        "event_rows_digest", "cost_counts")}
    proof = evidence_verifier(evidence_ref=dict(evidence_ref),
        expected_bindings=bindings)
    if not _proof_matches(proof, evidence_ref, bindings):
        raise ValueError("strategy_feedback_trace_unverified")
    return receipt


def verify_strategy_feedback_trace_receipt(*, receipt: Mapping[str, Any],
        evidence_verifier: Any) -> dict[str, Any]:
    """Recompute the trace digest/count and recheck its external evidence."""
    expected_keys = {
        "schema_version", "record_id", "strategy_id",
        "strategy_revision_digest", "source_task_digest",
        "task_profile_digest", "procedure_archive_digest", "event_count",
        "feedback_label_count", "event_rows", "event_rows_digest",
        "cost_counts",
        "evidence_ref", "answer_values_recorded",
        "heldout_answers_accessed", "authority", "record_digest",
    }
    if (not isinstance(receipt, Mapping) or set(receipt) != expected_keys
            or receipt.get("schema_version") != _TRACE_SCHEMA
            or not isinstance(receipt.get("record_id"), str)
            or _IDENTIFIER.fullmatch(receipt["record_id"]) is None
            or not isinstance(receipt.get("strategy_id"), str)
            or _IDENTIFIER.fullmatch(receipt["strategy_id"]) is None
            or any(not _valid_digest(receipt.get(key)) for key in (
                "strategy_revision_digest", "source_task_digest",
                "task_profile_digest", "procedure_archive_digest"))
            or type(receipt.get("event_count")) is not int
            or type(receipt.get("feedback_label_count")) is not int
            or receipt["event_count"] < 0
            or receipt["feedback_label_count"] < 0
            or not isinstance(receipt.get("cost_counts"), Mapping)
            or set(receipt["cost_counts"]) != set(_COST_EVENT_FIELDS.values())
            or any(type(value) is not int or value < 0
                for value in receipt["cost_counts"].values())
            or not _valid_digest(receipt.get("event_rows_digest"))
            or not _valid_digest(receipt.get("record_digest"))
            or receipt.get("answer_values_recorded") is not False
            or receipt.get("heldout_answers_accessed") is not False
            or receipt.get("authority") is not False
            or not _valid_evidence_ref(receipt.get("evidence_ref"))
            or not callable(evidence_verifier)):
        raise ValueError("strategy_feedback_trace_receipt_invalid")
    clean_rows, feedback_count = _validated_event_rows(receipt.get("event_rows"))
    semantic = {key: receipt[key] for key in expected_keys if key != "record_digest"}
    if (clean_rows != receipt["event_rows"]
            or receipt.get("event_count") != len(clean_rows)
            or receipt.get("feedback_label_count") != feedback_count
            or dict(receipt["cost_counts"]) != _event_cost_counts(clean_rows)
            or receipt.get("event_rows_digest") != _digest(clean_rows)
            or receipt.get("record_digest") != _digest(semantic)):
        raise ValueError("strategy_feedback_trace_receipt_digest_mismatch")
    bindings = {key: receipt[key] for key in (
        "record_id", "strategy_id", "strategy_revision_digest",
        "source_task_digest", "task_profile_digest",
        "procedure_archive_digest", "event_count", "feedback_label_count",
        "event_rows_digest", "cost_counts")}
    proof = evidence_verifier(evidence_ref=dict(receipt["evidence_ref"]),
        expected_bindings=bindings)
    if not _proof_matches(proof, receipt["evidence_ref"], bindings):
        raise ValueError("strategy_feedback_trace_unverified")
    return dict(receipt)


def _valid_execution_evidence_ref(value: Any) -> bool:
    return (isinstance(value, Mapping)
        and set(value) == {"evidence_id", "evidence_digest", "evidence_type"}
        and value.get("evidence_type") == _EXECUTION_EVIDENCE_TYPE
        and isinstance(value.get("evidence_id"), str)
        and _IDENTIFIER.fullmatch(value["evidence_id"]) is not None
        and _valid_digest(value.get("evidence_digest")))


def build_strategy_execution_receipt(*, record_id: str, strategy_id: str,
        strategy_revision_digest: str, source_task_digest: str,
        task_profile_digest: str, procedure_archive_digest: str,
        event_rows_digest: str, elapsed_ns: int, peak_memory_bytes: int,
        evidence_ref: Mapping[str, Any], evidence_verifier: Any
        ) -> dict[str, Any]:
    """Bind resource measurements to one replay and its completed event trace."""
    if (not isinstance(record_id, str)
            or _IDENTIFIER.fullmatch(record_id) is None
            or not isinstance(strategy_id, str)
            or _IDENTIFIER.fullmatch(strategy_id) is None
            or any(not _valid_digest(value) for value in (
                strategy_revision_digest, source_task_digest,
                task_profile_digest, procedure_archive_digest,
                event_rows_digest))
            or type(elapsed_ns) is not int or elapsed_ns < 0
            or type(peak_memory_bytes) is not int or peak_memory_bytes < 0
            or not _valid_execution_evidence_ref(evidence_ref)
            or not callable(evidence_verifier)):
        raise ValueError("strategy_execution_receipt_input_invalid")
    semantic = {
        "schema_version": _EXECUTION_SCHEMA,
        "record_id": record_id,
        "strategy_id": strategy_id,
        "strategy_revision_digest": strategy_revision_digest,
        "source_task_digest": source_task_digest,
        "task_profile_digest": task_profile_digest,
        "procedure_archive_digest": procedure_archive_digest,
        "event_rows_digest": event_rows_digest,
        "elapsed_ns": elapsed_ns,
        "peak_memory_bytes": peak_memory_bytes,
        "evidence_ref": dict(evidence_ref),
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    receipt = {**semantic, "record_digest": _digest(semantic)}
    bindings = {key: receipt[key] for key in (
        "record_id", "strategy_id", "strategy_revision_digest",
        "source_task_digest", "task_profile_digest",
        "procedure_archive_digest", "event_rows_digest", "elapsed_ns",
        "peak_memory_bytes")}
    proof = evidence_verifier(evidence_ref=dict(evidence_ref),
        expected_bindings=bindings)
    if not _proof_matches(proof, evidence_ref, bindings):
        raise ValueError("strategy_execution_receipt_unverified")
    return receipt


def verify_strategy_execution_receipt(*, receipt: Mapping[str, Any],
        evidence_verifier: Any) -> dict[str, Any]:
    """Recompute resource receipt integrity and recheck its runner evidence."""
    expected_keys = {
        "schema_version", "record_id", "strategy_id",
        "strategy_revision_digest", "source_task_digest",
        "task_profile_digest", "procedure_archive_digest",
        "event_rows_digest", "elapsed_ns", "peak_memory_bytes",
        "evidence_ref", "answer_values_recorded",
        "heldout_answers_accessed", "authority", "record_digest",
    }
    if (not isinstance(receipt, Mapping) or set(receipt) != expected_keys
            or receipt.get("schema_version") != _EXECUTION_SCHEMA
            or not isinstance(receipt.get("record_id"), str)
            or _IDENTIFIER.fullmatch(receipt["record_id"]) is None
            or not isinstance(receipt.get("strategy_id"), str)
            or _IDENTIFIER.fullmatch(receipt["strategy_id"]) is None
            or any(not _valid_digest(receipt.get(key)) for key in (
                "strategy_revision_digest", "source_task_digest",
                "task_profile_digest", "procedure_archive_digest",
                "event_rows_digest"))
            or type(receipt.get("elapsed_ns")) is not int
            or receipt["elapsed_ns"] < 0
            or type(receipt.get("peak_memory_bytes")) is not int
            or receipt["peak_memory_bytes"] < 0
            or not _valid_execution_evidence_ref(receipt.get("evidence_ref"))
            or receipt.get("answer_values_recorded") is not False
            or receipt.get("heldout_answers_accessed") is not False
            or receipt.get("authority") is not False
            or not _valid_digest(receipt.get("record_digest"))
            or not callable(evidence_verifier)):
        raise ValueError("strategy_execution_receipt_invalid")
    semantic = {key: receipt[key] for key in expected_keys
        if key != "record_digest"}
    if receipt["record_digest"] != _digest(semantic):
        raise ValueError("strategy_execution_receipt_digest_mismatch")
    bindings = {key: receipt[key] for key in (
        "record_id", "strategy_id", "strategy_revision_digest",
        "source_task_digest", "task_profile_digest",
        "procedure_archive_digest", "event_rows_digest", "elapsed_ns",
        "peak_memory_bytes")}
    proof = evidence_verifier(evidence_ref=dict(receipt["evidence_ref"]),
        expected_bindings=bindings)
    if not _proof_matches(proof, receipt["evidence_ref"], bindings):
        raise ValueError("strategy_execution_receipt_unverified")
    return dict(receipt)


def build_strategy_qualification_score_receipt(*, record_id: str,
        strategy_id: str, strategy_revision_digest: str,
        source_task_digest: str, task_profile_digest: str,
        procedure_archive_digest: str, candidate_selection_digest: str,
        program_digest: str, target_task_family_id: str,
        target_recurrence_context_id: str,
        target_recurrence_context_status: str,
        active_model_identity_digest: str,
        qualification_input_commitment_digest: str,
        prior_probe_exposure_inventory_digest: str,
        qualification_probe_count: int, correct_count: int,
        wrong_count: int, abstained_count: int,
        evidence_ref: Mapping[str, Any], evidence_verifier: Any
        ) -> dict[str, Any]:
    """Bind an independent scorer's exact qualification outcome and roster."""
    if (not isinstance(record_id, str)
            or _IDENTIFIER.fullmatch(record_id) is None
            or not isinstance(strategy_id, str)
            or _IDENTIFIER.fullmatch(strategy_id) is None
            or any(not _valid_digest(value) for value in (
                strategy_revision_digest, source_task_digest,
                task_profile_digest, procedure_archive_digest,
                candidate_selection_digest, program_digest,
                active_model_identity_digest,
                qualification_input_commitment_digest,
                prior_probe_exposure_inventory_digest))
            or not isinstance(target_task_family_id, str)
            or re.fullmatch(r"[A-Za-z0-9_.:-]{1,256}",
                target_task_family_id) is None
            or not isinstance(target_recurrence_context_id, str)
            or re.fullmatch(r"ctx_[0-9a-f]{64}",
                target_recurrence_context_id) is None
            or target_recurrence_context_status != "stable"
            or type(qualification_probe_count) is not int
            or not 1 <= qualification_probe_count <= 100_000
            or any(type(value) is not int or value < 0 for value in (
                correct_count, wrong_count, abstained_count))
            or correct_count + wrong_count + abstained_count
                != qualification_probe_count
            or not isinstance(evidence_ref, Mapping)
            or set(evidence_ref) != {
                "evidence_id", "evidence_digest", "evidence_type"}
            or evidence_ref.get("evidence_type")
                != "independent_procedure_qualification"
            or not isinstance(evidence_ref.get("evidence_id"), str)
            or _IDENTIFIER.fullmatch(evidence_ref["evidence_id"]) is None
            or not _valid_digest(evidence_ref.get("evidence_digest"))
            or not callable(evidence_verifier)):
        raise ValueError("strategy_qualification_score_input_invalid")
    semantic = {
        "schema_version": _QUALIFICATION_SCORE_SCHEMA,
        "record_id": record_id,
        "strategy_id": strategy_id,
        "strategy_revision_digest": strategy_revision_digest,
        "source_task_digest": source_task_digest,
        "task_profile_digest": task_profile_digest,
        "procedure_archive_digest": procedure_archive_digest,
        "candidate_selection_digest": candidate_selection_digest,
        "program_digest": program_digest,
        "target_task_family_id": target_task_family_id,
        "target_recurrence_context_id": target_recurrence_context_id,
        "target_recurrence_context_status":
            target_recurrence_context_status,
        "active_model_identity_digest": active_model_identity_digest,
        "qualification_input_commitment_digest":
            qualification_input_commitment_digest,
        "prior_probe_exposure_inventory_digest":
            prior_probe_exposure_inventory_digest,
        "qualification_probe_count": qualification_probe_count,
        "correct_count": correct_count,
        "wrong_count": wrong_count,
        "abstained_count": abstained_count,
        "evidence_ref": dict(evidence_ref),
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    receipt = {**semantic, "record_digest": _digest(semantic)}
    bindings = {key: receipt[key] for key in (
        "record_id", "strategy_id", "strategy_revision_digest",
        "source_task_digest", "task_profile_digest",
        "procedure_archive_digest", "candidate_selection_digest",
        "program_digest", "target_task_family_id",
        "target_recurrence_context_id", "target_recurrence_context_status",
        "active_model_identity_digest",
        "qualification_input_commitment_digest",
        "prior_probe_exposure_inventory_digest", "qualification_probe_count",
        "correct_count", "wrong_count", "abstained_count")}
    proof = evidence_verifier(evidence_ref=dict(evidence_ref),
        expected_bindings=bindings)
    if not _proof_matches(proof, evidence_ref, bindings):
        raise ValueError("strategy_qualification_score_unverified")
    return receipt


def verify_strategy_qualification_score_receipt(*, receipt: Mapping[str, Any],
        evidence_verifier: Any) -> dict[str, Any]:
    """Recompute and recheck the independent qualification outcome receipt."""
    fields = {
        "schema_version", "record_id", "strategy_id",
        "strategy_revision_digest", "source_task_digest", "task_profile_digest",
        "procedure_archive_digest", "candidate_selection_digest",
        "program_digest", "target_task_family_id",
        "target_recurrence_context_id", "target_recurrence_context_status",
        "active_model_identity_digest",
        "qualification_input_commitment_digest",
        "prior_probe_exposure_inventory_digest", "qualification_probe_count",
        "correct_count", "wrong_count", "abstained_count", "evidence_ref",
        "answer_values_recorded", "heldout_answers_accessed", "authority",
        "record_digest",
    }
    if not isinstance(receipt, Mapping) or set(receipt) != fields:
        raise ValueError("strategy_qualification_score_receipt_invalid")
    expected = build_strategy_qualification_score_receipt(
        record_id=receipt["record_id"], strategy_id=receipt["strategy_id"],
        strategy_revision_digest=receipt["strategy_revision_digest"],
        source_task_digest=receipt["source_task_digest"],
        task_profile_digest=receipt["task_profile_digest"],
        procedure_archive_digest=receipt["procedure_archive_digest"],
        candidate_selection_digest=receipt["candidate_selection_digest"],
        program_digest=receipt["program_digest"],
        target_task_family_id=receipt["target_task_family_id"],
        target_recurrence_context_id=receipt["target_recurrence_context_id"],
        target_recurrence_context_status=receipt[
            "target_recurrence_context_status"],
        active_model_identity_digest=receipt["active_model_identity_digest"],
        qualification_input_commitment_digest=receipt[
            "qualification_input_commitment_digest"],
        prior_probe_exposure_inventory_digest=receipt[
            "prior_probe_exposure_inventory_digest"],
        qualification_probe_count=receipt["qualification_probe_count"],
        correct_count=receipt["correct_count"],
        wrong_count=receipt["wrong_count"],
        abstained_count=receipt["abstained_count"],
        evidence_ref=receipt["evidence_ref"],
        evidence_verifier=evidence_verifier)
    if dict(receipt) != expected:
        raise ValueError("strategy_qualification_score_receipt_mismatch")
    return expected


def build_strategy_outcome_receipt_bundle(*,
        feedback_trace_receipt: Mapping[str, Any],
        feedback_trace_evidence_verifier: Any,
        execution_receipt: Mapping[str, Any],
        execution_evidence_verifier: Any, termination_status: str,
        outcome_evidence_ref: Mapping[str, Any],
        outcome_evidence_verifier: Any,
        candidate_selection_digest: str | None = None,
        qualified_procedure_digest: str | None = None,
        qualification_score_receipt: Mapping[str, Any] | None = None,
        event_capture_payload: Mapping[str, Any] | None = None
        ) -> dict[str, Any]:
    """Derive strategy outcome costs from independently verified receipts.

    Count metrics come from the feedback/event trace; elapsed time and peak
    memory come from the execution receipt. When present, an independent
    qualification score receipt binds the probe roster and exact score counts.
    No metric count is accepted from the caller. The outcome verifier binds
    derived metrics to the scored outcome evidence.
    """
    trace = verify_strategy_feedback_trace_receipt(
        receipt=feedback_trace_receipt,
        evidence_verifier=feedback_trace_evidence_verifier)
    execution = verify_strategy_execution_receipt(receipt=execution_receipt,
        evidence_verifier=execution_evidence_verifier)
    qualification_score = None
    if qualification_score_receipt is not None:
        qualification_score = verify_strategy_qualification_score_receipt(
            receipt=qualification_score_receipt,
            evidence_verifier=outcome_evidence_verifier)
        if (qualification_score["record_id"] != trace["record_id"]
                or qualification_score["strategy_id"] != trace["strategy_id"]
                or qualification_score["strategy_revision_digest"]
                    != trace["strategy_revision_digest"]
                or qualification_score["source_task_digest"]
                    != trace["source_task_digest"]
                or qualification_score["task_profile_digest"]
                    != trace["task_profile_digest"]
                or qualification_score["procedure_archive_digest"]
                    != trace["procedure_archive_digest"]
                or qualification_score["candidate_selection_digest"]
                    != candidate_selection_digest
                or (termination_status == "qualified"
                    and (qualification_score["correct_count"]
                            != qualification_score[
                                "qualification_probe_count"]
                        or qualification_score["wrong_count"] != 0
                        or qualification_score["abstained_count"] != 0))):
            raise ValueError("strategy_qualification_score_binding_mismatch")
    captured_payload = None
    if event_capture_payload is not None:
        captured_payload = verify_strategy_feedback_event_capture_payload(
            event_capture_payload)
        if (captured_payload["event_rows"] != trace["event_rows"]
                or captured_payload["event_rows_digest"]
                    != trace["event_rows_digest"]
                or trace["evidence_ref"].get("evidence_digest")
                    != captured_payload["payload_digest"]):
            raise ValueError("strategy_outcome_event_payload_trace_mismatch")
    if qualification_score_receipt is not None and captured_payload is None:
        raise ValueError("strategy_qualification_score_event_capture_required")
    identity_keys = ("record_id", "strategy_id", "strategy_revision_digest",
        "source_task_digest", "task_profile_digest",
        "procedure_archive_digest")
    if (any(trace[key] != execution[key] for key in identity_keys)
            or trace["event_rows_digest"] != execution["event_rows_digest"]):
        raise ValueError("strategy_execution_trace_binding_mismatch")
    costs = dict(trace["cost_counts"])
    outcome = build_acquisition_strategy_outcome_record(
        record_id=trace["record_id"], strategy_id=trace["strategy_id"],
        strategy_revision_digest=trace["strategy_revision_digest"],
        source_task_digest=trace["source_task_digest"],
        task_profile_digest=trace["task_profile_digest"],
        procedure_archive_digest=trace["procedure_archive_digest"],
        termination_status=termination_status,
        pair_evaluations=costs["pair_evaluations"],
        candidate_example_evaluations=costs[
            "candidate_example_evaluations"],
        feedback_label_count=costs["feedback_label_count"],
        selection_work_units=costs["selection_work_units"],
        elapsed_ns=execution["elapsed_ns"],
        peak_memory_bytes=execution["peak_memory_bytes"],
        evidence_ref=outcome_evidence_ref,
        evidence_verifier=outcome_evidence_verifier,
        candidate_selection_digest=candidate_selection_digest,
        qualified_procedure_digest=qualified_procedure_digest)
    attribution = build_feedback_attributed_strategy_outcome_receipt(
        outcome_record=outcome,
        outcome_evidence_verifier=outcome_evidence_verifier,
        feedback_trace_receipt=trace,
        feedback_trace_evidence_verifier=feedback_trace_evidence_verifier)
    semantic = {
        "schema_version": (
            "sentientos.strategy_outcome_receipt_bundle:v3"
            if qualification_score is not None else
            "sentientos.strategy_outcome_receipt_bundle:v2"
            if captured_payload is not None else
            "sentientos.strategy_outcome_receipt_bundle:v1"),
        "outcome_record": outcome,
        "feedback_trace_receipt": trace,
        "execution_receipt": execution,
        "feedback_attribution_receipt": attribution,
        **({"event_capture_payload": captured_payload}
            if captured_payload is not None else {}),
        **({"qualification_score_receipt": qualification_score}
            if qualification_score is not None else {}),
        "all_costs_receipt_derived": True,
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    return {**semantic, "record_digest": _digest(semantic)}


def verify_strategy_outcome_receipt_bundle(*, bundle: Mapping[str, Any],
        feedback_trace_evidence_verifier: Any,
        execution_evidence_verifier: Any,
        outcome_evidence_verifier: Any) -> dict[str, Any]:
    """Rebuild and verify a saved bundle from its bound evidence receipts."""
    if (not isinstance(bundle, Mapping)
            or bundle.get("schema_version") not in {
                "sentientos.strategy_outcome_receipt_bundle:v1",
                "sentientos.strategy_outcome_receipt_bundle:v2",
                "sentientos.strategy_outcome_receipt_bundle:v3"}
            or not isinstance(bundle.get("outcome_record"), Mapping)
            or not isinstance(bundle.get("feedback_trace_receipt"), Mapping)
            or not isinstance(bundle.get("execution_receipt"), Mapping)):
        raise ValueError("strategy_outcome_receipt_bundle_invalid")
    outcome = bundle["outcome_record"]
    expected = build_strategy_outcome_receipt_bundle(
        feedback_trace_receipt=bundle["feedback_trace_receipt"],
        feedback_trace_evidence_verifier=feedback_trace_evidence_verifier,
        execution_receipt=bundle["execution_receipt"],
        execution_evidence_verifier=execution_evidence_verifier,
        termination_status=outcome.get("termination_status"),
        outcome_evidence_ref=outcome.get("evidence_ref"),
        outcome_evidence_verifier=outcome_evidence_verifier,
        candidate_selection_digest=outcome.get("candidate_selection_digest"),
        qualified_procedure_digest=outcome.get("qualified_procedure_digest"),
        qualification_score_receipt=bundle.get(
            "qualification_score_receipt"),
        event_capture_payload=bundle.get("event_capture_payload"))
    if dict(bundle) != expected:
        raise ValueError("strategy_outcome_receipt_bundle_mismatch")
    return expected


def select_strategy_from_verified_receipt_bundles(*,
        strategy_revision_digests: Mapping[str, str],
        default_strategy_id: str, task_profile_digest: str,
        procedure_archive_digest: str,
        outcome_receipt_bundles: Sequence[Mapping[str, Any]],
        history_inventory_evidence_ref: Mapping[str, Any],
        history_inventory_verifier: Any,
        outcome_evidence_verifier: Any,
        feedback_trace_evidence_verifier: Any,
        execution_evidence_verifier: Any,
        history_task_profile_digests: Sequence[str] | None = None,
        minimum_observations_per_strategy: int = 2) -> dict[str, Any]:
    """Feed only fully reverified receipt bundles into the existing selector."""
    if (not isinstance(outcome_receipt_bundles, Sequence)
            or isinstance(outcome_receipt_bundles, (str, bytes, bytearray))
            or not outcome_receipt_bundles):
        raise ValueError("receipt_bound_strategy_history_invalid")
    if any(isinstance(bundle, Mapping)
            and isinstance(bundle.get("outcome_record"), Mapping)
            and bundle["outcome_record"].get("schema_version")
                != "sentientos.acquisition_strategy_outcome:v1"
            for bundle in outcome_receipt_bundles):
        raise ValueError(
            "receipt_bound_strategy_history_target_identity_exposed")
    verified = [verify_strategy_outcome_receipt_bundle(
        bundle=bundle,
        feedback_trace_evidence_verifier=feedback_trace_evidence_verifier,
        execution_evidence_verifier=execution_evidence_verifier,
        outcome_evidence_verifier=outcome_evidence_verifier)
        for bundle in outcome_receipt_bundles]
    verified.sort(key=lambda bundle: bundle["outcome_record"]["record_id"])
    record_ids = [bundle["outcome_record"]["record_id"]
        for bundle in verified]
    if len(record_ids) != len(set(record_ids)):
        raise ValueError("receipt_bound_strategy_history_duplicate_record")
    history_records = [bundle["outcome_record"] for bundle in verified]
    selection = select_experiment_acquisition_strategy(
        strategy_revision_digests=strategy_revision_digests,
        default_strategy_id=default_strategy_id,
        task_profile_digest=task_profile_digest,
        procedure_archive_digest=procedure_archive_digest,
        history_records=history_records,
        history_inventory_evidence_ref=history_inventory_evidence_ref,
        history_inventory_verifier=history_inventory_verifier,
        outcome_evidence_verifier=outcome_evidence_verifier,
        history_task_profile_digests=history_task_profile_digests,
        minimum_observations_per_strategy=minimum_observations_per_strategy)
    semantic = {
        "schema_version": "sentientos.receipt_bound_strategy_selection:v1",
        "selection_record": selection,
        "outcome_record_digests": [row["record_digest"]
            for row in history_records],
        "receipt_bundle_digests": [bundle["record_digest"]
            for bundle in verified],
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    return {**semantic, "record_digest": _digest(semantic)}


def reverify_receipt_bound_strategy_selection(*,
        selection_receipt: Mapping[str, Any], **selection_inputs: Any
        ) -> dict[str, Any]:
    """Reverify every source bundle and replay the existing history selector."""
    expected = select_strategy_from_verified_receipt_bundles(**selection_inputs)
    if not isinstance(selection_receipt, Mapping) or dict(
            selection_receipt) != expected:
        raise ValueError("receipt_bound_strategy_selection_mismatch")
    return expected


def build_feedback_attributed_strategy_outcome_receipt(*,
        outcome_record: Mapping[str, Any], outcome_evidence_verifier: Any,
        feedback_trace_receipt: Mapping[str, Any],
        feedback_trace_evidence_verifier: Any) -> dict[str, Any]:
    """Bind a scored strategy outcome to its verified per-replay trace."""
    verify_acquisition_strategy_outcome_record(
        record=outcome_record, evidence_verifier=outcome_evidence_verifier)
    outcome = dict(outcome_record)
    trace = verify_strategy_feedback_trace_receipt(
        receipt=feedback_trace_receipt,
        evidence_verifier=feedback_trace_evidence_verifier)
    bindings = (
        ("record_id", "record_id"),
        ("strategy_id", "strategy_id"),
        ("strategy_revision_digest", "strategy_revision_digest"),
        ("source_task_digest", "source_task_digest"),
        ("task_profile_digest", "task_profile_digest"),
        ("procedure_archive_digest", "procedure_archive_digest"),
        ("feedback_label_count", "feedback_label_count"),
    )
    if any(outcome[left] != trace[right] for left, right in bindings):
        raise ValueError("strategy_feedback_outcome_attribution_mismatch")
    semantic = {
        "schema_version": _ATTRIBUTION_SCHEMA,
        "record_id": outcome["record_id"],
        "strategy_id": outcome["strategy_id"],
        "strategy_revision_digest": outcome["strategy_revision_digest"],
        "source_task_digest": outcome["source_task_digest"],
        "task_profile_digest": outcome["task_profile_digest"],
        "procedure_archive_digest": outcome["procedure_archive_digest"],
        "feedback_label_count": trace["feedback_label_count"],
        "outcome_record_digest": outcome["record_digest"],
        "feedback_trace_digest": trace["record_digest"],
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    return {**semantic, "record_digest": _digest(semantic)}


def verify_feedback_attributed_strategy_outcome_receipt(*,
        receipt: Mapping[str, Any], outcome_record: Mapping[str, Any],
        outcome_evidence_verifier: Any,
        feedback_trace_receipt: Mapping[str, Any],
        feedback_trace_evidence_verifier: Any) -> dict[str, Any]:
    """Reverify both component receipts and their count/identity binding."""
    expected = build_feedback_attributed_strategy_outcome_receipt(
        outcome_record=outcome_record,
        outcome_evidence_verifier=outcome_evidence_verifier,
        feedback_trace_receipt=feedback_trace_receipt,
        feedback_trace_evidence_verifier=feedback_trace_evidence_verifier)
    if dict(receipt) != expected:
        raise ValueError("strategy_feedback_attribution_receipt_mismatch")
    return expected
