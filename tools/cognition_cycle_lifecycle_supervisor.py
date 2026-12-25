"""Build digest-bound policies for a staged Boolean cognition cycle.

This module contains protocol planning and history-policy construction only.
It does not orchestrate or execute a lifecycle. The process adapter launches
one fixed OS-separated request at a time.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from tools.boolean_procedure_cycle_strategy_policy import (
    SOURCE_BOOTSTRAP_ARCHIVE_DIGEST,
    build_cycle_strategy_policy,
    build_cycle_strategy_seed_policy,
)
from tools.prepare_cognition_cycle_cohort import (
    CYCLE_CONDITIONS,
    TARGET_TASKS_PER_GENERATION,
    boolean_procedure_task_digest,
    cycle_task_profile_digest,
)
from tools.score_boolean_procedure_cycle_packets import (
    current_implementation_file_digests,
    current_scorer_software_digest,
    _select_cumulative_history,
    _select_seed_history,
)
from tools.search_boolean_procedure_cycle_candidates import (
    DEFAULT_STRATEGY_ORDER,
)


_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_RESULT_NAME = re.compile(r"cycle-score-[A-Za-z0-9_.-]{1,120}\.result\.json\Z")
_MANIFEST_SCHEMA = "sentientos.boolean_cycle_lifecycle_protocol:v1"
MAX_CANDIDATE_EVALUATIONS = 5_000_000
ROOT = Path("/var/lib/sentient-cycle")
PRIVATE = ROOT / "private"
INBOX = ROOT / "inbox"
RESPONSES = ROOT / "responses"
SCORES = ROOT / "scores"
CUSTODIAN = "sentient-custodian"
ORACLE = "sentient-oracle"
SEALED_GROUP = "sentient-cycle-sealed"
_RUNNER_SLUGS = {
    "no-library-no-history": "nolib-none",
    "library-no-history": "lib-none",
    "no-library-static-history": "nolib-static",
    "library-static-history": "lib-static",
    "no-library-cumulative-history": "nolib-cum",
    "library-cumulative-history": "lib-cum",
    "ordinary-exposure": "exposure",
}


class CognitionCycleLifecycleError(ValueError):
    """A lifecycle plan is not bound to the frozen cycle protocol."""


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def build_lifecycle_protocol_plan(*, repository_root: str | Path
        ) -> dict[str, Any]:
    """Return the fixed staged design plus digests used by both freeze stages."""
    root = Path(repository_root).resolve(strict=True)
    if not root.is_dir():
        raise CognitionCycleLifecycleError("cycle_supervisor_repository_root_invalid")
    design = {
        "schema_version": _MANIFEST_SCHEMA,
        "source_acquisition_task_count": 18,
        "strategy_history_seed_task_count": 18,
        "target_generation_count": 3,
        "target_tasks_per_condition_generation": TARGET_TASKS_PER_GENERATION,
        "conditions": list(CYCLE_CONDITIONS),
        "history_policy": {
            "static": ["seed"],
            "cumulative": ["seed", "contiguous_closed_generations"],
            "minimum_observations_per_strategy": 2,
        },
        "qualification_feedback": "signed_per_candidate; acquisition_and_qualification_only",
        "heldout_scoring": "single_batch_close_after_all_matched_candidates_qualify",
        "candidate_evaluation_budget_per_task": MAX_CANDIDATE_EVALUATIONS,
        "model_inference": False,
        "gpu": False,
        "authority": False,
    }
    manifest_digest = _digest(design)
    protocol_digest = _digest({
        "schema_version": "sentientos.boolean_cycle_protocol_binding:v1",
        "manifest_digest": manifest_digest,
        "implementation_file_digests": current_implementation_file_digests(),
        "scorer_software_digest": current_scorer_software_digest(),
    })
    return {
        "manifest": design,
        "manifest_digest": manifest_digest,
        "protocol_digest": protocol_digest,
        "source_design_digest": _digest({"protocol": protocol_digest,
            "stage": "source-acquisition"}),
        "seed_design_digest": _digest({"protocol": protocol_digest,
            "stage": "strategy-history-seed"}),
        "cycle_design_digest": _digest({"protocol": protocol_digest,
            "stage": "matched-target-cycle"}),
        "scorer_software_digest": current_scorer_software_digest(),
        "strategy_revision_digests": strategy_revision_digests(
            repository_root=root),
        "authority": False,
    }


def strategy_revision_digests(*, repository_root: str | Path
        ) -> dict[str, str]:
    """Bind each fixed strategy name to the current proposal implementation."""
    root = Path(repository_root).resolve(strict=True)
    search_path = root / "tools/search_boolean_procedure_cycle_candidates.py"
    implementation_digest = "sha256:" + hashlib.sha256(
        search_path.read_bytes()).hexdigest()
    return {strategy: _digest({"strategy_id": strategy,
        "implementation_digest": implementation_digest})
        for strategy in DEFAULT_STRATEGY_ORDER}


def build_seed_policy(*, cohort: Mapping[str, Any], task_index: int,
        procedure_archive_digest: str,
        strategy_revisions: Mapping[str, str]) -> dict[str, Any]:
    """Build one source or history-seed policy from its frozen roster row."""
    tasks = cohort.get("tasks")
    if (not isinstance(tasks, list) or type(task_index) is not int
            or not 0 <= task_index < len(tasks)):
        raise CognitionCycleLifecycleError("cycle_supervisor_seed_task_scope_invalid")
    entry = tasks[task_index]
    task = entry.get("task") if isinstance(entry, Mapping) else None
    if not isinstance(task, Mapping):
        raise CognitionCycleLifecycleError("cycle_supervisor_seed_task_invalid")
    return build_cycle_strategy_seed_policy(
        task_digest=boolean_procedure_task_digest(task=task),
        task_profile_digest=cycle_task_profile_digest(task=task),
        generation_index=entry["generation_index"],
        seed_design_digest=cohort["seed_design_digest"],
        seed_task_index=task_index,
        strategy_priority_id=entry["strategy_priority_id"],
        strategy_revision_digests=strategy_revisions,
        procedure_archive_digest=procedure_archive_digest)


def build_target_policy(*, cohort: Mapping[str, Any], seed_cohort: Mapping[str, Any],
        task: Mapping[str, Any], arm_condition: str, generation_index: int,
        seed_close_receipt: Mapping[str, Any],
        generation_close_results: Sequence[Mapping[str, Any]],
        procedure_archive_digest: str,
        strategy_revisions: Mapping[str, str], protocol_digest: str,
        scorer_software_digest: str, signing_key_id: str,
        oracle_public_key: bytes) -> dict[str, Any]:
    """Construct a target policy from exact seed and closed-prefix evidence."""
    history_policy = {
        "no-library-no-history": "none", "library-no-history": "none",
        "ordinary-exposure": "ordinary_exposure",
        "no-library-static-history": "static_seed",
        "library-static-history": "static_seed",
        "no-library-cumulative-history": "cumulative_closed_generations",
        "library-cumulative-history": "cumulative_closed_generations",
    }.get(arm_condition)
    if (history_policy is None or type(generation_index) is not int
            or not 0 <= generation_index < 3):
        raise CognitionCycleLifecycleError("cycle_supervisor_policy_scope_invalid")
    if (history_policy == "cumulative_closed_generations"
            and len(generation_close_results) != generation_index):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_generation_prefix_incomplete")
    if (history_policy != "cumulative_closed_generations"
            and generation_close_results):
        raise CognitionCycleLifecycleError("cycle_supervisor_policy_scope_invalid")
    task_digest = boolean_procedure_task_digest(task=task)
    profile = cycle_task_profile_digest(task=task)
    sources: list[str] = []
    closures: list[str] = []
    selection: Mapping[str, Any] | None = None
    if history_policy in {"static_seed", "cumulative_closed_generations"}:
        seed_digest = seed_close_receipt.get("close_digest")
        if not isinstance(seed_digest, str) or _DIGEST.fullmatch(seed_digest) is None:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_seed_close_receipt_invalid")
        sources = ["seed"]
        closures = [seed_digest]
        if history_policy == "cumulative_closed_generations":
            if len(generation_close_results) != generation_index:
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_generation_prefix_incomplete")
            for expected_index, result in enumerate(generation_close_results):
                close = result.get("close_receipt")
                if (not isinstance(close, Mapping)
                        or close.get("generation_index") != expected_index
                        or not isinstance(close.get("close_digest"), str)
                        or _DIGEST.fullmatch(close["close_digest"]) is None):
                    raise CognitionCycleLifecycleError(
                        "cycle_supervisor_generation_prefix_invalid")
                sources.append(f"generation-{expected_index}")
                closures.append(close["close_digest"])
        selector_inputs = {
            "task_profile_digest": profile,
            "procedure_archive_digest": procedure_archive_digest,
            "strategy_revision_digests": strategy_revisions,
            "protocol_digest": protocol_digest,
            "scorer_software_digest": scorer_software_digest,
            "signing_key_id": signing_key_id,
            "public_key": oracle_public_key,
        }
        if history_policy == "static_seed" or generation_index == 0:
            selection = _select_seed_history(receipt=seed_close_receipt,
                seed_cohort=seed_cohort, **selector_inputs)
        else:
            selection = _select_cumulative_history(
                seed_receipt=seed_close_receipt, seed_cohort=seed_cohort,
                cohort=cohort, arm_condition=arm_condition,
                target_generation_index=generation_index,
                generation_close_results=generation_close_results,
                **selector_inputs)
    return build_cycle_strategy_policy(
        arm_condition=arm_condition, task_digest=task_digest,
        task_profile_digest=profile, generation_index=generation_index,
        history_source_ids=sources, history_closure_digests=closures,
        strategy_revision_digests=strategy_revisions,
        selection_record=selection,
        procedure_archive_digest=procedure_archive_digest)


def build_policy_attestation_request(*, policy: Mapping[str, Any],
        cohort_digest: str, seed_cohort_digest: str,
        protocol_digest: str, scorer_software_digest: str,
        signing_key_id: str, seed_close_result_name: str | None = None,
        generation_close_result_names: Sequence[str] = ()) -> dict[str, Any]:
    """Build the oracle request that independently replays history selection."""
    common = {"schema_version": "sentientos.boolean_procedure_cycle_oracle_request:v1",
        "cohort_digest": cohort_digest,
        "seed_cohort_digest": seed_cohort_digest,
        "protocol_digest": protocol_digest,
        "scorer_software_digest": scorer_software_digest,
        "signing_key_id": signing_key_id,
        "generation_index": policy.get("generation_index"),
        "strategy_policy": dict(policy)}
    history = policy.get("history_policy")
    if history in {"static_seed", "cumulative_closed_generations"}:
        if (not isinstance(seed_close_result_name, str)
                or _RESULT_NAME.fullmatch(seed_close_result_name) is None):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_seed_close_reference_invalid")
        common.update({"action": "history_policy_attestation",
            "seed_close_result_name": seed_close_result_name})
        if history == "cumulative_closed_generations":
            if (len(generation_close_result_names) != policy["generation_index"]
                    or any(not isinstance(name, str)
                        or _RESULT_NAME.fullmatch(name) is None
                        for name in generation_close_result_names)):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_generation_close_references_invalid")
            common["generation_close_result_names"] = list(
                generation_close_result_names)
    elif history in {"none", "ordinary_exposure"}:
        common["action"] = "policy_attestation"
    else:
        raise CognitionCycleLifecycleError("cycle_supervisor_history_policy_invalid")
    return common
