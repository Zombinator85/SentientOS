"""Generate and seal matched cycle and strategy-seed cohorts in WSL.

Run as ``sentient-custodian`` only after the protocol, design digests, and
oracle key identity are fixed. The command writes answer-bearing rosters and
their implementation freeze under the private custodian directory and prints
only answer-free audit commitments.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import sys
import tempfile
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from tools.prepare_cognition_cycle_cohort import (
    COHORT_FAMILIES,
    SEQUENCE_COHORT_FAMILY,
    SEQUENCE_BALANCED_TASKS_PER_GENERATION,
    TEXT_COHORT_FAMILY,
    TARGET_TASKS_PER_GENERATION,
    audit_boolean_procedure_cycle_roster,
    audit_cycle_seed_cohort,
    boolean_procedure_task_digest,
    prepare_cognition_cycle_cohort,
    prepare_cycle_seed_cohort,
    prepare_sequence_cycle_cohort,
)
from tools.cognition_cycle_paths import cycle_root


ROOT = cycle_root()
PRIVATE = ROOT / "private"
CUSTODIAN = "sentient-custodian"
SEALED_GROUP = "sentient-cycle-sealed"
SOURCE_SEED_COHORT_NAME = "source-seed-cohort.json"
SOURCE_FREEZE_NAME = "source-cycle-freeze.json"
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_KEY_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")
SOURCE_FREEZE_SCHEMA = "sentientos.boolean_procedure_cycle_source_freeze:v1"
EXTERNAL_SEQUENCE_FREEZE_SCHEMA = (
    "sentientos.boolean_procedure_cycle_external_sequence_freeze:v1")
FAILURE_CONFLICT_PILOT_FREEZE_SCHEMA = (
    "sentientos.boolean_procedure_cycle_failure_conflict_freeze:v1")
FAILURE_CONFLICT_CACHE_ABLATION_FREEZE_SCHEMA = (
    "sentientos.boolean_procedure_cycle_failure_conflict_cache_ablation_freeze:v1")
FAILURE_CONFLICT_CACHE_ABLATION_ORCHESTRATION_FILES = (
    "tools/boolean_procedure_cycle_treatment_lifecycle.py",
    "tools/cognition_cycle_lifecycle_supervisor.py",
    "tools/cognition_cycle_custodian_action.py",
    "tools/cognition_cycle_os_boundary_contract.py",
    "tools/preflight_cognition_cycle_os_boundary.py",
)
FAIL_FAST_SUPPORT_PILOT_FREEZE_SCHEMA = (
    "sentientos.boolean_procedure_cycle_fail_fast_support_freeze:v1")
SHARED_PREFIX_SUPPORT_PILOT_FREEZE_SCHEMA = (
    "sentientos.boolean_procedure_cycle_shared_prefix_support_freeze:v1")
NO_LIBRARY_SOURCE_ARCHIVE = {
    "schema_version": "sentientos.no_library_source_archive:v1",
    "procedures": [],
}
FAILURE_CONFLICT_PILOT_TASKS_PER_GENERATION = 4
FAILURE_CONFLICT_PILOT_DEPTHS_BY_GENERATION = [
    [1, 2, 3, 3], [1, 2, 3, 3], [1, 2, 3, 3],
]
FAIL_FAST_SUPPORT_PILOT_TASKS_PER_GENERATION = 4
FAIL_FAST_SUPPORT_PILOT_DEPTHS_BY_GENERATION = [
    [1, 2, 3, 3], [1, 2, 3, 3], [1, 2, 3, 3],
]


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def build_source_cycle_freeze_record(*, source_seed_cohort: Mapping[str, Any],
        protocol_digest: str, signing_key_id: str) -> dict[str, Any]:
    """Pin the separate source-acquisition cohort before it is executed."""
    from tools.prepare_cognition_cycle_cohort import audit_cycle_seed_cohort
    from tools.score_boolean_procedure_cycle_packets import (
        current_implementation_file_digests,
        current_scorer_software_digest,
    )
    from tools.boolean_procedure_cycle_strategy_policy import (
        SOURCE_BOOTSTRAP_ARCHIVE_DIGEST,
    )

    if (not isinstance(protocol_digest, str)
            or not _DIGEST.fullmatch(protocol_digest)
            or not isinstance(signing_key_id, str)
            or _KEY_ID.fullmatch(signing_key_id) is None):
        raise ValueError("cycle_source_freeze_input_invalid")
    audit_cycle_seed_cohort(cohort=source_seed_cohort)
    return {
        "schema_version": SOURCE_FREEZE_SCHEMA,
        "source_seed_cohort_digest": _digest(source_seed_cohort),
        "bootstrap_archive_digest": SOURCE_BOOTSTRAP_ARCHIVE_DIGEST,
        "protocol_digest": protocol_digest,
        "scorer_software_digest": current_scorer_software_digest(),
        "signing_key_id": signing_key_id,
        "implementation_file_digests": current_implementation_file_digests(),
        "authority": False,
    }


def build_cycle_freeze_record(*, cohort: Mapping[str, Any],
        seed_cohort: Mapping[str, Any], protocol_digest: str,
        signing_key_id: str, source_archive_digest: str,
        source_close_digest: str | None,
        external_source_evidence_digest: str | None = None,
        source_archive: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Bind confirmatory rosters to the immutable, independently sourced archive."""
    from tools.prepare_cognition_cycle_cohort import (
        audit_cycle_seed_cohort,
        audit_boolean_procedure_cycle_roster,
        audit_sequence_cycle_minimum_depth,
    )
    from tools.score_boolean_procedure_cycle_packets import (
        EXTERNAL_SEQUENCE_FREEZE_SCHEMA,
        FREEZE_SCHEMA,
        SEQUENCE_FREEZE_SCHEMA,
        current_implementation_file_digests,
        current_scorer_software_digest,
    )

    if (not isinstance(protocol_digest, str)
            or not _DIGEST.fullmatch(protocol_digest)
            or not isinstance(signing_key_id, str)
            or _KEY_ID.fullmatch(signing_key_id) is None
            or not isinstance(source_archive_digest, str)
            or not _DIGEST.fullmatch(source_archive_digest)
            or (external_source_evidence_digest is None
                and (not isinstance(source_close_digest, str)
                    or not _DIGEST.fullmatch(source_close_digest)))
            or (external_source_evidence_digest is not None
                and (source_close_digest is not None
                    or not isinstance(external_source_evidence_digest, str)
                    or not _DIGEST.fullmatch(
                        external_source_evidence_digest)))):
        raise ValueError("cycle_freeze_input_invalid")
    sequence_tasks = [task for generation in cohort["generations"]
        for task in generation["tasks_by_condition"][cohort["conditions"][0]]
        if task.get("input_type") == "sequence_text"]
    if sequence_tasks:
        if (not isinstance(source_archive, Mapping)
                or source_archive.get("archive_digest") != source_archive_digest):
            raise ValueError("cycle_sequence_depth_archive_unavailable")
        sequence_depth_audit = audit_sequence_cycle_minimum_depth(
            cohort=cohort, source_archive=source_archive)
        if sequence_depth_audit["source_procedure_archive_digest"] != (
                source_archive_digest):
            raise ValueError("cycle_sequence_depth_archive_binding_invalid")
        roster_audit = audit_boolean_procedure_cycle_roster(cohort=cohort,
            sequence_minimum_depth_certificates={row["task_digest"]:
                row["certificate"] for row in sequence_depth_audit[
                    "task_certificates"]})
        if not all(row["minimum_candidate_depth_verified"]
                for row in roster_audit["generation_rows"]):
            raise ValueError("cycle_sequence_depth_roster_incomplete")
    else:
        roster_audit = audit_boolean_procedure_cycle_roster(cohort=cohort)
        sequence_depth_audit = None
    if external_source_evidence_digest is not None and not sequence_tasks:
        raise ValueError("cycle_external_source_requires_sequence_tasks")
    audit_cycle_seed_cohort(cohort=seed_cohort)
    files = current_implementation_file_digests()
    semantic = {
        "schema_version": (EXTERNAL_SEQUENCE_FREEZE_SCHEMA
            if external_source_evidence_digest is not None else
            SEQUENCE_FREEZE_SCHEMA if sequence_depth_audit is not None
            else FREEZE_SCHEMA),
        "cohort_digest": _digest(cohort),
        "seed_cohort_digest": _digest(seed_cohort),
        "source_archive_digest": source_archive_digest,
        "source_close_digest": source_close_digest,
        "protocol_digest": protocol_digest,
        "scorer_software_digest": current_scorer_software_digest(),
        "signing_key_id": signing_key_id,
        "implementation_file_digests": files,
        "authority": False,
    }
    if external_source_evidence_digest is not None:
        semantic["source_mode"] = "external_retained_archive"
        semantic["external_source_evidence_digest"] = (
            external_source_evidence_digest)
    if sequence_depth_audit is not None:
        semantic["sequence_depth_audit"] = sequence_depth_audit
    return semantic


def _verify_private_directory() -> tuple[int, int]:
    import grp
    import pwd

    if os.name != "posix" or os.geteuid() != pwd.getpwnam(CUSTODIAN).pw_uid:
        raise RuntimeError("cycle_freeze_custodian_identity_required")
    info = PRIVATE.lstat()
    owner = pwd.getpwnam(CUSTODIAN).pw_uid
    group = grp.getgrnam(SEALED_GROUP).gr_gid
    if (stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode)
            or info.st_uid != owner or info.st_gid != group
            or stat.S_IMODE(info.st_mode) != 0o750):
        raise RuntimeError("cycle_freeze_private_directory_invalid")
    return owner, group


def _read_source_seed_cohort(*, owner: int, group: int) -> dict[str, Any]:
    path = PRIVATE / SOURCE_SEED_COHORT_NAME
    info = path.stat(follow_symlinks=False)
    if (path.is_symlink() or not path.is_file() or info.st_uid != owner
            or info.st_gid != group or stat.S_IMODE(info.st_mode) != 0o640
            or path.resolve(strict=True) != path.absolute()):
        raise RuntimeError("cycle_source_seed_cohort_permissions_invalid")
    try:
        cohort = json.loads(path.read_text(encoding="utf-8"))
        audit_cycle_seed_cohort(cohort=cohort)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        raise RuntimeError("cycle_source_seed_cohort_invalid") from exc
    return cohort


def _verify_source_archive_close(*, oracle_public_key_hex: str,
        protocol_digest: str, signing_key_id: str
        ) -> tuple[Mapping[str, Any], str]:
    from sentientos.experimental_procedural_skill_archive import (
        load_experimental_procedure_archive,
    )
    from tools.score_boolean_procedure_cycle_independent import (
        verify_boolean_procedure_cycle_seed_close_attestation,
    )
    from tools.score_boolean_procedure_cycle_packets import (
        ORACLE, SCORES, SEALED_GROUP, _read_json,
        current_scorer_software_digest,
    )

    if (not isinstance(oracle_public_key_hex, str)
            or not re.fullmatch(r"[0-9a-f]{64}", oracle_public_key_hex)):
        raise ValueError("cycle_source_oracle_public_key_invalid")
    archive, _ = load_experimental_procedure_archive(
        PRIVATE / "qualified-source-archive.json")
    close_receipt = _read_json(path=SCORES / "source-seed-close.result.json",
        owner=ORACLE, group=SEALED_GROUP, mode=0o640)
    source_cohort = _read_source_seed_cohort(
        owner=os.geteuid(), group=PRIVATE.stat().st_gid)
    expected_scorer_digest = current_scorer_software_digest()
    public_key = bytes.fromhex(oracle_public_key_hex)
    source_cohort_digest = _digest(source_cohort)
    source_artifacts = archive.get("source_artifact_digests", [])
    if (archive.get("source_protocol_digest") != protocol_digest
            or not isinstance(source_artifacts, list)
            or protocol_digest not in source_artifacts
            or source_cohort_digest not in source_artifacts
            or close_receipt.get("protocol_digest") != protocol_digest
            or close_receipt.get("signing_key_id") != signing_key_id
            or close_receipt.get("seed_cohort_id")
                != source_cohort.get("seed_cohort_id")
            or not verify_boolean_procedure_cycle_seed_close_attestation(
                receipt=close_receipt, protocol_digest=protocol_digest,
                scorer_software_digest=expected_scorer_digest,
                signing_key_id=signing_key_id, public_key=public_key)
            or close_receipt.get("close_digest") not in source_artifacts):
        raise ValueError("cycle_source_archive_close_binding_invalid")
    return archive, close_receipt["close_digest"]


def _verify_external_source_archive(*, expected_evidence_digest: str,
        owner: int, group: int) -> tuple[Mapping[str, Any], Mapping[str, Any]]:
    """Recheck the saved proof and imported archive inside custodian custody."""
    from sentientos.experimental_procedural_skill_archive import (
        load_experimental_procedure_archive,
    )
    from tools.cognition_cycle_custodian_action import _verify_external_source

    if (not isinstance(expected_evidence_digest, str)
            or not _DIGEST.fullmatch(expected_evidence_digest)):
        raise ValueError("cycle_external_source_evidence_digest_invalid")
    summary_path = PRIVATE / "external-source-evidence-summary.json"
    archive_path = PRIVATE / "qualified-source-archive.json"
    for path in (summary_path, archive_path):
        try:
            descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_CLOEXEC", 0)
                | getattr(os, "O_NOFOLLOW", 0))
            info = os.fstat(descriptor)
            os.close(descriptor)
        except OSError as exc:
            raise ValueError("cycle_external_source_private_archive_invalid") from exc
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != owner
                or info.st_gid != group or stat.S_IMODE(info.st_mode) != 0o440
                or path.resolve(strict=True) != path.absolute()):
            raise ValueError("cycle_external_source_private_archive_invalid")

    evidence = _verify_external_source()
    if (evidence.get("evidence_digest") != expected_evidence_digest
            or evidence.get("production_eligible") is not False
            or evidence.get("fresh_target_qualification_required") is not True
            or evidence.get("historical_process_cost_complete") is not False
            or (summary_path.read_bytes() != _canonical(evidence) + b"\n")):
        raise ValueError("cycle_external_source_evidence_changed")
    archive, _ = load_experimental_procedure_archive(archive_path)
    if archive.get("archive_digest") != evidence.get("archive_digest"):
        raise ValueError("cycle_external_source_archive_binding_invalid")
    return archive, evidence


def _audit_confirmatory_nonoverlap(*, source_seed_cohort: Mapping[str, Any] | None,
        seed_cohort: Mapping[str, Any], cohort: Mapping[str, Any],
        sequence_minimum_depth_certificates: Mapping[str, Mapping[str, Any]]
        | None = None) -> dict[str, int]:
    """Reject reused tasks, contexts, or input strings across experiment stages."""
    from tools.prepare_cognition_cycle_cohort import (
        audit_boolean_procedure_cycle_roster,
    )

    if source_seed_cohort is not None:
        audit_cycle_seed_cohort(cohort=source_seed_cohort)
    audit_cycle_seed_cohort(cohort=seed_cohort)
    audit_boolean_procedure_cycle_roster(cohort=cohort,
        sequence_minimum_depth_certificates=(
            sequence_minimum_depth_certificates))

    def collect(seed: Mapping[str, Any] | None = None,
            cycle: Mapping[str, Any] | None = None):
        tasks = ([row["task"] for row in seed["tasks"]]
            if seed is not None else [])
        if cycle is not None:
            tasks.extend(task for generation in cycle["generations"]
                for task in generation["tasks_by_condition"][
                    cycle["conditions"][0]])
        task_digests = {boolean_procedure_task_digest(task=task)
            for task in tasks}
        contexts = {task["recurrence_context_id"] for task in tasks}
        inputs = {_digest({"input_type": task["input_type"],
            "input": probe["input"]}) for task in tasks
            for probe in task["probe_rows"]}
        return task_digests, contexts, inputs

    source = collect(source_seed_cohort)
    strategy_seed = collect(seed_cohort)
    target = collect(cycle=cohort)
    compared = (((source, strategy_seed), (source, target),
        (strategy_seed, target)) if source_seed_cohort is not None else
        ((strategy_seed, target),))
    for left, right in compared:
        if any(left[index] & right[index] for index in range(3)):
            raise ValueError("cycle_confirmatory_stage_overlap")
    return {"source_seed_task_count": len(source[0]),
        "strategy_seed_task_count": len(strategy_seed[0]),
        "target_task_count": len(target[0]),
        "cross_stage_task_overlap_count": 0,
        "cross_stage_context_overlap_count": 0,
        "cross_stage_input_overlap_count": 0}


def _publish_bundle(*, payloads: Mapping[str, tuple[bytes, int]],
        owner: int, group: int) -> None:
    targets = {name: PRIVATE / name for name in payloads}
    staged: dict[str, Path] = {}
    try:
        for name, (payload, mode) in payloads.items():
            target = targets[name]
            if target.exists() or target.is_symlink():
                info = target.stat(follow_symlinks=False)
                if (target.is_symlink() or not target.is_file()
                        or info.st_uid != owner or info.st_gid != group
                        or stat.S_IMODE(info.st_mode) != mode
                        or target.read_bytes() != payload):
                    raise RuntimeError("cycle_freeze_output_already_exists")
                continue
            descriptor, temporary_name = tempfile.mkstemp(
                prefix=".cycle-freeze-", dir=PRIVATE)
            temporary = Path(temporary_name)
            staged[name] = temporary
            try:
                os.fchown(descriptor, owner, group)
                os.fchmod(descriptor, mode)
                with os.fdopen(descriptor, "wb") as handle:
                    handle.write(payload)
                    handle.flush()
                    os.fsync(handle.fileno())
            except Exception:
                try:
                    os.close(descriptor)
                except OSError:
                    pass
                raise
        for name, temporary in staged.items():
            try:
                os.link(temporary, targets[name])
            except FileExistsError:
                info = targets[name].stat(follow_symlinks=False)
                if (targets[name].is_symlink()
                        or not targets[name].is_file()
                        or info.st_uid != owner or info.st_gid != group
                        or stat.S_IMODE(info.st_mode) != payloads[name][1]
                        or targets[name].read_bytes() != payloads[name][0]):
                    raise RuntimeError("cycle_freeze_output_already_exists")
        directory_fd = os.open(PRIVATE, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        for temporary in staged.values():
            try:
                temporary.unlink()
            except FileNotFoundError:
                pass


def failure_conflict_pilot_protocol_plan(*, repository_root: str | Path
        ) -> dict[str, Any]:
    """Bind a fresh, no-library matched cohort to the native control path."""
    from tools.cognition_cycle_lifecycle_supervisor import (
        TREATMENT_CANDIDATE_EVALUATIONS_PER_ATTEMPT,
        TREATMENT_MAX_ATTEMPTS_PER_TASK,
    )
    from tools.score_boolean_procedure_cycle_packets import (
        current_implementation_file_digests,
        current_scorer_software_digest,
    )
    from tools.search_boolean_procedure_cycle_candidates import (
        _MAX_FAILURE_CONFLICT_PARTIAL_OPERATOR_APPLICATIONS,
    )
    from tools.boolean_procedure_cycle_treatment_binding import (
        TREATMENT_BINDING_SCHEMA_V3,
    )
    from tools.boolean_procedure_cycle_treatment_runner import (
        current_treatment_search_implementation_digest,
    )

    root = Path(repository_root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("failure_conflict_pilot_repository_root_invalid")
    source_archive_digest = _digest(NO_LIBRARY_SOURCE_ARCHIVE)
    design = {
        "schema_version":
            "sentientos.native_failure_conflict_pilot_protocol:v1",
        "cohort_family": "text-procedure-v1",
        "target_tasks_per_generation":
            FAILURE_CONFLICT_PILOT_TASKS_PER_GENERATION,
        "target_depths_by_generation": [list(row) for row in
            FAILURE_CONFLICT_PILOT_DEPTHS_BY_GENERATION],
        "treatment_binding_schema": TREATMENT_BINDING_SCHEMA_V3,
        "treatment_ids": ["primitive", "failure_conflict"],
        "matched_condition": "no-library-no-history",
        "source_material_mode": "empty-procedure-archive",
        "source_archive_digest": source_archive_digest,
        "search_implementation_digest":
            current_treatment_search_implementation_digest(),
        "candidate_evaluations_per_attempt":
            TREATMENT_CANDIDATE_EVALUATIONS_PER_ATTEMPT,
        "maximum_attempts_per_task": TREATMENT_MAX_ATTEMPTS_PER_TASK,
        "maximum_candidate_evaluations_per_task": (
            TREATMENT_CANDIDATE_EVALUATIONS_PER_ATTEMPT
            * TREATMENT_MAX_ATTEMPTS_PER_TASK),
        "maximum_partial_operator_applications_per_attempt":
            _MAX_FAILURE_CONFLICT_PARTIAL_OPERATOR_APPLICATIONS,
        "qualification_feedback": "signed_per_candidate",
        "heldout_scoring":
            "matched_generation_close_after_all_acquisitions_resolve",
        "history_transfer_between_tasks_or_generations": False,
        "model_inference": False,
        "gpu": False,
        "authority": False,
    }
    implementation_files = current_implementation_file_digests()
    scorer_digest = current_scorer_software_digest()
    manifest_digest = _digest(design)
    protocol_digest = _digest({
        "schema_version":
            "sentientos.native_failure_conflict_protocol_binding:v1",
        "manifest_digest": manifest_digest,
        "implementation_file_digests": implementation_files,
        "scorer_software_digest": scorer_digest,
    })
    return {
        "manifest": design,
        "manifest_digest": manifest_digest,
        "protocol_digest": protocol_digest,
        "cycle_design_digest": _digest({"protocol": protocol_digest,
            "stage": "matched-failure-conflict-target-cohort"}),
        "seed_design_digest": _digest({"protocol": protocol_digest,
            "stage": "sealed-no-history-close-roster"}),
        "source_archive_digest": source_archive_digest,
        "implementation_file_digests": implementation_files,
        "scorer_software_digest": scorer_digest,
        "authority": False,
    }


def failure_conflict_cache_ablation_pilot_protocol_plan(*,
        repository_root: str | Path) -> dict[str, Any]:
    """Bind a fresh three-arm cache-on/off failure-control cohort."""
    from tools.boolean_procedure_cycle_treatment_binding import (
        TREATMENT_BINDING_SCHEMA_V6,
    )
    from tools.score_boolean_procedure_cycle_packets import (
        current_implementation_file_digests,
        current_scorer_software_digest,
    )
    from tools.boolean_procedure_cycle_treatment_runner import (
        current_treatment_search_implementation_digest,
    )

    root = Path(repository_root).resolve(strict=True)
    base = failure_conflict_pilot_protocol_plan(
        repository_root=root)
    orchestration_files = FAILURE_CONFLICT_CACHE_ABLATION_ORCHESTRATION_FILES
    orchestration_digests = {}
    for relative in orchestration_files:
        data = (root / relative).read_bytes()
        orchestration_digests[relative] = "sha256:" + hashlib.sha256(
            data).hexdigest()
    design = dict(base["manifest"])
    design.update({
        "schema_version":
            "sentientos.native_failure_conflict_cache_ablation_protocol:v1",
        "treatment_binding_schema": TREATMENT_BINDING_SCHEMA_V6,
        "treatment_ids": ["primitive", "failure_conflict_cached",
            "failure_conflict_uncached"],
        "failure_conflict_noop_cache_modes": {
            "primitive": "not_applicable",
            "failure_conflict_cached": "cached",
            "failure_conflict_uncached": "uncached"},
        "search_implementation_digest":
            current_treatment_search_implementation_digest(),
        "orchestration_file_digests": orchestration_digests,
    })
    implementation_files = current_implementation_file_digests()
    scorer_digest = current_scorer_software_digest()
    manifest_digest = _digest(design)
    protocol_digest = _digest({
        "schema_version":
            "sentientos.native_failure_conflict_cache_ablation_binding:v1",
        "manifest_digest": manifest_digest,
        "implementation_file_digests": implementation_files,
        "scorer_software_digest": scorer_digest,
    })
    return {
        "manifest": design,
        "manifest_digest": manifest_digest,
        "protocol_digest": protocol_digest,
        "cycle_design_digest": _digest({"protocol": protocol_digest,
            "stage": "matched-failure-conflict-cache-ablation-target-cohort"}),
        "seed_design_digest": _digest({"protocol": protocol_digest,
            "stage": "sealed-no-history-close-roster"}),
        "source_archive_digest": base["source_archive_digest"],
        "implementation_file_digests": implementation_files,
        "orchestration_file_digests": orchestration_digests,
        "scorer_software_digest": scorer_digest,
        "authority": False,
    }


def prepare_and_freeze_failure_conflict_cache_ablation_pilot(*,
        cycle_design_digest: str, seed_design_digest: str,
        protocol_digest: str, signing_key_id: str,
        repository_root: str | Path | None = None) -> dict[str, Any]:
    """Freeze an independent matched roster bound to the V6 cache arms."""
    from tools.prepare_cognition_cycle_cohort import (
        audit_boolean_procedure_cycle_roster, audit_cycle_seed_cohort)

    root = (Path(repository_root) if repository_root is not None else
        Path(__file__).resolve().parents[1])
    plan = failure_conflict_cache_ablation_pilot_protocol_plan(
        repository_root=root)
    if (cycle_design_digest != plan["cycle_design_digest"]
            or seed_design_digest != plan["seed_design_digest"]
            or protocol_digest != plan["protocol_digest"]):
        raise ValueError(
            "failure_conflict_cache_ablation_protocol_binding_invalid")
    owner, group = _verify_private_directory()
    cohort, roster_audit = prepare_cognition_cycle_cohort(
        cycle_design_digest=cycle_design_digest,
        target_tasks_per_generation=FAILURE_CONFLICT_PILOT_TASKS_PER_GENERATION,
        target_depths_by_generation=FAILURE_CONFLICT_PILOT_DEPTHS_BY_GENERATION)
    seed_cohort, seed_audit = prepare_cycle_seed_cohort(
        seed_design_digest=seed_design_digest)
    separation = _audit_confirmatory_nonoverlap(source_seed_cohort=None,
        seed_cohort=seed_cohort, cohort=cohort)
    if (not roster_audit["matched_task_rosters_verified"]
            or roster_audit["cross_task_input_overlap_count"] != 0
            or seed_audit["task_count"] < 1):
        raise ValueError("failure_conflict_cache_ablation_roster_invalid")
    freeze = build_failure_conflict_pilot_freeze_record(cohort=cohort,
        seed_cohort=seed_cohort, protocol_digest=protocol_digest,
        signing_key_id=signing_key_id)
    freeze["schema_version"] = FAILURE_CONFLICT_CACHE_ABLATION_FREEZE_SCHEMA
    freeze["orchestration_file_digests"] = plan[
        "orchestration_file_digests"]
    _publish_bundle(payloads={
        "cohort.json": (_canonical(cohort), 0o640),
        "seed-cohort.json": (_canonical(seed_cohort), 0o640),
        "cycle-freeze.json": (_canonical(freeze), 0o440),
    }, owner=owner, group=group)
    return {
        "schema_version":
            "sentientos.native_failure_conflict_cache_ablation_freeze_summary:v1",
        "cohort_digest": freeze["cohort_digest"],
        "seed_cohort_digest": freeze["seed_cohort_digest"],
        "protocol_digest": protocol_digest,
        "source_archive_digest": freeze["source_archive_digest"],
        "generation_count": roster_audit["generation_count"],
        "task_count": roster_audit["unique_task_count"],
        "tasks_per_generation": FAILURE_CONFLICT_PILOT_TASKS_PER_GENERATION,
        "target_depths_by_generation": [list(row) for row in
            FAILURE_CONFLICT_PILOT_DEPTHS_BY_GENERATION],
        "seed_task_count": seed_audit["task_count"],
        "cross_stage_task_overlap_count": separation[
            "cross_stage_task_overlap_count"],
        "cross_stage_context_overlap_count": separation[
            "cross_stage_context_overlap_count"],
        "cross_stage_input_overlap_count": separation[
            "cross_stage_input_overlap_count"],
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "model_inference": False,
        "gpu": False,
        "nonoverlap_audit_digest": _digest(separation),
        "authority": False,
    }


def fail_fast_support_pilot_protocol_plan(*, repository_root: str | Path
        ) -> dict[str, Any]:
    """Bind a fresh matched full-row versus fail-fast CPU cohort."""
    from tools.cognition_cycle_lifecycle_supervisor import (
        TREATMENT_CANDIDATE_EVALUATIONS_PER_ATTEMPT,
        TREATMENT_MAX_ATTEMPTS_PER_TASK,
    )
    from tools.score_boolean_procedure_cycle_packets import (
        current_implementation_file_digests,
        current_scorer_software_digest,
    )
    from tools.boolean_procedure_cycle_treatment_binding import (
        TREATMENT_BINDING_SCHEMA_V4,
    )
    from tools.boolean_procedure_cycle_treatment_runner import (
        current_treatment_search_implementation_digest,
    )

    root = Path(repository_root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("fail_fast_support_pilot_repository_root_invalid")
    source_archive_digest = _digest(NO_LIBRARY_SOURCE_ARCHIVE)
    design = {
        "schema_version":
            "sentientos.native_fail_fast_support_pilot_protocol:v1",
        "cohort_family": "text-procedure-v1",
        "target_tasks_per_generation":
            FAIL_FAST_SUPPORT_PILOT_TASKS_PER_GENERATION,
        "target_depths_by_generation": [list(row) for row in
            FAIL_FAST_SUPPORT_PILOT_DEPTHS_BY_GENERATION],
        "treatment_binding_schema": TREATMENT_BINDING_SCHEMA_V4,
        "treatment_ids": ["primitive", "fail_fast"],
        "matched_condition": "no-library-no-history",
        "source_material_mode": "empty-procedure-archive",
        "source_archive_digest": source_archive_digest,
        "support_evaluation_modes": {"primitive": "full",
            "fail_fast": "stop-after-first-mismatch"},
        "search_implementation_digest":
            current_treatment_search_implementation_digest(),
        "candidate_evaluations_per_attempt":
            TREATMENT_CANDIDATE_EVALUATIONS_PER_ATTEMPT,
        "maximum_attempts_per_task": TREATMENT_MAX_ATTEMPTS_PER_TASK,
        "maximum_candidate_evaluations_per_task": (
            TREATMENT_CANDIDATE_EVALUATIONS_PER_ATTEMPT
            * TREATMENT_MAX_ATTEMPTS_PER_TASK),
        "qualification_feedback": "signed_per_candidate",
        "heldout_scoring":
            "matched_generation_close_after_all_acquisitions_resolve",
        "history_transfer_between_tasks_or_generations": False,
        "model_inference": False,
        "gpu": False,
        "authority": False,
    }
    implementation_files = current_implementation_file_digests()
    scorer_digest = current_scorer_software_digest()
    manifest_digest = _digest(design)
    protocol_digest = _digest({
        "schema_version":
            "sentientos.native_fail_fast_support_protocol_binding:v1",
        "manifest_digest": manifest_digest,
        "implementation_file_digests": implementation_files,
        "scorer_software_digest": scorer_digest,
    })
    return {
        "manifest": design,
        "manifest_digest": manifest_digest,
        "protocol_digest": protocol_digest,
        "cycle_design_digest": _digest({"protocol": protocol_digest,
            "stage": "matched-fail-fast-support-search-cohort"}),
        "seed_design_digest": _digest({"protocol": protocol_digest,
            "stage": "sealed-fail-fast-support-close-roster"}),
        "source_archive_digest": source_archive_digest,
        "implementation_file_digests": implementation_files,
        "scorer_software_digest": scorer_digest,
        "authority": False,
    }


def shared_prefix_support_pilot_protocol_plan(*, repository_root: str | Path
        ) -> dict[str, Any]:
    """Bind a fresh matched primitive/fail-fast/shared-prefix CPU cohort."""
    from tools.cognition_cycle_lifecycle_supervisor import (
        TREATMENT_CANDIDATE_EVALUATIONS_PER_ATTEMPT,
        TREATMENT_MAX_ATTEMPTS_PER_TASK,
    )
    from tools.score_boolean_procedure_cycle_packets import (
        current_implementation_file_digests,
        current_scorer_software_digest,
    )
    from tools.boolean_procedure_cycle_treatment_binding import (
        TREATMENT_BINDING_SCHEMA_V5,
    )
    from tools.boolean_procedure_cycle_treatment_runner import (
        current_treatment_search_implementation_digest,
    )

    root = Path(repository_root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("shared_prefix_support_pilot_repository_root_invalid")
    source_archive_digest = _digest(NO_LIBRARY_SOURCE_ARCHIVE)
    design = {
        "schema_version":
            "sentientos.native_shared_prefix_support_pilot_protocol:v1",
        "cohort_family": "text-procedure-v1",
        "target_tasks_per_generation":
            FAIL_FAST_SUPPORT_PILOT_TASKS_PER_GENERATION,
        "target_depths_by_generation": [list(row) for row in
            FAIL_FAST_SUPPORT_PILOT_DEPTHS_BY_GENERATION],
        "treatment_binding_schema": TREATMENT_BINDING_SCHEMA_V5,
        "treatment_ids": ["primitive", "fail_fast", "shared_prefix"],
        "matched_condition": "no-library-no-history",
        "source_material_mode": "empty-procedure-archive",
        "source_archive_digest": source_archive_digest,
        "support_evaluation_modes": {"primitive": "full",
            "fail_fast": "stop-after-first-mismatch",
            "shared_prefix": "stop-after-first-mismatch"},
        "prefix_execution_modes": {"primitive": "none",
            "fail_fast": "none", "shared_prefix": "shared-exact-prefix"},
        "shared_prefix_cache_capacity": 8192,
        "search_implementation_digest":
            current_treatment_search_implementation_digest(),
        "candidate_evaluations_per_attempt":
            TREATMENT_CANDIDATE_EVALUATIONS_PER_ATTEMPT,
        "maximum_attempts_per_task": TREATMENT_MAX_ATTEMPTS_PER_TASK,
        "maximum_candidate_evaluations_per_task": (
            TREATMENT_CANDIDATE_EVALUATIONS_PER_ATTEMPT
            * TREATMENT_MAX_ATTEMPTS_PER_TASK),
        "qualification_feedback": "signed_per_candidate",
        "heldout_scoring":
            "matched_generation_close_after_all_acquisitions_resolve",
        "history_transfer_between_tasks_or_generations": False,
        "model_inference": False,
        "gpu": False,
        "authority": False,
    }
    implementation_files = current_implementation_file_digests()
    scorer_digest = current_scorer_software_digest()
    manifest_digest = _digest(design)
    protocol_digest = _digest({
        "schema_version":
            "sentientos.native_shared_prefix_support_protocol_binding:v1",
        "manifest_digest": manifest_digest,
        "implementation_file_digests": implementation_files,
        "scorer_software_digest": scorer_digest,
    })
    return {
        "manifest": design,
        "manifest_digest": manifest_digest,
        "protocol_digest": protocol_digest,
        "cycle_design_digest": _digest({"protocol": protocol_digest,
            "stage": "matched-shared-prefix-support-search-cohort"}),
        "seed_design_digest": _digest({"protocol": protocol_digest,
            "stage": "sealed-shared-prefix-support-close-roster"}),
        "source_archive_digest": source_archive_digest,
        "implementation_file_digests": implementation_files,
        "scorer_software_digest": scorer_digest,
        "authority": False,
    }


def build_failure_conflict_pilot_freeze_record(*, cohort: Mapping[str, Any],
        seed_cohort: Mapping[str, Any], protocol_digest: str,
        signing_key_id: str) -> dict[str, Any]:
    """Bind the matched no-library cohort without an unrelated source stage."""
    from tools.score_boolean_procedure_cycle_packets import (
        current_implementation_file_digests,
        current_scorer_software_digest,
    )

    if (not isinstance(protocol_digest, str)
            or not _DIGEST.fullmatch(protocol_digest)
            or not isinstance(signing_key_id, str)
            or not _KEY_ID.fullmatch(signing_key_id)):
        raise ValueError("failure_conflict_pilot_freeze_input_invalid")
    roster_audit = audit_boolean_procedure_cycle_roster(cohort=cohort)
    seed_audit = audit_cycle_seed_cohort(cohort=seed_cohort)
    if (not roster_audit["matched_task_rosters_verified"]
            or roster_audit["cross_task_input_overlap_count"] != 0
            or seed_audit["task_count"] < 1):
        raise ValueError("failure_conflict_pilot_roster_invalid")
    source_archive_digest = _digest(NO_LIBRARY_SOURCE_ARCHIVE)
    return {
        "schema_version": FAILURE_CONFLICT_PILOT_FREEZE_SCHEMA,
        "cohort_digest": _digest(cohort),
        "seed_cohort_digest": _digest(seed_cohort),
        "source_archive_digest": source_archive_digest,
        "source_close_digest": None,
        "source_mode": "empty_procedure_archive",
        "protocol_digest": protocol_digest,
        "scorer_software_digest": current_scorer_software_digest(),
        "signing_key_id": signing_key_id,
        "implementation_file_digests": current_implementation_file_digests(),
        "authority": False,
    }


def prepare_and_freeze_failure_conflict_pilot(*,
        cycle_design_digest: str, seed_design_digest: str,
        protocol_digest: str, signing_key_id: str,
        repository_root: str | Path | None = None) -> dict[str, Any]:
    """Custodian-freeze a new three-generation matched no-library roster."""
    root = (Path(repository_root) if repository_root is not None else
        Path(__file__).resolve().parents[1])
    plan = failure_conflict_pilot_protocol_plan(repository_root=root)
    if (cycle_design_digest != plan["cycle_design_digest"]
            or seed_design_digest != plan["seed_design_digest"]
            or protocol_digest != plan["protocol_digest"]):
        raise ValueError("failure_conflict_pilot_protocol_binding_invalid")
    owner, group = _verify_private_directory()
    cohort, roster_audit = prepare_cognition_cycle_cohort(
        cycle_design_digest=cycle_design_digest,
        target_tasks_per_generation=(
            FAILURE_CONFLICT_PILOT_TASKS_PER_GENERATION),
        target_depths_by_generation=(
            FAILURE_CONFLICT_PILOT_DEPTHS_BY_GENERATION))
    seed_cohort, seed_audit = prepare_cycle_seed_cohort(
        seed_design_digest=seed_design_digest)
    separation = _audit_confirmatory_nonoverlap(source_seed_cohort=None,
        seed_cohort=seed_cohort, cohort=cohort)
    freeze = build_failure_conflict_pilot_freeze_record(cohort=cohort,
        seed_cohort=seed_cohort, protocol_digest=protocol_digest,
        signing_key_id=signing_key_id)
    _publish_bundle(payloads={
        "cohort.json": (_canonical(cohort), 0o640),
        "seed-cohort.json": (_canonical(seed_cohort), 0o640),
        "cycle-freeze.json": (_canonical(freeze), 0o440),
    }, owner=owner, group=group)
    return {
        "schema_version":
            "sentientos.native_failure_conflict_pilot_freeze_summary:v1",
        "cohort_digest": freeze["cohort_digest"],
        "seed_cohort_digest": freeze["seed_cohort_digest"],
        "protocol_digest": protocol_digest,
        "source_archive_digest": freeze["source_archive_digest"],
        "generation_count": roster_audit["generation_count"],
        "task_count": roster_audit["unique_task_count"],
        "tasks_per_generation":
            FAILURE_CONFLICT_PILOT_TASKS_PER_GENERATION,
        "target_depths_by_generation": [list(row) for row in
            FAILURE_CONFLICT_PILOT_DEPTHS_BY_GENERATION],
        "seed_task_count": seed_audit["task_count"],
        "cross_stage_task_overlap_count": separation[
            "cross_stage_task_overlap_count"],
        "cross_stage_context_overlap_count": separation[
            "cross_stage_context_overlap_count"],
        "cross_stage_input_overlap_count": separation[
            "cross_stage_input_overlap_count"],
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "model_inference": False,
        "gpu": False,
        "authority": False,
    }


def build_fail_fast_support_pilot_freeze_record(*, cohort: Mapping[str, Any],
        seed_cohort: Mapping[str, Any], protocol_digest: str,
        signing_key_id: str) -> dict[str, Any]:
    """Bind a fresh matched full-row versus fail-fast cohort."""
    from tools.score_boolean_procedure_cycle_packets import (
        current_implementation_file_digests,
        current_scorer_software_digest,
    )

    if (not isinstance(protocol_digest, str)
            or not _DIGEST.fullmatch(protocol_digest)
            or not isinstance(signing_key_id, str)
            or not _KEY_ID.fullmatch(signing_key_id)):
        raise ValueError("fail_fast_support_pilot_freeze_input_invalid")
    roster_audit = audit_boolean_procedure_cycle_roster(cohort=cohort)
    seed_audit = audit_cycle_seed_cohort(cohort=seed_cohort)
    if (roster_audit["generation_count"] != 3
            or roster_audit["unique_task_count"]
                != 3 * FAIL_FAST_SUPPORT_PILOT_TASKS_PER_GENERATION
            or not roster_audit["matched_task_rosters_verified"]
            or roster_audit["cross_task_input_overlap_count"] != 0
            or seed_audit["task_count"] < 1):
        raise ValueError("fail_fast_support_pilot_roster_invalid")
    return {
        "schema_version": FAIL_FAST_SUPPORT_PILOT_FREEZE_SCHEMA,
        "cohort_digest": _digest(cohort),
        "seed_cohort_digest": _digest(seed_cohort),
        "source_archive_digest": _digest(NO_LIBRARY_SOURCE_ARCHIVE),
        "source_close_digest": None,
        "source_mode": "empty_procedure_archive",
        "protocol_digest": protocol_digest,
        "scorer_software_digest": current_scorer_software_digest(),
        "signing_key_id": signing_key_id,
        "implementation_file_digests": current_implementation_file_digests(),
        "authority": False,
    }


def prepare_and_freeze_fail_fast_support_pilot(*,
        cycle_design_digest: str, seed_design_digest: str,
        protocol_digest: str, signing_key_id: str,
        repository_root: str | Path | None = None) -> dict[str, Any]:
    """Custodian-freeze a new, three-generation matched CPU cohort."""
    root = (Path(repository_root) if repository_root is not None else
        Path(__file__).resolve().parents[1])
    plan = fail_fast_support_pilot_protocol_plan(repository_root=root)
    if (cycle_design_digest != plan["cycle_design_digest"]
            or seed_design_digest != plan["seed_design_digest"]
            or protocol_digest != plan["protocol_digest"]):
        raise ValueError("fail_fast_support_pilot_protocol_binding_invalid")
    owner, group = _verify_private_directory()
    cohort, roster_audit = prepare_cognition_cycle_cohort(
        cycle_design_digest=cycle_design_digest,
        target_tasks_per_generation=FAIL_FAST_SUPPORT_PILOT_TASKS_PER_GENERATION,
        target_depths_by_generation=FAIL_FAST_SUPPORT_PILOT_DEPTHS_BY_GENERATION)
    seed_cohort, seed_audit = prepare_cycle_seed_cohort(
        seed_design_digest=seed_design_digest)
    separation = _audit_confirmatory_nonoverlap(source_seed_cohort=None,
        seed_cohort=seed_cohort, cohort=cohort)
    freeze = build_fail_fast_support_pilot_freeze_record(cohort=cohort,
        seed_cohort=seed_cohort, protocol_digest=protocol_digest,
        signing_key_id=signing_key_id)
    _publish_bundle(payloads={
        "cohort.json": (_canonical(cohort), 0o640),
        "seed-cohort.json": (_canonical(seed_cohort), 0o640),
        "cycle-freeze.json": (_canonical(freeze), 0o440),
    }, owner=owner, group=group)
    return {
        "schema_version":
            "sentientos.native_fail_fast_support_pilot_freeze_summary:v1",
        "cohort_digest": freeze["cohort_digest"],
        "seed_cohort_digest": freeze["seed_cohort_digest"],
        "protocol_digest": protocol_digest,
        "source_archive_digest": freeze["source_archive_digest"],
        "generation_count": roster_audit["generation_count"],
        "task_count": roster_audit["unique_task_count"],
        "tasks_per_generation": FAIL_FAST_SUPPORT_PILOT_TASKS_PER_GENERATION,
        "target_depths_by_generation": [list(row) for row in
            FAIL_FAST_SUPPORT_PILOT_DEPTHS_BY_GENERATION],
        "seed_task_count": seed_audit["task_count"],
        "cross_stage_task_overlap_count": separation[
            "cross_stage_task_overlap_count"],
        "cross_stage_context_overlap_count": separation[
            "cross_stage_context_overlap_count"],
        "cross_stage_input_overlap_count": separation[
            "cross_stage_input_overlap_count"],
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "model_inference": False,
        "gpu": False,
        "authority": False,
    }


def build_shared_prefix_support_pilot_freeze_record(*,
        cohort: Mapping[str, Any], seed_cohort: Mapping[str, Any],
        protocol_digest: str, signing_key_id: str) -> dict[str, Any]:
    """Bind a fresh matched three-arm search-control roster."""
    from tools.score_boolean_procedure_cycle_packets import (
        current_implementation_file_digests,
        current_scorer_software_digest,
    )

    if (not isinstance(protocol_digest, str)
            or not _DIGEST.fullmatch(protocol_digest)
            or not isinstance(signing_key_id, str)
            or not _KEY_ID.fullmatch(signing_key_id)):
        raise ValueError("shared_prefix_support_pilot_freeze_input_invalid")
    roster_audit = audit_boolean_procedure_cycle_roster(cohort=cohort)
    seed_audit = audit_cycle_seed_cohort(cohort=seed_cohort)
    if (roster_audit["generation_count"] != 3
            or roster_audit["unique_task_count"]
                != 3 * FAIL_FAST_SUPPORT_PILOT_TASKS_PER_GENERATION
            or not roster_audit["matched_task_rosters_verified"]
            or roster_audit["cross_task_input_overlap_count"] != 0
            or seed_audit["task_count"] < 1):
        raise ValueError("shared_prefix_support_pilot_roster_invalid")
    return {
        "schema_version": SHARED_PREFIX_SUPPORT_PILOT_FREEZE_SCHEMA,
        "cohort_digest": _digest(cohort),
        "seed_cohort_digest": _digest(seed_cohort),
        "source_archive_digest": _digest(NO_LIBRARY_SOURCE_ARCHIVE),
        "source_close_digest": None,
        "source_mode": "empty_procedure_archive",
        "protocol_digest": protocol_digest,
        "scorer_software_digest": current_scorer_software_digest(),
        "signing_key_id": signing_key_id,
        "implementation_file_digests": current_implementation_file_digests(),
        "authority": False,
    }


def prepare_and_freeze_shared_prefix_support_pilot(*,
        cycle_design_digest: str, seed_design_digest: str,
        protocol_digest: str, signing_key_id: str,
        repository_root: str | Path | None = None) -> dict[str, Any]:
    """Custodian-freeze a new matched three-generation CPU cohort."""
    root = (Path(repository_root) if repository_root is not None else
        Path(__file__).resolve().parents[1])
    plan = shared_prefix_support_pilot_protocol_plan(repository_root=root)
    if (cycle_design_digest != plan["cycle_design_digest"]
            or seed_design_digest != plan["seed_design_digest"]
            or protocol_digest != plan["protocol_digest"]):
        raise ValueError("shared_prefix_support_pilot_protocol_binding_invalid")
    owner, group = _verify_private_directory()
    cohort, roster_audit = prepare_cognition_cycle_cohort(
        cycle_design_digest=cycle_design_digest,
        target_tasks_per_generation=FAIL_FAST_SUPPORT_PILOT_TASKS_PER_GENERATION,
        target_depths_by_generation=FAIL_FAST_SUPPORT_PILOT_DEPTHS_BY_GENERATION)
    seed_cohort, seed_audit = prepare_cycle_seed_cohort(
        seed_design_digest=seed_design_digest)
    separation = _audit_confirmatory_nonoverlap(source_seed_cohort=None,
        seed_cohort=seed_cohort, cohort=cohort)
    freeze = build_shared_prefix_support_pilot_freeze_record(cohort=cohort,
        seed_cohort=seed_cohort, protocol_digest=protocol_digest,
        signing_key_id=signing_key_id)
    _publish_bundle(payloads={
        "cohort.json": (_canonical(cohort), 0o640),
        "seed-cohort.json": (_canonical(seed_cohort), 0o640),
        "cycle-freeze.json": (_canonical(freeze), 0o440),
    }, owner=owner, group=group)
    return {
        "schema_version":
            "sentientos.native_shared_prefix_support_pilot_freeze_summary:v1",
        "cohort_digest": freeze["cohort_digest"],
        "seed_cohort_digest": freeze["seed_cohort_digest"],
        "protocol_digest": protocol_digest,
        "source_archive_digest": freeze["source_archive_digest"],
        "generation_count": roster_audit["generation_count"],
        "task_count": roster_audit["unique_task_count"],
        "tasks_per_generation": FAIL_FAST_SUPPORT_PILOT_TASKS_PER_GENERATION,
        "target_depths_by_generation": [list(row) for row in
            FAIL_FAST_SUPPORT_PILOT_DEPTHS_BY_GENERATION],
        "seed_task_count": seed_audit["task_count"],
        "cross_stage_task_overlap_count": separation[
            "cross_stage_task_overlap_count"],
        "cross_stage_context_overlap_count": separation[
            "cross_stage_context_overlap_count"],
        "cross_stage_input_overlap_count": separation[
            "cross_stage_input_overlap_count"],
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "model_inference": False,
        "gpu": False,
        "authority": False,
    }


def prepare_and_freeze_cycle_cohorts(*, cycle_design_digest: str,
        seed_design_digest: str, protocol_digest: str,
        signing_key_id: str, oracle_public_key_hex: str,
        target_tasks_per_generation: int = TARGET_TASKS_PER_GENERATION,
        target_family: str = TEXT_COHORT_FAMILY,
        target_depths_by_generation: Sequence[Any] | None = None,
        target_profile_ids_by_generation: Sequence[Any] | None = None,
        external_source_evidence_digest: str | None = None
        ) -> dict[str, Any]:
    """Generate disjoint confirmatory rosters bound to the source archive."""
    if (not isinstance(target_family, str)
            or target_family not in COHORT_FAMILIES
            or (target_family == SEQUENCE_COHORT_FAMILY
                and target_tasks_per_generation not in {
                    TARGET_TASKS_PER_GENERATION,
                    SEQUENCE_BALANCED_TASKS_PER_GENERATION})):
        raise ValueError("cycle_target_family_invalid")
    if target_depths_by_generation is not None:
        schedule = target_depths_by_generation
        flat_schedule = (isinstance(schedule, (tuple, list))
            and len(schedule) == 3
            and all(type(depth) is int and depth in {1, 2, 3}
                for depth in schedule))
        task_schedule = (isinstance(schedule, (tuple, list))
            and len(schedule) == 3
            and all(isinstance(depths, (tuple, list))
                and len(depths) == target_tasks_per_generation
                and all(type(depth) is int and depth in {1, 2, 3}
                    for depth in depths) for depths in schedule))
        if target_family != TEXT_COHORT_FAMILY:
            raise ValueError("cycle_target_depth_schedule_requires_text_family")
        if not (flat_schedule or task_schedule):
            raise ValueError("cycle_target_depth_schedule_invalid")
    if (external_source_evidence_digest is not None
            and target_family != SEQUENCE_COHORT_FAMILY):
        raise ValueError("cycle_external_source_requires_sequence_family")
    owner, group = _verify_private_directory()
    if external_source_evidence_digest is None:
        source_seed_cohort = _read_source_seed_cohort(owner=owner, group=group)
        source_archive, source_close_digest = _verify_source_archive_close(
            oracle_public_key_hex=oracle_public_key_hex,
            protocol_digest=protocol_digest, signing_key_id=signing_key_id)
        external_source_evidence = None
    else:
        source_seed_cohort = None
        source_archive, external_source_evidence = _verify_external_source_archive(
            expected_evidence_digest=external_source_evidence_digest,
            owner=owner, group=group)
        source_close_digest = None
    source_archive_digest = source_archive["archive_digest"]
    if target_family == TEXT_COHORT_FAMILY:
        cohort, cohort_audit = prepare_cognition_cycle_cohort(
            cycle_design_digest=cycle_design_digest,
            target_tasks_per_generation=target_tasks_per_generation,
            target_depths_by_generation=target_depths_by_generation,
            target_profile_ids_by_generation=(
                target_profile_ids_by_generation))
        sequence_audit = None
    elif target_family == SEQUENCE_COHORT_FAMILY:
        if target_tasks_per_generation not in {
                TARGET_TASKS_PER_GENERATION,
                SEQUENCE_BALANCED_TASKS_PER_GENERATION}:
            raise ValueError("cycle_sequence_task_count_unsupported")
        cohort, sequence_audit = prepare_sequence_cycle_cohort(
            cycle_design_digest=cycle_design_digest,
            source_archive=source_archive,
            target_tasks_per_generation=target_tasks_per_generation)
        cohort_audit = sequence_audit["roster_audit"]
    else:
        raise ValueError("cycle_target_family_invalid")
    seed_cohort, seed_audit = prepare_cycle_seed_cohort(
        seed_design_digest=seed_design_digest,
        target_cohort=(cohort if target_family == SEQUENCE_COHORT_FAMILY
            else None))
    separation = _audit_confirmatory_nonoverlap(
        source_seed_cohort=source_seed_cohort, seed_cohort=seed_cohort,
        cohort=cohort,
        sequence_minimum_depth_certificates=(
            {item["task_digest"]:
                item["independent_minimum_depth_certificate"]
                for item in sequence_audit["task_prefreeze_audits"]}
            if sequence_audit is not None else None))
    freeze = build_cycle_freeze_record(cohort=cohort,
        seed_cohort=seed_cohort, protocol_digest=protocol_digest,
        signing_key_id=signing_key_id,
        source_archive_digest=source_archive_digest,
        source_close_digest=source_close_digest,
        external_source_evidence_digest=(
            external_source_evidence["evidence_digest"]
            if external_source_evidence is not None else None),
        source_archive=(source_archive if sequence_audit is not None else None))
    payloads = {
        "cohort.json": (_canonical(cohort), 0o640),
        "seed-cohort.json": (_canonical(seed_cohort), 0o640),
        "cycle-freeze.json": (_canonical(freeze), 0o440),
    }
    _publish_bundle(payloads=payloads, owner=owner, group=group)
    result = {
        "cohort_digest": freeze["cohort_digest"],
        "seed_cohort_digest": freeze["seed_cohort_digest"],
        "protocol_digest": protocol_digest,
        "source_archive_digest": source_archive_digest,
        "source_close_digest": source_close_digest,
        "scorer_software_digest": freeze["scorer_software_digest"],
        "cycle_task_count": cohort_audit["unique_task_count"],
        "target_tasks_per_generation": target_tasks_per_generation,
        "target_family": target_family,
        "sequence_prefreeze_audit_digest": (
            sequence_audit.get("audit_digest")
            if isinstance(sequence_audit, Mapping) else None),
        "sequence_depth_audit_digest": (
            freeze["sequence_depth_audit"].get("audit_digest")
            if isinstance(freeze.get("sequence_depth_audit"), Mapping)
            else None),
        "seed_task_count": seed_audit["task_count"],
        "seed_strategy_priority_counts": seed_audit[
            "strategy_priority_counts"],
        "stage_separation": separation,
        "answer_values_recorded": False,
        "authority": False,
    }
    if external_source_evidence is not None:
        result["external_source_evidence_digest"] = (
            external_source_evidence["evidence_digest"])
    return result


def prepare_and_freeze_source_cycle_cohort(*, source_design_digest: str,
        protocol_digest: str, signing_key_id: str,
        operator_profile_ids_by_generation: Sequence[str | None] | None = None
        ) -> dict[str, Any]:
    """Generate and freeze a disjoint source cohort before archive creation."""
    owner, group = _verify_private_directory()
    source_seed_cohort, source_audit = prepare_cycle_seed_cohort(
        seed_design_digest=source_design_digest,
        operator_profile_ids_by_generation=(
            operator_profile_ids_by_generation))
    freeze = build_source_cycle_freeze_record(
        source_seed_cohort=source_seed_cohort,
        protocol_digest=protocol_digest, signing_key_id=signing_key_id)
    _publish_bundle(payloads={
        SOURCE_SEED_COHORT_NAME: (_canonical(source_seed_cohort), 0o640),
        SOURCE_FREEZE_NAME: (_canonical(freeze), 0o440),
    }, owner=owner, group=group)
    result = {
        "source_seed_cohort_digest": freeze["source_seed_cohort_digest"],
        "protocol_digest": protocol_digest,
        "scorer_software_digest": freeze["scorer_software_digest"],
        "source_task_count": source_audit["task_count"],
        "source_strategy_priority_counts": source_audit[
            "strategy_priority_counts"],
        "answer_values_recorded": False,
        "authority": False,
    }
    if operator_profile_ids_by_generation is not None:
        result["operator_profile_ids_by_generation"] = source_audit[
            "operator_profile_ids_by_generation"]
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cycle-design-digest")
    parser.add_argument("--seed-design-digest", required=True)
    parser.add_argument("--protocol-digest", required=True)
    parser.add_argument("--signing-key-id", required=True)
    parser.add_argument("--oracle-public-key-hex", required=True)
    parser.add_argument("--target-tasks-per-generation", type=int,
        default=TARGET_TASKS_PER_GENERATION)
    parser.add_argument("--target-family", choices=sorted(COHORT_FAMILIES),
        default=TEXT_COHORT_FAMILY)
    parser.add_argument("--source-bootstrap", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.source_bootstrap:
            if args.cycle_design_digest:
                raise ValueError("cycle_source_freeze_arguments_invalid")
            result = prepare_and_freeze_source_cycle_cohort(
                source_design_digest=args.seed_design_digest,
                protocol_digest=args.protocol_digest,
                signing_key_id=args.signing_key_id)
        else:
            if not args.cycle_design_digest:
                raise ValueError("cycle_freeze_design_digest_required")
            result = prepare_and_freeze_cycle_cohorts(
                cycle_design_digest=args.cycle_design_digest,
                seed_design_digest=args.seed_design_digest,
                protocol_digest=args.protocol_digest,
                signing_key_id=args.signing_key_id,
                oracle_public_key_hex=args.oracle_public_key_hex,
                target_tasks_per_generation=(
                    args.target_tasks_per_generation),
                target_family=args.target_family)
    except (OSError, ValueError, RuntimeError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
