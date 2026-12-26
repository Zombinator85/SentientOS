"""Compose verified strategy history with answer-free task acquisition.

This adapter joins the existing history selector and one-task acquisition
kernel. It keeps their receipts separate and reports both sets of procedure
evaluations, including the first query evaluation currently repeated by the
acquisition kernel. It adds no qualification, scorer, persistence, or custody
authority.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from work.binary_policy_history_acquisition import (
    acquire_binary_policy_history_task,
)
from work.binary_policy_history_selection import (
    select_binary_query_policy_from_verified_history,
)


_SCHEMA = "sentientos.binary_policy_history_adaptive_acquisition:v1"


def _digest(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def acquire_binary_policy_history_task_from_verified_history(*,
        task_digest: str,
        task_family_id: str,
        candidates: Sequence[Mapping[str, Any]],
        acquisition_probe_pool: Sequence[Mapping[str, Any]],
        task_profile_digest: str,
        strategy_revision_digests: Mapping[str, str],
        history_records: Sequence[Mapping[str, Any]],
        history_task_profile_digests: Sequence[str] | None,
        history_inventory_evidence_ref: Mapping[str, Any],
        history_inventory_verifier: Any,
        outcome_evidence_verifier: Any,
        history_procedure_archive_digests: Sequence[str] | None = None,
        feedback_provider: Callable[[Mapping[str, Any]], Mapping[str, Any]],
        feedback_evidence_verifier: Callable[..., Mapping[str, Any]],
        default_strategy_id: str,
        minimum_observations_per_strategy: int = 2,
        max_program_evaluations: int = 65_536,
        max_feedback_labels: int | None = None,
        event_observer: Any = None) -> dict[str, Any]:
    """Select an acquisition query policy from history, then acquire a task.

    The same candidate archive and probe pool are passed to both existing
    kernels. The acquisition kernel receives the exact selected policy ID and
    selection receipt digest. The returned lifecycle receipt keeps history
    selection, acquisition, and combined procedure-evaluation counts
    separately inspectable.
    """
    selection = select_binary_query_policy_from_verified_history(
        candidates=candidates,
        probe_pool=acquisition_probe_pool,
        task_profile_digest=task_profile_digest,
        strategy_revision_digests=strategy_revision_digests,
        history_records=history_records,
        history_task_profile_digests=history_task_profile_digests,
        history_procedure_archive_digests=history_procedure_archive_digests,
        history_inventory_evidence_ref=history_inventory_evidence_ref,
        history_inventory_verifier=history_inventory_verifier,
        outcome_evidence_verifier=outcome_evidence_verifier,
        default_strategy_id=default_strategy_id,
        minimum_observations_per_strategy=minimum_observations_per_strategy,
        max_program_evaluations=max_program_evaluations,
        event_observer=event_observer)
    acquisition = acquire_binary_policy_history_task(
        task_digest=task_digest,
        task_family_id=task_family_id,
        candidates=candidates,
        acquisition_probe_pool=acquisition_probe_pool,
        selected_query_policy_id=selection["selected_strategy_id"],
        policy_selection_receipt_digest=selection[
            "selection_receipt_digest"],
        feedback_provider=feedback_provider,
        feedback_evidence_verifier=feedback_evidence_verifier,
        max_feedback_labels=max_feedback_labels)
    selection_evaluations = selection["candidate_probe_evaluations"]
    acquisition_receipt = acquisition["acquisition_receipt"]
    acquisition_evaluations = (
        acquisition_receipt["query_selection_program_probe_evaluations"])
    semantic = {
        "schema_version": _SCHEMA,
        "task_digest": task_digest,
        "task_family_id": task_family_id,
        "selected_query_policy_id": selection["selected_strategy_id"],
        "selection_receipt_digest": selection["selection_receipt_digest"],
        "acquisition_digest": acquisition_receipt["acquisition_digest"],
        "selection_candidate_probe_evaluations": selection_evaluations,
        "acquisition_query_selection_program_probe_evaluations":
            acquisition_evaluations,
        "feedback_filter_program_evaluations": acquisition_receipt[
            "feedback_filter_program_evaluations"],
        "total_program_probe_evaluations": (
            selection_evaluations + acquisition_evaluations),
        "feedback_label_count": acquisition_receipt["feedback_label_count"],
        "qualification_performed": False,
        "heldout_answers_accessed": False,
        "target_output_values_accessed": False,
        "persistent_write_performed": False,
        "authority": False,
    }
    return {
        "response": acquisition["response"],
        "selection_receipt": selection,
        "acquisition_receipt": acquisition_receipt,
        "lifecycle_receipt": {**semantic, "lifecycle_digest": _digest(semantic)},
    }
