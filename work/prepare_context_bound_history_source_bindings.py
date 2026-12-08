"""Prepare private context-bound candidate bundles after source execution.

This CPU-only bridge rechecks all source runs, issues owner evidence from the
resident history store, and binds each usable candidate to its v7 source
plans. It accepts no target cohort or target scoring material.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import sys
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath
from typing import Any, Mapping


REPOSITORY = Path(__file__).resolve().parents[1]
SCORE_NAME = "variable-mapping-source-task-score.json"
OUTPUT_SCHEMA = "sentientos.context_bound_source_candidate_bank:v1"
CANDIDATE_SOURCE_RUN_INDEX = 1
FREEZE_PATH = (REPOSITORY / "work"
    / "context_bound_history_source_binding_freeze_20261207.json")
MAX_JSON_BYTES = 8_000_000
BINDING_DEPENDENCY_PATHS = (
    "scripts/prepare_variable_mapping_source_task.py",
    "work/audit_variable_mapping_history_candidates.py",
    "work/verified_history_support_evidence.py",
    "sentientos/resident_developmental_cognition.py",
    "sentientos/developmental_history_intervention_experiment.py",
    "sentientos/resident_developmental_writeback.py",
    "sentientos/governed_local_model_invocation.py",
    "sentientos/rootless_experimental_ollama_epistemic_session.py",
    "work/score_history_derived_relation_candidate.py",
    "work/rootless_history_boundary_campaign.py",
    "work/negative_guidance_intervention.py",
)

sys.path.insert(0, str(REPOSITORY))

from work.negative_guidance_intervention import digest


def _private_directory(path: Path) -> Path:
    absolute = path.absolute()
    if any(parent.is_symlink() for parent in (absolute, *absolute.parents)):
        raise ValueError("context_source_path_symlink_invalid")
    try:
        resolved = absolute.resolve(strict=True)
    except OSError as exc:
        raise ValueError("context_source_directory_missing") from exc
    metadata = resolved.stat()
    if (not resolved.is_dir()
            or stat.S_IMODE(metadata.st_mode) & 0o077):
        raise ValueError("context_source_directory_not_private")
    return resolved


def _private_file(path: Path, *, workspace: Path) -> tuple[Path, bytes]:
    absolute = path.absolute()
    if (any(parent.is_symlink() for parent in (absolute, *absolute.parents))
            or absolute.is_symlink()):
        raise ValueError("context_source_file_symlink_invalid")
    try:
        resolved = absolute.resolve(strict=True)
    except OSError as exc:
        raise ValueError("context_source_file_missing") from exc
    try:
        resolved.relative_to(workspace)
    except ValueError as exc:
        raise ValueError("context_source_file_outside_workspace") from exc
    metadata = resolved.stat()
    if (not resolved.is_file()
            or stat.S_IMODE(metadata.st_mode) & 0o077
            or metadata.st_size > MAX_JSON_BYTES):
        raise ValueError("context_source_file_not_private_or_oversized")
    return resolved, resolved.read_bytes()


def _read_object(path: Path, *, workspace: Path) -> dict[str, Any]:
    _resolved, raw = _private_file(path, workspace=workspace)
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("context_source_json_invalid") from exc
    if not isinstance(value, dict):
        raise ValueError("context_source_json_object_required")
    return value


def _write_private(path: Path, value: Mapping[str, Any]) -> str:
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    os.chmod(path, 0o600)
    return hashlib.sha256(raw).hexdigest()


def _implementation_sha256() -> str:
    source = Path(__file__).read_text(encoding="utf-8")
    normalized = source.replace("\r\n", "\n").encode("utf-8")
    return hashlib.sha256(normalized).hexdigest()


def _dependency_sha256() -> dict[str, str]:
    result = {}
    for relative in BINDING_DEPENDENCY_PATHS:
        path = REPOSITORY / relative
        if path.is_symlink() or not path.is_file():
            raise ValueError("context_source_dependency_missing_or_symlink")
        normalized = path.read_text(encoding="utf-8").replace(
            "\r\n", "\n").encode("utf-8")
        result[relative] = hashlib.sha256(normalized).hexdigest()
    return result


def _read_freeze() -> dict[str, Any]:
    if FREEZE_PATH.is_symlink() or not FREEZE_PATH.is_file():
        raise ValueError("context_source_freeze_missing_or_invalid")
    try:
        freeze = json.loads(FREEZE_PATH.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("context_source_freeze_invalid") from exc
    if not isinstance(freeze, dict):
        raise ValueError("context_source_freeze_invalid")
    body = {key: value for key, value in freeze.items()
        if key != "freeze_digest"}
    if (freeze.get("schema_version")
            != "sentientos.context_bound_source_binding_freeze:v1"
            or freeze.get("freeze_digest") != digest(body)
            or freeze.get("binding_implementation_sha256")
                != _implementation_sha256()
            or freeze.get("binding_dependency_sha256")
                != _dependency_sha256()
            or freeze.get("candidate_source_run_index")
                != CANDIDATE_SOURCE_RUN_INDEX
            or freeze.get("candidate_selection_rule")
                != "predeclared_source_run_index_1_no_fallback"
            or freeze.get("source_run_count_per_pair") != 3
            or freeze.get("source_pair_count") != 18
            or freeze.get("source_slot_count") != 54
            or freeze.get("source_task_family_id")
                != "integer_affine_prediction"
            or freeze.get("maximum_candidate_count") != 18
            or freeze.get("target_scoring_keys_read") is not False
            or freeze.get("target_heldout_outputs_read") is not False
            or freeze.get("model_inference_performed_by_bridge") is not False
            or freeze.get("candidate_authority") is not False
            or freeze.get("resident_integration") is not False):
        raise ValueError("context_source_freeze_binding_invalid")
    return freeze


def _run_root_map(values: list[str]) -> dict[str, Path]:
    result: dict[str, Path] = {}
    for value in values:
        run_id, separator, raw_path = value.partition("=")
        if (not separator or not run_id
                or re.fullmatch(r"[A-Za-z0-9_-]{1,128}", run_id) is None
                or not raw_path):
            raise ValueError("context_source_run_binding_invalid")
        if run_id in result:
            raise ValueError("context_source_run_binding_duplicate")
        result[run_id] = Path(raw_path)
    return result


def prepare(*, workspace_root: Path, history_root: Path,
        cycle_index: Path, cohort_plan_path: Path, roster_path: Path,
        key_path: Path, source_run_roots: Mapping[str, Path],
        output_directory: Path) -> dict[str, Any]:
    if os.name != "posix":
        raise ValueError("context_source_private_store_requires_posix")
    workspace = _private_directory(workspace_root)
    os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"] = str(workspace)
    history_root = _private_directory(history_root)
    cycle_index = _private_directory(cycle_index)
    for source_directory in (history_root, cycle_index):
        try:
            source_directory.relative_to(workspace)
        except ValueError as exc:
            raise ValueError(
                "context_source_directory_outside_workspace") from exc
    cohort_plan_path, _ = _private_file(cohort_plan_path, workspace=workspace)
    roster_path, _ = _private_file(roster_path, workspace=workspace)
    key_path, _ = _private_file(key_path, workspace=workspace)

    private_root = _private_directory(
        workspace / "sentientos-data" / "rootless-experimental")
    output_absolute = output_directory.absolute()
    if (output_absolute.is_symlink() or output_absolute.exists()
            or REPOSITORY == output_absolute
            or REPOSITORY in output_absolute.parents):
        raise ValueError("context_source_output_path_invalid")
    output_parent = _private_directory(output_absolute.parent)
    try:
        output_parent.relative_to(private_root)
    except ValueError as exc:
        raise ValueError("context_source_output_outside_private_root") from exc
    if any(root == output_absolute or root in output_absolute.parents
            or output_absolute in root.parents
            for root in (workspace, history_root, cycle_index)):
        raise ValueError("context_source_output_overlaps_input")

    from scripts.prepare_variable_mapping_source_task import (
        SOURCE_COHORT_PLAN_CONTEXT_BOUND_SCHEMA,
        load_verified_source_cohort_plan,
        load_verified_source_task_plan,
    )
    from work.audit_variable_mapping_history_candidates import audit as audit_source
    from work.verified_history_support_evidence import (
        HistorySupportEvidenceOwner,
        induce_verified_history_rule,
        verify_context_bound_history_source_plans,
    )
    from sentientos.resident_developmental_cognition import (
        _task_family_history_examples,
    )

    freeze = _read_freeze()
    implementation_sha256 = _implementation_sha256()
    cohort = load_verified_source_cohort_plan(
        cohort_plan_path=cohort_plan_path, target_plan_path=None,
        roster_path=roster_path, key_path=key_path)
    if (cohort.get("schema_version")
            != SOURCE_COHORT_PLAN_CONTEXT_BOUND_SCHEMA
            or cohort.get("inference_performed") is not False
            or cohort.get("authority") is not False
            or cohort.get("cohort_plan_digest")
                != freeze.get("source_cohort_plan_digest")
            or cohort.get("roster_digest") != freeze.get("source_roster_digest")
            or cohort.get("source_repository_revision")
                != freeze.get("source_repository_revision")):
        raise ValueError("context_source_cohort_plan_not_v7")
    slots = cohort.get("source_slots")
    if (not isinstance(slots, list) or not slots
            or len(source_run_roots) != len(slots)
            or len(slots) != freeze.get("source_slot_count")
            or cohort.get("pair_count") != freeze.get("source_pair_count")):
        raise ValueError("context_source_run_roster_incomplete")
    expected_run_ids = {row.get("run_id") for row in slots
        if isinstance(row, Mapping)}
    if (len(expected_run_ids) != len(slots)
            or set(source_run_roots) != expected_run_ids):
        raise ValueError("context_source_run_roster_mismatch")

    cohort_root = cohort_plan_path.parent.resolve(strict=True)
    slot_data: list[dict[str, Any]] = []
    plan_paths: list[Path] = []
    run_roots: list[Path] = []
    score_paths: list[Path] = []
    task_families: set[str] = set()
    for slot in slots:
        if not isinstance(slot, Mapping):
            raise ValueError("context_source_slot_invalid")
        relative = PurePosixPath(str(slot.get("plan_path", "")))
        if (relative.is_absolute() or len(relative.parts) != 2
                or relative.parts[0] != "source-task-plans"
                or any(part in {"", ".", ".."} for part in relative.parts)):
            raise ValueError("context_source_plan_path_invalid")
        plan_path = cohort_root.joinpath(*relative.parts)
        resolved_plan, _ = _private_file(plan_path, workspace=workspace)
        plan, task = load_verified_source_task_plan(
            plan_path=resolved_plan, roster_path=roster_path,
            key_path=key_path)
        descriptor = task.public_descriptor()
        if (plan.get("plan_digest") != slot.get("plan_digest")
                or plan.get("run_id") != slot.get("run_id")
                or plan.get("pair_id") != slot.get("pair_id")
                or plan.get("source_run_index") != slot.get(
                    "source_run_index")
                or descriptor.get("task_digest") != slot.get("task_digest")
                or descriptor.get("recurrence_context_status") != "stable"):
            raise ValueError("context_source_plan_slot_binding_invalid")
        family = descriptor.get("task_family_id")
        if not isinstance(family, str) or not family:
            raise ValueError("context_source_task_family_invalid")
        task_families.add(family)
        run_root = _private_directory(source_run_roots[slot["run_id"]])
        try:
            run_root.relative_to(workspace)
        except ValueError as exc:
            raise ValueError("context_source_run_outside_workspace") from exc
        score_path = run_root / SCORE_NAME
        _private_file(score_path, workspace=workspace)
        slot_data.append({"slot": dict(slot), "plan": plan,
            "task_family_id": family, "run_root": run_root,
            "score_path": score_path})
        plan_paths.append(resolved_plan)
        run_roots.append(run_root)
        score_paths.append(score_path)
    if len(task_families) != 1:
        raise ValueError("context_source_task_family_mixed")
    task_family_id = next(iter(task_families))
    if task_family_id != freeze.get("source_task_family_id"):
        raise ValueError("context_source_frozen_task_family_mismatch")

    source_audit = audit_source(
        roster_path=roster_path, key_path=key_path,
        roster_seed=cohort["roster_seed"],
        cohort_plan_path=cohort_plan_path, plan_paths=plan_paths,
        score_paths=score_paths, run_roots=run_roots)
    if (source_audit.get("cohort_plan_digest")
            != cohort.get("cohort_plan_digest")
            or source_audit.get("roster_digest") != cohort.get("roster_digest")
            or source_audit.get("source_repository_revision")
                != cohort.get("source_repository_revision")
            or source_audit.get("inference_performed") is not False
            or source_audit.get("learning_established") is not False
            or source_audit.get("authority") is not False
            or source_audit.get("application_cohort_gate_changed") is not False):
        raise ValueError("context_source_candidate_audit_binding_invalid")

    audit_pairs = source_audit.get("pairs")
    if not isinstance(audit_pairs, list) or len(audit_pairs) != len(
            {row["slot"]["pair_id"] for row in slot_data}):
        raise ValueError("context_source_candidate_audit_roster_invalid")
    audit_by_pair = {row.get("pair_id"): row for row in audit_pairs
        if isinstance(row, Mapping)}
    pair_slots: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in slot_data:
        pair_slots[item["slot"]["pair_id"]].append(item)
    if set(audit_by_pair) != set(pair_slots):
        raise ValueError("context_source_candidate_pair_roster_mismatch")

    owner = HistorySupportEvidenceOwner(history_root=history_root,
        cycle_index=cycle_index)
    prepared: list[dict[str, Any]] = []
    outcomes: Counter[str] = Counter()
    source_audit_candidate_statuses: Counter[str] = Counter()
    source_audit_candidate_matches: Counter[str] = Counter()
    ordered_pairs = sorted(pair_slots)
    for pair_ordinal, pair_id in enumerate(ordered_pairs, start=1):
        pair_audit = audit_by_pair[pair_id]
        pair_status = pair_audit.get("candidate_status")
        if not isinstance(pair_status, str):
            raise ValueError("context_source_pair_audit_status_invalid")
        source_audit_candidate_statuses[pair_status] += 1
        source_audit_candidate_matches[
            "matches_private_task" if pair_audit.get(
                "candidate_matches_private_task") is True
            else "not_matching_or_unavailable"] += 1
        pair_run_slots = sorted(pair_slots[pair_id], key=lambda row:
            row["slot"]["source_run_index"])
        if (len(pair_run_slots) != 3
                or [row["slot"]["source_run_index"]
                    for row in pair_run_slots] != [1, 2, 3]):
            raise ValueError("context_source_pair_run_roster_invalid")
        selected = next(item for item in pair_run_slots
            if item["slot"]["source_run_index"]
                == CANDIDATE_SOURCE_RUN_INDEX)
        score = _read_object(selected["score_path"], workspace=workspace)
        record_id = score.get("source_history_record_id")
        record_digest = score.get("source_history_record_digest")
        objective_run_id = score.get("objective_run_id")
        if (not isinstance(record_id, str)
                or not isinstance(record_digest, str)
                or not isinstance(objective_run_id, str)):
            outcomes["candidate_source_record_unavailable"] += 1
            continue
        record, _receipt = owner._reload_record(record_id, record_digest)
        experiences = _task_family_history_examples(
            record.get("candidate"), task_family_id=task_family_id)
        matching = [row for row in experiences
            if isinstance(row, Mapping)
            and row.get("source_run_id") == objective_run_id
            and row.get("source_task_digest")
                == selected["slot"]["task_digest"]]
        if len(matching) != 1:
            raise ValueError("context_source_history_fact_not_unique")
        source_fact_id = matching[0].get("source_fact_id")
        if not isinstance(source_fact_id, str) or not source_fact_id:
            raise ValueError("context_source_history_fact_invalid")
        source_bindings = [{"record_id": record_id,
            "record_digest": record_digest,
            "source_fact_id": source_fact_id}]

        packet = owner.issue(record_id=record_id,
            record_digest=record_digest, task_family_id=task_family_id,
            source_fact_id=source_fact_id)
        candidate = induce_verified_history_rule(owner, packet=packet,
            task_family_id=task_family_id, source_fact_id=source_fact_id)
        if (candidate.get("status")
                != "unique_bounded_affine_rule_induced"
                or candidate.get("recurrence_context_status") != "stable"):
            outcomes["owner_candidate_withheld"] += 1
            continue
        try:
            context_binding = verify_context_bound_history_source_plans(
                owner=owner, candidate=candidate, packet=packet,
                task_family_id=task_family_id,
                source_cohort_plan_path=cohort_plan_path,
                source_roster_path=roster_path, source_key_path=key_path,
                source_fact_id=source_fact_id)
        except ValueError as exc:
            if str(exc) == "history_context_source_plan_rule_binding_mismatch":
                outcomes["candidate_source_rule_mismatch"] += 1
                continue
            raise
        if (context_binding.get("source_task_rule_matches_private_plans")
                is not True
                or context_binding.get("source_roster_digest")
                    != cohort.get("roster_digest")
                or context_binding.get("target_keys_read") is not False):
            raise ValueError("context_source_owner_binding_invalid")
        outcomes["context_bound_candidate_eligible"] += 1
        prepared.append({
            "directory_name": f"pair-{pair_ordinal:02d}",
            "pair_binding_digest": digest({"pair_id": pair_id}),
            "record_bindings": source_bindings,
            "packet": packet,
            "candidate": candidate,
            "context_binding": context_binding,
        })

    output_absolute.mkdir(mode=0o700)
    os.chmod(output_absolute, 0o700)
    output_root = _private_directory(output_absolute)
    entries = []
    for item in prepared:
        candidate_root = output_root / item["directory_name"]
        candidate_root.mkdir(mode=0o700)
        os.chmod(candidate_root, 0o700)
        evidence_root = candidate_root / "owner-evidence"
        evidence_root.mkdir(mode=0o700)
        os.chmod(evidence_root, 0o700)
        _write_private(evidence_root / "source-evidence-bundle.json",
            item["packet"])
        _write_private(evidence_root / "source-rule-candidate.json",
            item["candidate"])
        _write_private(evidence_root / "source-owner-bindings.json", {
            "schema_version":
                "sentientos.context_bound_source_owner_bindings:v1",
            "task_family_id": task_family_id,
            "record_bindings": item["record_bindings"],
            "candidate_digest": item["candidate"]["candidate_digest"],
            "source_key_read_for_source_owner_verification": True,
            "target_scoring_keys_read": False,
            "candidate_authority": False,
            "resident_integration": False,
        })
        _write_private(evidence_root / "source-context-binding.json",
            item["context_binding"])
        entries.append({
            "directory_name": item["directory_name"],
            "pair_binding_digest": item["pair_binding_digest"],
            "candidate_digest": item["candidate"]["candidate_digest"],
            "source_context_binding_digest": item[
                "context_binding"]["receipt_digest"],
            "source_record_count": len(item["record_bindings"]),
        })

    body = {
        "schema_version": OUTPUT_SCHEMA,
        "status": "context_bound_source_candidate_bank_prepared",
        "source_cohort_plan_digest": cohort["cohort_plan_digest"],
        "source_roster_digest": cohort["roster_digest"],
        "source_repository_revision": cohort["source_repository_revision"],
        "source_candidate_audit_digest": source_audit["audit_digest"],
        "source_binding_freeze_digest": freeze["freeze_digest"],
        "source_binding_implementation_sha256": implementation_sha256,
        "candidate_source_run_index": CANDIDATE_SOURCE_RUN_INDEX,
        "candidate_selection_rule":
            "predeclared_source_run_index_1_no_fallback",
        "source_task_family_id": task_family_id,
        "source_pair_count": len(pair_slots),
        "eligible_candidate_count": len(entries),
        "candidate_outcomes": dict(sorted(outcomes.items())),
        "source_audit_candidate_status_counts": dict(sorted(
            source_audit_candidate_statuses.items())),
        "source_audit_candidate_match_counts": dict(sorted(
            source_audit_candidate_matches.items())),
        "candidate_directories": entries,
        "source_task_roster_key_read_for_owner_verification": True,
        "target_scoring_keys_read": False,
        "target_heldout_outputs_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
    }
    manifest = {**body, "manifest_digest": digest(body)}
    _write_private(output_root / "candidate-bank-manifest.json", manifest)
    return {
        "status": manifest["status"],
        "source_pair_count": len(pair_slots),
        "eligible_candidate_count": len(entries),
        "candidate_outcomes": dict(sorted(outcomes.items())),
        "source_audit_candidate_status_counts": dict(sorted(
            source_audit_candidate_statuses.items())),
        "source_audit_candidate_match_counts": dict(sorted(
            source_audit_candidate_matches.items())),
        "candidate_directories": [row["directory_name"] for row in entries],
        "source_candidate_audit_digest": source_audit["audit_digest"],
        "manifest_digest": manifest["manifest_digest"],
        "target_scoring_keys_read": False,
        "target_heldout_outputs_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--history-root", type=Path, required=True)
    parser.add_argument("--cycle-index", type=Path, required=True)
    parser.add_argument("--cohort-plan", type=Path, required=True)
    parser.add_argument("--roster", type=Path, required=True)
    parser.add_argument("--key", type=Path, required=True)
    parser.add_argument("--source-run", action="append", required=True,
        metavar="RUN_ID=PRIVATE_RUN_DIRECTORY",
        help="repeat once for each frozen source slot; order is resolved by run ID")
    parser.add_argument("--output-directory", type=Path, required=True)
    args = parser.parse_args()
    result = prepare(workspace_root=args.workspace,
        history_root=args.history_root, cycle_index=args.cycle_index,
        cohort_plan_path=args.cohort_plan, roster_path=args.roster,
        key_path=args.key, source_run_roots=_run_root_map(args.source_run),
        output_directory=args.output_directory)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
