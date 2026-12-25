"""Build digest-bound policies for a staged Boolean cognition cycle.

This module contains protocol planning and history-policy construction only.
It does not orchestrate or execute a lifecycle. The process adapter launches
one fixed OS-separated request at a time.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import stat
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
LIFECYCLE_STAGES = (
    "source_cohort_prepared",
    "source_cohort_closed",
    "source_archive_published",
    "confirmatory_cohorts_prepared",
    "strategy_seed_closed",
    "generation_0_closed",
    "generation_1_closed",
    "generation_2_closed",
    "lifecycle_reduced",
)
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


def _seal_checkpoint(semantic: Mapping[str, Any]) -> dict[str, Any]:
    return {**dict(semantic), "state_digest": _digest(semantic)}


def _validate_checkpoint_value(*, checkpoint: Any) -> dict[str, Any]:
    fields = {"schema_version", "protocol_digest", "completed_stages",
        "stage_evidence_digests", "process_cost", "authority", "state_digest"}
    if (not isinstance(checkpoint, Mapping) or set(checkpoint) != fields
            or checkpoint.get("schema_version")
                != "sentientos.boolean_cycle_lifecycle_checkpoint:v1"
            or not isinstance(checkpoint.get("protocol_digest"), str)
            or _DIGEST.fullmatch(checkpoint["protocol_digest"]) is None
            or checkpoint.get("authority") is not False
            or checkpoint.get("state_digest") != _digest({
                key: value for key, value in checkpoint.items()
                if key != "state_digest"})):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_checkpoint_invalid")
    completed = checkpoint.get("completed_stages")
    evidence = checkpoint.get("stage_evidence_digests")
    cost = checkpoint.get("process_cost")
    if (not isinstance(completed, list)
            or len(completed) > len(LIFECYCLE_STAGES)
            or completed != list(LIFECYCLE_STAGES[:len(completed)])
            or not isinstance(evidence, Mapping)
            or set(evidence) != set(completed)
            or any(not isinstance(value, str) or _DIGEST.fullmatch(value) is None
                for value in evidence.values())
            or not isinstance(cost, Mapping)
            or set(cost) != {"process_count", "wall_clock_ns", "cpu_time_ns",
                "cpu_measurement_count", "peak_memory_bytes",
                "peak_memory_measurement_count"}
            or any(type(value) is not int or value < 0
                for value in cost.values())):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_checkpoint_invalid")
    return dict(checkpoint)


def new_lifecycle_checkpoint(*, protocol_digest: str) -> dict[str, Any]:
    """Create an answer-free, serializable lifecycle progress checkpoint."""
    if not isinstance(protocol_digest, str) or _DIGEST.fullmatch(
            protocol_digest) is None:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_protocol_digest_invalid")
    return _seal_checkpoint({
        "schema_version": "sentientos.boolean_cycle_lifecycle_checkpoint:v1",
        "protocol_digest": protocol_digest,
        "completed_stages": [],
        "stage_evidence_digests": {},
        "process_cost": {"process_count": 0, "wall_clock_ns": 0,
            "cpu_time_ns": 0, "cpu_measurement_count": 0,
            "peak_memory_bytes": 0, "peak_memory_measurement_count": 0},
        "authority": False,
    })


def advance_lifecycle_checkpoint(*, checkpoint: Mapping[str, Any],
        stage: str, evidence_digest: str,
        process_measurements: Sequence[Mapping[str, Any]] = ()
        ) -> dict[str, Any]:
    """Advance exactly one stage after its evidence and process costs exist.

    The ordered stage list forces both strategy-seed close and each target
    generation close before any later stage can be recorded.
    """
    checkpoint = _validate_checkpoint_value(checkpoint=checkpoint)
    completed = checkpoint["completed_stages"]
    evidence = checkpoint["stage_evidence_digests"]
    cost = checkpoint["process_cost"]
    if len(completed) >= len(LIFECYCLE_STAGES):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_lifecycle_already_complete")
    expected_stage = LIFECYCLE_STAGES[len(completed)]
    if stage != expected_stage:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_stage_order_invalid")
    if not isinstance(evidence_digest, str) or _DIGEST.fullmatch(
            evidence_digest) is None:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_stage_evidence_invalid")
    totals = dict(cost)
    for measurement in process_measurements:
        if not isinstance(measurement, Mapping):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_process_measurement_invalid")
        wall = measurement.get("wall_clock_ns")
        cpu = measurement.get("cpu_time_ns")
        peak = measurement.get("peak_memory_bytes")
        if (type(wall) is not int or wall < 0
                or (cpu is not None and (type(cpu) is not int or cpu < 0))
                or (peak is not None and (type(peak) is not int or peak < 0))):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_process_measurement_invalid")
        totals["process_count"] += 1
        totals["wall_clock_ns"] += wall
        if cpu is not None:
            totals["cpu_time_ns"] += cpu
            totals["cpu_measurement_count"] += 1
        if peak is not None:
            totals["peak_memory_bytes"] = max(totals["peak_memory_bytes"], peak)
            totals["peak_memory_measurement_count"] += 1
    next_evidence = {**dict(evidence), stage: evidence_digest}
    semantic = {key: value for key, value in checkpoint.items()
        if key != "state_digest"}
    return _seal_checkpoint({**semantic,
        "completed_stages": [*completed, stage],
        "stage_evidence_digests": next_evidence,
        "process_cost": totals})


def _require_root_wsl() -> tuple[int, int]:
    if os.name != "posix" or not hasattr(os, "geteuid") \
            or os.geteuid() != 0:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_root_wsl_required")
    import grp
    import pwd
    try:
        custodian_uid = pwd.getpwnam(CUSTODIAN).pw_uid
        sealed_gid = grp.getgrnam(SEALED_GROUP).gr_gid
    except KeyError as exc:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_os_identity_unavailable") from exc
    return custodian_uid, sealed_gid


def _validate_checkpoint_file(*, path: Path, custodian_uid: int,
        sealed_gid: int) -> dict[str, Any]:
    descriptor = None

    def closed_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        value: dict[str, Any] = {}
        for key, item in pairs:
            if key in value:
                raise ValueError("cycle_supervisor_checkpoint_duplicate_field")
            value[key] = item
        return value

    try:
        parent_info = PRIVATE.lstat()
        if (stat.S_ISLNK(parent_info.st_mode)
                or not stat.S_ISDIR(parent_info.st_mode)
                or parent_info.st_uid != custodian_uid
                or parent_info.st_gid != sealed_gid
                or stat.S_IMODE(parent_info.st_mode) != 0o750
                or PRIVATE.resolve(strict=True) != PRIVATE.absolute()):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_private_directory_invalid")
        flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(
            os, "O_NOFOLLOW", 0)
        descriptor = os.open(path, flags)
        info = os.fstat(descriptor)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0
                or info.st_gid != 0 or stat.S_IMODE(info.st_mode) != 0o600
                or info.st_size > 1_048_576
                or path.resolve(strict=True) != path.absolute()):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_checkpoint_file_invalid")
        with os.fdopen(descriptor, "rb") as handle:
            descriptor = None
            value = json.loads(handle.read().decode("utf-8"),
                object_pairs_hook=closed_object)
    except CognitionCycleLifecycleError:
        raise
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_checkpoint_file_invalid") from exc
    finally:
        if descriptor is not None:
            os.close(descriptor)
    try:
        return _validate_checkpoint_value(checkpoint=value)
    except CognitionCycleLifecycleError as exc:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_checkpoint_file_invalid") from exc


def load_lifecycle_checkpoint() -> dict[str, Any] | None:
    """Load the fixed root-only checkpoint without following symlinks."""
    custodian_uid, sealed_gid = _require_root_wsl()
    target = PRIVATE / "lifecycle-checkpoint.json"
    try:
        target.lstat()
    except FileNotFoundError:
        return None
    return _validate_checkpoint_file(path=target,
        custodian_uid=custodian_uid, sealed_gid=sealed_gid)


def save_lifecycle_checkpoint(*, checkpoint: Mapping[str, Any]) -> str:
    """Persist one monotone checkpoint update in the sealed root domain."""
    custodian_uid, sealed_gid = _require_root_wsl()
    target = PRIVATE / "lifecycle-checkpoint.json"
    checkpoint = _validate_checkpoint_value(checkpoint=checkpoint)
    try:
        existing = _validate_checkpoint_file(path=target,
            custodian_uid=custodian_uid, sealed_gid=sealed_gid)
    except CognitionCycleLifecycleError as exc:
        if exc.args != ("cycle_supervisor_checkpoint_file_invalid",):
            raise
        try:
            target.lstat()
        except FileNotFoundError:
            existing = None
        else:
            raise
    if existing is not None:
        if checkpoint["state_digest"] == existing["state_digest"]:
            return checkpoint["state_digest"]
        old_stages = existing["completed_stages"]
        new_stages = checkpoint.get("completed_stages")
        old_evidence = existing["stage_evidence_digests"]
        new_evidence = checkpoint.get("stage_evidence_digests")
        old_cost = existing["process_cost"]
        new_cost = checkpoint.get("process_cost")
        if (len(old_stages) >= len(LIFECYCLE_STAGES)
                or checkpoint.get("protocol_digest")
                    != existing["protocol_digest"]
                or not isinstance(new_stages, list)
                or new_stages != [*old_stages, LIFECYCLE_STAGES[len(old_stages)]]
                or not isinstance(new_evidence, Mapping)
                or any(new_evidence.get(key) != value
                    for key, value in old_evidence.items())
                or not isinstance(new_cost, Mapping)
                or any(new_cost.get(key, -1) < value
                    for key, value in old_cost.items())):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_checkpoint_update_not_monotone")
    elif checkpoint.get("completed_stages"):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_checkpoint_initial_stage_required")
    encoded = _canonical(checkpoint)
    temporary = PRIVATE / (".lifecycle-checkpoint." + secrets.token_hex(12))
    descriptor = None
    try:
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL
            | getattr(os, "O_CLOEXEC", 0), 0o600)
        os.fchown(descriptor, 0, 0)
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "wb") as handle:
            descriptor = None
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
        directory_fd = os.open(PRIVATE, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except OSError as exc:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_checkpoint_write_failed") from exc
    finally:
        if descriptor is not None:
            os.close(descriptor)
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
    _validate_checkpoint_file(path=target,
        custodian_uid=custodian_uid, sealed_gid=sealed_gid)
    return checkpoint["state_digest"]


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
