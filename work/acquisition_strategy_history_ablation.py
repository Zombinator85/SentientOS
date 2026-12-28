"""Experiment-only selector for a matched acquisition-history ablation.

This adapter compares existing acquisition strategies using verified,
answer-free outcomes from prior tasks. It does not execute a strategy,
qualify a procedure, persist resident memory, or grant authority.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from fractions import Fraction
from typing import Any


_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")
_OUTCOME_SCHEMA = "sentientos.acquisition_strategy_outcome:v1"
_OUTCOME_SCHEMA_V2 = "sentientos.acquisition_strategy_outcome:v2"
_OUTCOME_SCHEMA_V3 = "sentientos.acquisition_strategy_outcome:v3"
_SELECTION_SCHEMA_V2 = "sentientos.acquisition_strategy_history_selection:v2"
_SELECTION_SCHEMA_V3 = "sentientos.acquisition_strategy_history_selection:v3"
_SELECTION_SCHEMA = "sentientos.acquisition_strategy_history_selection:v4"
_SELECTION_SCHEMA_V5 = "sentientos.acquisition_strategy_history_selection:v5"
_CONSOLIDATED_HISTORY_SCHEMA = (
    "sentientos.acquisition_strategy_consolidated_history:v1")
_CONSOLIDATED_SELECTION_SCHEMA = (
    "sentientos.acquisition_strategy_consolidated_selection:v1")
_OUTCOME_EVIDENCE_TYPE = "independently_scored_strategy_outcome"
_INVENTORY_EVIDENCE_TYPE = "frozen_strategy_outcome_inventory"
_SELECTION_EVIDENCE_TYPE = "independently_verified_strategy_selection"
_COST_KEYS = ("pair_evaluations", "candidate_example_evaluations",
    "feedback_label_count", "selection_work_units", "elapsed_ns",
    "peak_memory_bytes")


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _valid_digest(value: Any) -> bool:
    return isinstance(value, str) and _DIGEST.fullmatch(value) is not None


def _valid_ref(value: Any, evidence_type: str) -> bool:
    return (isinstance(value, Mapping)
        and set(value) == {"evidence_id", "evidence_digest", "evidence_type"}
        and value.get("evidence_type") == evidence_type
        and isinstance(value.get("evidence_id"), str)
        and _IDENTIFIER.fullmatch(value["evidence_id"]) is not None
        and _valid_digest(value.get("evidence_digest")))


def _proof_matches(proof: Any, evidence_ref: Mapping[str, Any],
        bindings: Mapping[str, Any]) -> bool:
    return (isinstance(proof, Mapping)
        and set(proof) == {"evidence_id", "evidence_digest", "verified", "bindings"}
        and proof.get("evidence_id") == evidence_ref.get("evidence_id")
        and proof.get("evidence_digest") == evidence_ref.get("evidence_digest")
        and proof.get("verified") is True
        and proof.get("bindings") == dict(bindings))


def _select_strategy_from_estimates(*, estimates: Sequence[Mapping[str, Any]],
        default_strategy_id: str) -> tuple[str, str | None]:
    if estimates:
        selected = min(estimates, key=lambda row: (
            -Fraction(row["qualified_count"], row["observation_count"]),
            Fraction(row["mean_pair_evaluations_numerator"],
                row["mean_pair_evaluations_denominator"]),
            Fraction(row[
                "mean_candidate_example_evaluations_numerator"],
                row["mean_candidate_example_evaluations_denominator"]),
            Fraction(row["mean_feedback_numerator"],
                row["mean_feedback_denominator"]),
            row["strategy_id"] != default_strategy_id, row["strategy_id"]))
        return selected["strategy_id"], None
    return default_strategy_id, "insufficient_matching_history"


def build_acquisition_strategy_outcome_record(*, record_id: str,
        strategy_id: str, strategy_revision_digest: str,
        source_task_digest: str, task_profile_digest: str,
        procedure_archive_digest: str, termination_status: str,
        pair_evaluations: int, candidate_example_evaluations: int,
        feedback_label_count: int, selection_work_units: int,
        elapsed_ns: int | None, peak_memory_bytes: int | None,
        evidence_ref: Mapping[str, Any],
        evidence_verifier: Any,
        candidate_selection_digest: str | None = None,
        qualified_procedure_digest: str | None = None) -> dict[str, Any]:
    """Bind one prior strategy result to its scorer receipt and cost fields."""
    if (not isinstance(record_id, str)
            or _IDENTIFIER.fullmatch(record_id) is None
            or not isinstance(strategy_id, str)
            or _IDENTIFIER.fullmatch(strategy_id) is None
            or not _valid_digest(strategy_revision_digest)
            or not _valid_digest(source_task_digest)
            or not _valid_digest(task_profile_digest)
            or not _valid_digest(procedure_archive_digest)
            or not isinstance(termination_status, str)
            or termination_status not in {"qualified", "abstained", "failed",
                "timed_out", "invalid"}
            or any(type(value) is not int or value < 0 for value in (
                pair_evaluations, candidate_example_evaluations,
                feedback_label_count, selection_work_units))
            or any(value is not None
                and (type(value) is not int or value < 0)
                for value in (elapsed_ns, peak_memory_bytes))
            or (candidate_selection_digest is not None
                and not _valid_digest(candidate_selection_digest))
            or (qualified_procedure_digest is not None
                and not _valid_digest(qualified_procedure_digest))
            or (qualified_procedure_digest is not None
                and termination_status != "qualified")
            or (candidate_selection_digest is not None
                and termination_status == "qualified"
                and qualified_procedure_digest is None)
            or not _valid_ref(evidence_ref, _OUTCOME_EVIDENCE_TYPE)
            or not callable(evidence_verifier)):
        raise ValueError("acquisition_strategy_outcome_input_invalid")
    semantic = {
        "schema_version": (_OUTCOME_SCHEMA_V3
            if elapsed_ns is None or peak_memory_bytes is None
            else _OUTCOME_SCHEMA_V2
            if candidate_selection_digest is not None
                or qualified_procedure_digest is not None
            else _OUTCOME_SCHEMA),
        "record_id": record_id,
        "strategy_id": strategy_id,
        "strategy_revision_digest": strategy_revision_digest,
        "source_task_digest": source_task_digest,
        "task_profile_digest": task_profile_digest,
        "procedure_archive_digest": procedure_archive_digest,
        "termination_status": termination_status,
        "pair_evaluations": pair_evaluations,
        "candidate_example_evaluations": candidate_example_evaluations,
        "feedback_label_count": feedback_label_count,
        "selection_work_units": selection_work_units,
        "elapsed_ns": elapsed_ns,
        "peak_memory_bytes": peak_memory_bytes,
        "evidence_ref": dict(evidence_ref),
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    if semantic["schema_version"] in {_OUTCOME_SCHEMA_V2,
            _OUTCOME_SCHEMA_V3} and (candidate_selection_digest is not None
                or qualified_procedure_digest is not None
                or semantic["schema_version"] == _OUTCOME_SCHEMA_V3):
        semantic["candidate_selection_digest"] = candidate_selection_digest
        semantic["qualified_procedure_digest"] = qualified_procedure_digest
    record = {**semantic, "record_digest": _digest(semantic)}
    bindings = {key: record[key] for key in (
        "record_id", "strategy_id", "strategy_revision_digest",
        "source_task_digest", "task_profile_digest",
        "procedure_archive_digest", "termination_status", *_COST_KEYS,
    )}
    if record["schema_version"] in {_OUTCOME_SCHEMA_V2,
            _OUTCOME_SCHEMA_V3}:
        bindings["candidate_selection_digest"] = candidate_selection_digest
        bindings["qualified_procedure_digest"] = qualified_procedure_digest
    proof = evidence_verifier(evidence_ref=dict(evidence_ref),
        expected_bindings=bindings)
    if not _proof_matches(proof, evidence_ref, bindings):
        raise ValueError("acquisition_strategy_outcome_unverified")
    return record


def verify_acquisition_strategy_outcome_record(*, record: Mapping[str, Any],
        evidence_verifier: Any) -> dict[str, Any]:
    """Reverify the scorer binding and exact semantic digest of one outcome."""
    if not isinstance(record, Mapping):
        raise ValueError("acquisition_strategy_outcome_invalid")
    expected_keys = {"schema_version", "record_id", "strategy_id",
        "strategy_revision_digest", "source_task_digest",
        "task_profile_digest", "procedure_archive_digest",
        "termination_status", *_COST_KEYS, "evidence_ref",
        "answer_values_recorded", "heldout_answers_accessed", "authority",
        "record_digest"}
    schema = record.get("schema_version")
    if schema in {_OUTCOME_SCHEMA_V2, _OUTCOME_SCHEMA_V3}:
        expected_keys.update({"candidate_selection_digest",
            "qualified_procedure_digest"})
    if (set(record) != expected_keys
            or schema not in {_OUTCOME_SCHEMA, _OUTCOME_SCHEMA_V2,
                _OUTCOME_SCHEMA_V3}
            or record.get("answer_values_recorded") is not False
            or record.get("heldout_answers_accessed") is not False
            or record.get("authority") is not False
            or not isinstance(record.get("record_id"), str)
            or _IDENTIFIER.fullmatch(record["record_id"]) is None
            or not isinstance(record.get("strategy_id"), str)
            or _IDENTIFIER.fullmatch(record["strategy_id"]) is None
            or any(not _valid_digest(record.get(key)) for key in (
                "strategy_revision_digest", "source_task_digest",
                "task_profile_digest", "procedure_archive_digest"))
            or not isinstance(record.get("termination_status"), str)
            or record["termination_status"] not in {"qualified",
                "abstained", "failed", "timed_out", "invalid"}
            or any(type(record.get(key)) is not int or record[key] < 0
                for key in _COST_KEYS[:4])
            or any(record.get(key) is not None
                and (type(record[key]) is not int or record[key] < 0)
                for key in _COST_KEYS[4:])
            or (schema != _OUTCOME_SCHEMA_V3
                and any(record.get(key) is None for key in _COST_KEYS[4:]))):
        raise ValueError("acquisition_strategy_outcome_invalid")
    if schema in {_OUTCOME_SCHEMA_V2, _OUTCOME_SCHEMA_V3}:
        selection_digest = record.get("candidate_selection_digest")
        qualified_digest = record.get("qualified_procedure_digest")
        if ((selection_digest is not None
                and not _valid_digest(selection_digest))
                or (qualified_digest is not None
                    and not _valid_digest(qualified_digest))
                or (qualified_digest is not None
                    and record["termination_status"] != "qualified")
                or (selection_digest is not None
                    and record["termination_status"] == "qualified"
                    and qualified_digest is None)):
            raise ValueError("acquisition_strategy_outcome_invalid")
    semantic = {key: value for key, value in record.items()
        if key != "record_digest"}
    if record.get("record_digest") != _digest(semantic):
        raise ValueError("acquisition_strategy_outcome_digest_mismatch")
    ref = record.get("evidence_ref")
    if (not isinstance(ref, Mapping)
            or not _valid_ref(ref, _OUTCOME_EVIDENCE_TYPE)
            or not callable(evidence_verifier)):
        raise ValueError("acquisition_strategy_outcome_evidence_invalid")
    bindings = {key: record[key] for key in (
        "record_id", "strategy_id", "strategy_revision_digest",
        "source_task_digest", "task_profile_digest",
        "procedure_archive_digest", "termination_status", *_COST_KEYS,
    )}
    if schema in {_OUTCOME_SCHEMA_V2, _OUTCOME_SCHEMA_V3}:
        bindings["candidate_selection_digest"] = record[
            "candidate_selection_digest"]
        bindings["qualified_procedure_digest"] = record[
            "qualified_procedure_digest"]
    proof = evidence_verifier(evidence_ref=dict(ref),
        expected_bindings=bindings)
    if not _proof_matches(proof, ref, bindings):
        raise ValueError("acquisition_strategy_outcome_unverified")
    return {"schema_version":
        "sentientos.acquisition_strategy_outcome_verification:v1",
        "record_digest": record["record_digest"],
        "scorer_receipt_reverified": True,
        "answer_values_recorded": False,
        "authority": False}


def select_experiment_acquisition_strategy(*,
        strategy_revision_digests: Mapping[str, str],
        default_strategy_id: str, task_profile_digest: str,
        procedure_archive_digest: str,
        history_records: Sequence[Mapping[str, Any]],
        history_inventory_evidence_ref: Mapping[str, Any],
        history_inventory_verifier: Any,
        outcome_evidence_verifier: Any,
        history_task_profile_digests: Sequence[str] | None = None,
        history_procedure_archive_digests: Sequence[str] | None = None,
        allow_same_profile_history: bool = False,
        minimum_observations_per_strategy: int = 2,
        event_observer: Any = None) -> dict[str, Any]:
    """Choose by prior qualification rate then measured work, with safe fallback.

    The history inventory verifier must attest that the supplied record roster
    is complete. History is restricted to the explicitly declared profile set
    (the current profile by default), archive set (the current archive by
    default), and exact strategy revisions. Explicitly including the current
    profile in a cross-profile scope is rejected unless the caller opts in
    after independently authorizing that source history prefix.
    Failed and timed-out outcomes remain in the qualification-rate denominator.
    An optional event_observer receives answer-free notifications for each
    verified history outcome and each constructed strategy estimate. The
    caller remains responsible for persisting and independently verifying
    those notifications.
    """
    profile_scope = ([task_profile_digest]
        if history_task_profile_digests is None
        else list(history_task_profile_digests)
        if isinstance(history_task_profile_digests, Sequence)
            and not isinstance(history_task_profile_digests, (str, bytes))
        else [])
    archive_scope = ([procedure_archive_digest]
        if history_procedure_archive_digests is None
        else list(history_procedure_archive_digests)
        if isinstance(history_procedure_archive_digests, Sequence)
            and not isinstance(history_procedure_archive_digests, (str, bytes))
        else [])
    if (not isinstance(strategy_revision_digests, Mapping)
            or not strategy_revision_digests
            or any(not isinstance(key, str)
                or _IDENTIFIER.fullmatch(key) is None
                or not _valid_digest(value)
                for key, value in strategy_revision_digests.items())
            or not isinstance(default_strategy_id, str)
            or _IDENTIFIER.fullmatch(default_strategy_id) is None
            or default_strategy_id not in strategy_revision_digests
            or not _valid_digest(task_profile_digest)
            or not _valid_digest(procedure_archive_digest)
            or not profile_scope
            or any(not _valid_digest(value) for value in profile_scope)
            or len(set(profile_scope)) != len(profile_scope)
            or not archive_scope
            or any(not _valid_digest(value) for value in archive_scope)
            or len(set(archive_scope)) != len(archive_scope)
            or not isinstance(history_records, Sequence)
            or isinstance(history_records, (str, bytes))
            or not _valid_ref(history_inventory_evidence_ref,
                _INVENTORY_EVIDENCE_TYPE)
            or not callable(history_inventory_verifier)
            or not callable(outcome_evidence_verifier)
            or (event_observer is not None and not callable(event_observer))
            or type(allow_same_profile_history) is not bool
            or type(minimum_observations_per_strategy) is not int
            or minimum_observations_per_strategy < 2):
        raise ValueError("acquisition_strategy_history_selection_input_invalid")
    if (not allow_same_profile_history
            and history_task_profile_digests is not None
            and task_profile_digest in profile_scope):
        raise ValueError(
            "acquisition_strategy_history_profile_scope_includes_target")

    inventory_rows = []
    seen_ids: set[str] = set()
    for record in history_records:
        if (not isinstance(record, Mapping)
                or not isinstance(record.get("record_id"), str)
                or _IDENTIFIER.fullmatch(record["record_id"]) is None
                or not _valid_digest(record.get("record_digest"))):
            raise ValueError("acquisition_strategy_outcome_invalid")
        if record["record_id"] in seen_ids:
            raise ValueError("acquisition_strategy_history_duplicate_record")
        seen_ids.add(record["record_id"])
        inventory_rows.append({"record_id": record["record_id"],
            "record_digest": record["record_digest"]})
    inventory_rows.sort(
        key=lambda row: row["record_id"])
    inventory_bindings = {
        "history_inventory_digest": _digest(inventory_rows),
        "history_record_count": len(inventory_rows),
        "task_profile_digest": task_profile_digest,
        "history_task_profile_digests": sorted(profile_scope),
        "procedure_archive_digest": procedure_archive_digest,
        "strategy_revision_digests": dict(strategy_revision_digests),
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
    }
    if history_procedure_archive_digests is not None:
        inventory_bindings["history_procedure_archive_digests"] = sorted(
            archive_scope)
    inventory_proof = history_inventory_verifier(
        evidence_ref=dict(history_inventory_evidence_ref),
        expected_bindings=inventory_bindings)
    if not _proof_matches(inventory_proof,
            history_inventory_evidence_ref, inventory_bindings):
        raise ValueError("acquisition_strategy_history_inventory_unverified")

    checked = []
    for record in history_records:
        verify_acquisition_strategy_outcome_record(record=record,
            evidence_verifier=outcome_evidence_verifier)
        checked.append(record)
        if event_observer is not None:
            event_observer("selection_work_unit", {
                "work_kind": "verified_history_outcome",
                "record_digest": record["record_digest"],
            })

    matching = [row for row in checked
        if row["task_profile_digest"] in profile_scope
        and row["procedure_archive_digest"] in archive_scope
        and strategy_revision_digests.get(row["strategy_id"])
            == row["strategy_revision_digest"]]
    observed_strategy_tasks: set[tuple[str, str]] = set()
    for row in matching:
        strategy_task = (row["strategy_id"], row["source_task_digest"])
        if strategy_task in observed_strategy_tasks:
            raise ValueError(
                "acquisition_strategy_history_duplicate_strategy_task")
        observed_strategy_tasks.add(strategy_task)
    by_strategy: dict[str, list[Mapping[str, Any]]] = {
        strategy_id: [] for strategy_id in strategy_revision_digests}
    for row in matching:
        by_strategy[row["strategy_id"]].append(row)
    strategy_observation_counts = {
        strategy_id: len(rows)
        for strategy_id, rows in sorted(by_strategy.items())}
    estimates: list[dict[str, Any]] = []
    for strategy_id in sorted(by_strategy):
        rows = by_strategy[strategy_id]
        if len(rows) < minimum_observations_per_strategy:
            continue
        success_count = sum(row["termination_status"] == "qualified"
            for row in rows)
        mean_pairs = Fraction(sum(row["pair_evaluations"] for row in rows),
            len(rows))
        mean_candidate_examples = Fraction(sum(row[
            "candidate_example_evaluations"] for row in rows), len(rows))
        mean_feedback = Fraction(sum(row["feedback_label_count"]
            for row in rows), len(rows))
        estimates.append({"strategy_id": strategy_id,
            "observation_count": len(rows),
            "qualified_count": success_count,
            "qualification_rate_numerator": success_count,
            "qualification_rate_denominator": len(rows),
            "mean_pair_evaluations_numerator": mean_pairs.numerator,
            "mean_pair_evaluations_denominator": mean_pairs.denominator,
            "mean_candidate_example_evaluations_numerator":
                mean_candidate_examples.numerator,
            "mean_candidate_example_evaluations_denominator":
                mean_candidate_examples.denominator,
            "mean_feedback_numerator": mean_feedback.numerator,
            "mean_feedback_denominator": mean_feedback.denominator})
        if event_observer is not None:
            event_observer("selection_work_unit", {
                "work_kind": "constructed_strategy_estimate",
                "strategy_revision_digest": strategy_revision_digests[
                    strategy_id],
                "observation_count": len(rows),
            })
    selected_id, fallback_reason = _select_strategy_from_estimates(
        estimates=estimates, default_strategy_id=default_strategy_id)
    semantic = {
        "schema_version": (_SELECTION_SCHEMA_V5
            if history_procedure_archive_digests is not None
            else _SELECTION_SCHEMA),
        "task_profile_digest": task_profile_digest,
        "history_task_profile_digests": sorted(profile_scope),
        "procedure_archive_digest": procedure_archive_digest,
        "strategy_revision_digests": dict(strategy_revision_digests),
        "history_inventory_evidence_ref": dict(
            history_inventory_evidence_ref),
        "history_inventory_digest": inventory_bindings[
            "history_inventory_digest"],
        "history_record_count": len(checked),
        "matching_history_record_count": len(matching),
        "minimum_observations_per_strategy":
            minimum_observations_per_strategy,
        "strategy_observation_counts": strategy_observation_counts,
        "strategy_estimates": estimates,
        "selection_objective": ["qualification_rate_desc",
            "mean_pair_evaluations_asc",
            "mean_candidate_example_evaluations_asc",
            "mean_feedback_labels_asc", "default_strategy_first",
            "strategy_id_asc"],
        "default_strategy_id": default_strategy_id,
        "selected_strategy_id": selected_id,
        "fallback_reason": fallback_reason,
        "history_records_scanned": len(checked),
        "outcome_receipt_rechecks": len(checked),
        "history_inventory_receipt_rechecks": 1,
        "selection_work_units": len(checked) + len(estimates),
        "outcome_evidence_reverified": True,
        "history_inventory_reverified": True,
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    if history_procedure_archive_digests is not None:
        semantic["history_procedure_archive_digests"] = sorted(archive_scope)
    return {**semantic, "selection_digest": _digest(semantic)}


def reverify_experiment_acquisition_strategy_selection(*,
        selection_record: Mapping[str, Any], **selection_inputs: Any) -> dict[str, Any]:
    """Replay a strategy choice against the exact supplied history inventory."""
    expected = select_experiment_acquisition_strategy(**selection_inputs)
    replay_matches = (isinstance(selection_record, Mapping)
        and dict(selection_record) == expected)
    if (not replay_matches
            and isinstance(selection_record, Mapping)
            and selection_record.get("schema_version") == _SELECTION_SCHEMA_V3):
        legacy_semantic = {key: value for key, value in expected.items()
            if key not in {"outcome_receipt_rechecks",
                "history_inventory_receipt_rechecks", "selection_digest"}}
        legacy_semantic["schema_version"] = _SELECTION_SCHEMA_V3
        legacy_expected = {**legacy_semantic,
            "selection_digest": _digest(legacy_semantic)}
        replay_matches = dict(selection_record) == legacy_expected
    if (not replay_matches
            and isinstance(selection_record, Mapping)
            and selection_record.get("schema_version") == _SELECTION_SCHEMA_V2):
        legacy_semantic = {key: value for key, value in expected.items()
            if key not in {"minimum_observations_per_strategy",
                "strategy_observation_counts", "outcome_receipt_rechecks",
                "history_inventory_receipt_rechecks", "selection_digest"}}
        legacy_semantic["schema_version"] = _SELECTION_SCHEMA_V2
        legacy_expected = {**legacy_semantic,
            "selection_digest": _digest(legacy_semantic)}
        replay_matches = dict(selection_record) == legacy_expected
    if not replay_matches:
        raise ValueError("acquisition_strategy_history_selection_replay_mismatch")
    return {"schema_version":
        "sentientos.acquisition_strategy_history_selection_verification:v2",
        "selection_digest": selection_record["selection_digest"],
        "selection_work_units": expected["selection_work_units"],
        "outcome_receipts_reverified": True,
        "outcome_receipt_rechecks": expected["outcome_receipt_rechecks"],
        "history_inventory_receipt_rechecks": expected[
            "history_inventory_receipt_rechecks"],
        "history_inventory_reverified": True,
        "authority": False}


def _checked_selection_record_for_consolidation(
        selection_record: Mapping[str, Any]) -> dict[str, Any]:
    """Validate the exact current selection shape before summarizing it."""
    expected_keys = {
        "schema_version", "task_profile_digest",
        "history_task_profile_digests", "procedure_archive_digest",
        "strategy_revision_digests", "history_inventory_evidence_ref",
        "history_inventory_digest", "history_record_count",
        "matching_history_record_count", "minimum_observations_per_strategy",
        "strategy_observation_counts", "strategy_estimates",
        "selection_objective", "default_strategy_id", "selected_strategy_id",
        "fallback_reason", "history_records_scanned",
        "outcome_receipt_rechecks", "history_inventory_receipt_rechecks",
        "selection_work_units", "outcome_evidence_reverified",
        "history_inventory_reverified", "answer_values_recorded",
        "heldout_answers_accessed", "authority", "selection_digest",
    }
    if (not isinstance(selection_record, Mapping)
            or set(selection_record) != expected_keys
            or selection_record.get("schema_version") != _SELECTION_SCHEMA
            or selection_record.get("answer_values_recorded") is not False
            or selection_record.get("heldout_answers_accessed") is not False
            or selection_record.get("authority") is not False
            or selection_record.get("outcome_evidence_reverified") is not True
            or selection_record.get("history_inventory_reverified") is not True):
        raise ValueError("acquisition_strategy_history_selection_invalid")
    semantic = {key: value for key, value in selection_record.items()
        if key != "selection_digest"}
    if selection_record.get("selection_digest") != _digest(semantic):
        raise ValueError("acquisition_strategy_history_selection_digest_mismatch")
    for key in ("task_profile_digest", "procedure_archive_digest",
            "history_inventory_digest"):
        if not _valid_digest(selection_record.get(key)):
            raise ValueError("acquisition_strategy_history_selection_invalid")
    profiles = selection_record.get("history_task_profile_digests")
    revisions = selection_record.get("strategy_revision_digests")
    counts = selection_record.get("strategy_observation_counts")
    estimates = selection_record.get("strategy_estimates")
    minimum = selection_record.get("minimum_observations_per_strategy")
    if (not isinstance(profiles, list)
            or any(not _valid_digest(item) for item in profiles)
            or profiles != sorted(set(profiles))
            or not isinstance(revisions, Mapping) or not revisions
            or any(not isinstance(key, str)
                or _IDENTIFIER.fullmatch(key) is None
                or not _valid_digest(value)
                for key, value in revisions.items())
            or not isinstance(counts, Mapping)
            or set(counts) != set(revisions)
            or any(type(value) is not int or value < 0
                for value in counts.values())
            or not isinstance(estimates, list)
            or type(minimum) is not int or minimum < 2):
        raise ValueError("acquisition_strategy_history_selection_invalid")
    estimate_keys = {
        "strategy_id", "observation_count", "qualified_count",
        "qualification_rate_numerator", "qualification_rate_denominator",
        "mean_pair_evaluations_numerator",
        "mean_pair_evaluations_denominator",
        "mean_candidate_example_evaluations_numerator",
        "mean_candidate_example_evaluations_denominator",
        "mean_feedback_numerator", "mean_feedback_denominator",
    }
    seen: set[str] = set()
    for estimate in estimates:
        if (not isinstance(estimate, Mapping)
                or set(estimate) != estimate_keys
                or not isinstance(estimate.get("strategy_id"), str)
                or estimate["strategy_id"] not in revisions
                or estimate["strategy_id"] in seen
                or type(estimate.get("observation_count")) is not int
                or estimate["observation_count"] < minimum
                or type(estimate.get("qualified_count")) is not int
                or not 0 <= estimate["qualified_count"]
                    <= estimate["observation_count"]
                or any(type(estimate.get(key)) is not int
                    or estimate[key] < 0 for key in (
                        "mean_pair_evaluations_numerator",
                        "mean_candidate_example_evaluations_numerator",
                        "mean_feedback_numerator"))
                or any(type(estimate.get(key)) is not int
                    or estimate[key] <= 0 for key in (
                        "qualification_rate_denominator",
                        "mean_pair_evaluations_denominator",
                        "mean_candidate_example_evaluations_denominator",
                        "mean_feedback_denominator"))
                or estimate["qualification_rate_numerator"]
                    != estimate["qualified_count"]
                or estimate["qualification_rate_denominator"]
                    != estimate["observation_count"]
                or counts[estimate["strategy_id"]]
                    != estimate["observation_count"]):
            raise ValueError("acquisition_strategy_history_selection_invalid")
        seen.add(estimate["strategy_id"])
    if (any(counts[strategy_id] >= minimum
            and strategy_id not in seen for strategy_id in revisions)
            or any(type(selection_record.get(key)) is not int
                or selection_record[key] < 0 for key in (
                    "history_record_count", "matching_history_record_count",
                    "history_records_scanned", "outcome_receipt_rechecks",
                    "history_inventory_receipt_rechecks",
                    "selection_work_units"))):
        raise ValueError("acquisition_strategy_history_selection_invalid")
    return dict(selection_record)


def _selection_evidence_bindings(*, selection_record: Mapping[str, Any],
        target_task_profile_digest: str) -> dict[str, Any]:
    return {
        "source_selection_digest": selection_record["selection_digest"],
        "source_selection_task_profile_digest": selection_record[
            "task_profile_digest"],
        "target_task_profile_digest": target_task_profile_digest,
        "history_task_profile_digests": list(
            selection_record["history_task_profile_digests"]),
        "procedure_archive_digest": selection_record[
            "procedure_archive_digest"],
        "strategy_revision_digests": dict(
            selection_record["strategy_revision_digests"]),
        "history_inventory_digest": selection_record[
            "history_inventory_digest"],
        "history_record_count": selection_record["history_record_count"],
        "strategy_estimates_digest": _digest(
            selection_record["strategy_estimates"]),
    }


def build_consolidated_acquisition_strategy_history(*,
        source_selection_record: Mapping[str, Any],
        target_task_profile_digest: str,
        source_selection_evidence_ref: Mapping[str, Any],
        source_selection_evidence_verifier: Any) -> dict[str, Any]:
    """Seal compact statistics from a verified source-profile selection.

    The target profile is explicitly excluded from the source evidence scope.
    The summary contains per-strategy aggregates only; it carries no task
    answers or procedure bodies. The verifier must independently bind the
    source selection digest and its outcome-history inventory.
    """
    source = _checked_selection_record_for_consolidation(
        source_selection_record)
    source_profiles = source["history_task_profile_digests"]
    if (not _valid_digest(target_task_profile_digest)
            or target_task_profile_digest == source["task_profile_digest"]
            or target_task_profile_digest in source_profiles
            or not _valid_ref(source_selection_evidence_ref,
                _SELECTION_EVIDENCE_TYPE)
            or not callable(source_selection_evidence_verifier)):
        raise ValueError("acquisition_strategy_consolidated_history_input_invalid")
    bindings = _selection_evidence_bindings(
        selection_record=source,
        target_task_profile_digest=target_task_profile_digest)
    proof = source_selection_evidence_verifier(
        evidence_ref=dict(source_selection_evidence_ref),
        expected_bindings=bindings)
    if not _proof_matches(proof, source_selection_evidence_ref, bindings):
        raise ValueError(
            "acquisition_strategy_consolidated_history_source_unverified")
    semantic = {
        "schema_version": _CONSOLIDATED_HISTORY_SCHEMA,
        "target_task_profile_digest": target_task_profile_digest,
        "source_selection_task_profile_digest": source[
            "task_profile_digest"],
        "history_task_profile_digests": list(source_profiles),
        "procedure_archive_digest": source["procedure_archive_digest"],
        "strategy_revision_digests": dict(
            source["strategy_revision_digests"]),
        "source_selection_evidence_ref": dict(
            source_selection_evidence_ref),
        "source_selection_digest": source["selection_digest"],
        "history_inventory_digest": source["history_inventory_digest"],
        "history_record_count": source["history_record_count"],
        "matching_history_record_count": source[
            "matching_history_record_count"],
        "minimum_observations_per_strategy": source[
            "minimum_observations_per_strategy"],
        "strategy_observation_counts": dict(
            source["strategy_observation_counts"]),
        "strategy_estimates": [dict(row)
            for row in source["strategy_estimates"]],
        "selection_objective": list(source["selection_objective"]),
        "source_history_records_scanned": source[
            "history_records_scanned"],
        "source_outcome_receipt_rechecks": source[
            "outcome_receipt_rechecks"],
        "source_inventory_receipt_rechecks": source[
            "history_inventory_receipt_rechecks"],
        "source_selection_work_units": source["selection_work_units"],
        "consolidation_work_units": 1 + len(source["strategy_estimates"]),
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    return {**semantic, "summary_digest": _digest(semantic)}


def verify_consolidated_acquisition_strategy_history(*,
        summary: Mapping[str, Any],
        source_selection_evidence_verifier: Any) -> dict[str, Any]:
    """Verify a consolidated history's digest and independent source binding."""
    expected_keys = {
        "schema_version", "target_task_profile_digest",
        "source_selection_task_profile_digest",
        "history_task_profile_digests", "procedure_archive_digest",
        "strategy_revision_digests", "source_selection_evidence_ref",
        "source_selection_digest", "history_inventory_digest",
        "history_record_count", "matching_history_record_count",
        "minimum_observations_per_strategy", "strategy_observation_counts",
        "strategy_estimates", "selection_objective",
        "source_history_records_scanned", "source_outcome_receipt_rechecks",
        "source_inventory_receipt_rechecks", "source_selection_work_units",
        "consolidation_work_units", "answer_values_recorded",
        "heldout_answers_accessed", "authority", "summary_digest",
    }
    if (not isinstance(summary, Mapping)
            or set(summary) != expected_keys
            or summary.get("schema_version") != _CONSOLIDATED_HISTORY_SCHEMA
            or summary.get("answer_values_recorded") is not False
            or summary.get("heldout_answers_accessed") is not False
            or summary.get("authority") is not False):
        raise ValueError("acquisition_strategy_consolidated_history_invalid")
    semantic = {key: value for key, value in summary.items()
        if key != "summary_digest"}
    if summary.get("summary_digest") != _digest(semantic):
        raise ValueError("acquisition_strategy_consolidated_history_digest_mismatch")
    source_ref = summary.get("source_selection_evidence_ref")
    if (not _valid_ref(source_ref, _SELECTION_EVIDENCE_TYPE)
            or not callable(source_selection_evidence_verifier)):
        raise ValueError("acquisition_strategy_consolidated_history_evidence_invalid")
    if not isinstance(source_ref, Mapping):
        raise ValueError("acquisition_strategy_consolidated_history_evidence_invalid")
    source_profiles = summary.get("history_task_profile_digests")
    revisions = summary.get("strategy_revision_digests")
    counts = summary.get("strategy_observation_counts")
    estimates = summary.get("strategy_estimates")
    minimum = summary.get("minimum_observations_per_strategy")
    if (not _valid_digest(summary.get("target_task_profile_digest"))
            or not _valid_digest(summary.get(
                "source_selection_task_profile_digest"))
            or summary["target_task_profile_digest"]
                == summary["source_selection_task_profile_digest"]
            or not isinstance(source_profiles, list)
            or source_profiles != sorted(set(source_profiles))
            or any(not _valid_digest(item) for item in source_profiles)
            or summary["target_task_profile_digest"] in source_profiles
            or not isinstance(revisions, Mapping) or not revisions
            or any(not isinstance(key, str)
                or _IDENTIFIER.fullmatch(key) is None
                or not _valid_digest(value)
                for key, value in revisions.items())
            or not isinstance(counts, Mapping)
            or set(counts) != set(revisions)
            or any(type(value) is not int or value < 0
                for value in counts.values())
            or type(minimum) is not int or minimum < 2
            or not isinstance(estimates, list)
            or not _valid_digest(summary.get("procedure_archive_digest"))
            or not _valid_digest(summary.get("source_selection_digest"))
            or not _valid_digest(summary.get("history_inventory_digest"))):
        raise ValueError("acquisition_strategy_consolidated_history_invalid")
    source_bindings = {
        "source_selection_digest": summary["source_selection_digest"],
        "source_selection_task_profile_digest": summary[
            "source_selection_task_profile_digest"],
        "target_task_profile_digest": summary["target_task_profile_digest"],
        "history_task_profile_digests": list(source_profiles),
        "procedure_archive_digest": summary["procedure_archive_digest"],
        "strategy_revision_digests": dict(revisions),
        "history_inventory_digest": summary["history_inventory_digest"],
        "history_record_count": summary["history_record_count"],
        "strategy_estimates_digest": _digest(estimates),
    }
    if (any(type(summary.get(key)) is not int or summary[key] < 0
            for key in ("history_record_count", "matching_history_record_count",
                "source_history_records_scanned",
                "source_outcome_receipt_rechecks",
                "source_inventory_receipt_rechecks",
                "source_selection_work_units", "consolidation_work_units"))
            or summary["consolidation_work_units"] != 1 + len(estimates)
            or not _proof_matches(source_selection_evidence_verifier(
                evidence_ref=dict(source_ref), expected_bindings=source_bindings),
                source_ref, source_bindings)):
        raise ValueError("acquisition_strategy_consolidated_history_unverified")
    checked_selection = {
        "schema_version": _SELECTION_SCHEMA,
        "task_profile_digest": summary[
            "source_selection_task_profile_digest"],
        "history_task_profile_digests": list(source_profiles),
        "procedure_archive_digest": summary["procedure_archive_digest"],
        "strategy_revision_digests": dict(revisions),
        "history_inventory_evidence_ref": {
            "evidence_id": "summary-verified-inventory",
            "evidence_digest": summary["history_inventory_digest"],
            "evidence_type": _INVENTORY_EVIDENCE_TYPE},
        "history_inventory_digest": summary["history_inventory_digest"],
        "history_record_count": summary["history_record_count"],
        "matching_history_record_count": summary[
            "matching_history_record_count"],
        "minimum_observations_per_strategy": minimum,
        "strategy_observation_counts": dict(counts),
        "strategy_estimates": [dict(row) for row in estimates],
        "selection_objective": list(summary["selection_objective"]),
        "default_strategy_id": next(iter(revisions)),
        "selected_strategy_id": next(iter(revisions)),
        "fallback_reason": None,
        "history_records_scanned": summary["source_history_records_scanned"],
        "outcome_receipt_rechecks": summary[
            "source_outcome_receipt_rechecks"],
        "history_inventory_receipt_rechecks": summary[
            "source_inventory_receipt_rechecks"],
        "selection_work_units": summary["source_selection_work_units"],
        "outcome_evidence_reverified": True,
        "history_inventory_reverified": True,
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    checked_selection["selection_digest"] = _digest(checked_selection)
    _checked_selection_record_for_consolidation(checked_selection)
    return {"schema_version":
        "sentientos.acquisition_strategy_consolidated_history_verification:v1",
        "summary_digest": summary["summary_digest"],
        "source_selection_reverified": True,
        "source_history_record_count": summary["history_record_count"],
        "authority": False}


def select_experiment_acquisition_strategy_from_consolidated_history(*,
        summary: Mapping[str, Any], strategy_revision_digests: Mapping[str, str],
        default_strategy_id: str, task_profile_digest: str,
        procedure_archive_digest: str,
        source_selection_evidence_verifier: Any) -> dict[str, Any]:
    """Select with a compact, verified history summary and count its read cost."""
    verify_consolidated_acquisition_strategy_history(summary=summary,
        source_selection_evidence_verifier=source_selection_evidence_verifier)
    if (not isinstance(strategy_revision_digests, Mapping)
            or not strategy_revision_digests
            or not isinstance(default_strategy_id, str)
            or default_strategy_id not in strategy_revision_digests
            or summary["target_task_profile_digest"] != task_profile_digest
            or summary["procedure_archive_digest"] != procedure_archive_digest
            or dict(summary["strategy_revision_digests"])
                != dict(strategy_revision_digests)):
        raise ValueError("acquisition_strategy_consolidated_history_scope_mismatch")
    estimates = [dict(row) for row in summary["strategy_estimates"]]
    selected_id, fallback_reason = _select_strategy_from_estimates(
        estimates=estimates, default_strategy_id=default_strategy_id)
    semantic = {
        "schema_version": _CONSOLIDATED_SELECTION_SCHEMA,
        "task_profile_digest": task_profile_digest,
        "history_task_profile_digests": list(
            summary["history_task_profile_digests"]),
        "procedure_archive_digest": procedure_archive_digest,
        "strategy_revision_digests": dict(strategy_revision_digests),
        "consolidated_history_digest": summary["summary_digest"],
        "source_selection_digest": summary["source_selection_digest"],
        "history_inventory_digest": summary["history_inventory_digest"],
        "history_record_count": summary["history_record_count"],
        "matching_history_record_count": summary[
            "matching_history_record_count"],
        "minimum_observations_per_strategy": summary[
            "minimum_observations_per_strategy"],
        "strategy_observation_counts": dict(
            summary["strategy_observation_counts"]),
        "strategy_estimates": estimates,
        "selected_strategy_id": selected_id,
        "default_strategy_id": default_strategy_id,
        "fallback_reason": fallback_reason,
        "consolidated_history_records_scanned": 1,
        "consolidated_history_receipt_rechecks": 1,
        "selection_work_units": 1 + len(estimates),
        "source_history_records_scanned": summary[
            "source_history_records_scanned"],
        "source_outcome_receipt_rechecks": summary[
            "source_outcome_receipt_rechecks"],
        "source_inventory_receipt_rechecks": summary[
            "source_inventory_receipt_rechecks"],
        "source_selection_work_units": summary[
            "source_selection_work_units"],
        "consolidation_work_units": summary["consolidation_work_units"],
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    return {**semantic, "selection_digest": _digest(semantic)}
