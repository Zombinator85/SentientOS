"""Bind retained acquisition outcomes to qualified-procedure source choice.

The adapter delegates ranking to the existing experiment history selector.
Both arms supply the same eligible procedure set and permission-inventory
digest; only the history-record inventory may differ.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

from work.acquisition_strategy_history_ablation import (
    reverify_experiment_acquisition_strategy_selection,
    select_experiment_acquisition_strategy,
)


_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")
_SCHEMA = "sentientos.qualified_procedure_history_selection:v1"


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def select_qualified_procedure_by_acquisition_history(*,
        eligible_source_candidate_digests: Sequence[str],
        permission_inventory_digest: str,
        default_source_candidate_digest: str,
        task_profile_digest: str,
        procedure_archive_digest: str,
        history_records: Sequence[Mapping[str, Any]],
        history_inventory_evidence_ref: Mapping[str, Any],
        history_inventory_verifier: Any,
        outcome_evidence_verifier: Any,
        minimum_observations_per_source: int = 2) -> dict[str, Any]:
    """Choose one pre-authorized source using independently scored history.

    Eligibility is supplied as a frozen, permission-verified candidate set.
    Outcome history can rank only members of that set; it cannot authorize a
    source or alter the archive. The same function handles an empty-history
    control, which takes the declared default source.
    """
    if (not isinstance(eligible_source_candidate_digests, Sequence)
            or isinstance(eligible_source_candidate_digests, (str, bytes))
            or not eligible_source_candidate_digests
            or any(not isinstance(value, str)
                or _DIGEST.fullmatch(value) is None
                for value in eligible_source_candidate_digests)
            or len(set(eligible_source_candidate_digests))
                != len(eligible_source_candidate_digests)
            or not isinstance(permission_inventory_digest, str)
            or _DIGEST.fullmatch(permission_inventory_digest) is None
            or not isinstance(default_source_candidate_digest, str)
            or default_source_candidate_digest
                not in eligible_source_candidate_digests
            or not isinstance(task_profile_digest, str)
            or _DIGEST.fullmatch(task_profile_digest) is None
            or not isinstance(procedure_archive_digest, str)
            or _DIGEST.fullmatch(procedure_archive_digest) is None
            or not isinstance(history_records, Sequence)
            or isinstance(history_records, (str, bytes))
            or not isinstance(history_inventory_evidence_ref, Mapping)
            or not callable(history_inventory_verifier)
            or not callable(outcome_evidence_verifier)
            or type(minimum_observations_per_source) is not int
            or minimum_observations_per_source < 2):
        raise ValueError("qualified_procedure_history_selection_input_invalid")

    revisions = {candidate: candidate
        for candidate in eligible_source_candidate_digests}
    base_selection = select_experiment_acquisition_strategy(
        strategy_revision_digests=revisions,
        default_strategy_id=default_source_candidate_digest,
        task_profile_digest=task_profile_digest,
        procedure_archive_digest=procedure_archive_digest,
        history_records=history_records,
        history_inventory_evidence_ref=history_inventory_evidence_ref,
        history_inventory_verifier=history_inventory_verifier,
        outcome_evidence_verifier=outcome_evidence_verifier,
        minimum_observations_per_strategy=minimum_observations_per_source,
    )
    selected = base_selection["selected_strategy_id"]
    if selected not in revisions:
        raise ValueError("qualified_procedure_history_selection_out_of_inventory")
    semantic = {
        "schema_version": _SCHEMA,
        "task_profile_digest": task_profile_digest,
        "procedure_archive_digest": procedure_archive_digest,
        "permission_inventory_digest": permission_inventory_digest,
        "eligible_source_candidate_digests": sorted(
            eligible_source_candidate_digests),
        "default_source_candidate_digest": default_source_candidate_digest,
        "selected_source_candidate_digest": selected,
        "history_selection_record": base_selection,
        "history_selection_digest": base_selection["selection_digest"],
        "history_records_scanned": base_selection["history_records_scanned"],
        "outcome_evidence_reverified": base_selection[
            "outcome_evidence_reverified"],
        "history_inventory_reverified": base_selection[
            "history_inventory_reverified"],
        "heldout_answers_accessed": base_selection[
            "heldout_answers_accessed"],
        "answer_values_recorded": base_selection["answer_values_recorded"],
        "selection_work_units": base_selection["selection_work_units"],
        "authority": False,
        "execution_authority": False,
    }
    return {**semantic, "selection_digest": _digest(semantic)}


def reverify_qualified_procedure_history_selection(*,
        selection_record: Mapping[str, Any],
        eligible_source_candidate_digests: Sequence[str],
        permission_inventory_digest: str,
        default_source_candidate_digest: str,
        task_profile_digest: str,
        procedure_archive_digest: str,
        history_records: Sequence[Mapping[str, Any]],
        history_inventory_evidence_ref: Mapping[str, Any],
        history_inventory_verifier: Any,
        outcome_evidence_verifier: Any,
        minimum_observations_per_source: int = 2) -> dict[str, Any]:
    """Replay one source choice against the exact eligible set and history."""
    expected = select_qualified_procedure_by_acquisition_history(
        eligible_source_candidate_digests=eligible_source_candidate_digests,
        permission_inventory_digest=permission_inventory_digest,
        default_source_candidate_digest=default_source_candidate_digest,
        task_profile_digest=task_profile_digest,
        procedure_archive_digest=procedure_archive_digest,
        history_records=history_records,
        history_inventory_evidence_ref=history_inventory_evidence_ref,
        history_inventory_verifier=history_inventory_verifier,
        outcome_evidence_verifier=outcome_evidence_verifier,
        minimum_observations_per_source=minimum_observations_per_source,
    )
    if not isinstance(selection_record, Mapping) or dict(selection_record) != expected:
        raise ValueError("qualified_procedure_history_selection_replay_mismatch")
    generic = reverify_experiment_acquisition_strategy_selection(
        selection_record=selection_record["history_selection_record"],
        strategy_revision_digests={candidate: candidate
            for candidate in eligible_source_candidate_digests},
        default_strategy_id=default_source_candidate_digest,
        task_profile_digest=task_profile_digest,
        procedure_archive_digest=procedure_archive_digest,
        history_records=history_records,
        history_inventory_evidence_ref=history_inventory_evidence_ref,
        history_inventory_verifier=history_inventory_verifier,
        outcome_evidence_verifier=outcome_evidence_verifier,
        minimum_observations_per_strategy=minimum_observations_per_source,
    )
    return {
        "selection_digest": expected["selection_digest"],
        "history_selection_digest": generic["selection_digest"],
        "permission_inventory_digest": permission_inventory_digest,
        "same_eligible_source_set_reverified": True,
        "history_reverified": True,
        "authority": False,
    }
