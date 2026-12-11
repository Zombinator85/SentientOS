"""Inventory owner-verified, independently sourced affine history candidates."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from collections import defaultdict
from pathlib import Path
from typing import Any


def inventory(*, workspace: Path, history_root: Path,
        cycle_index: Path, task_family: str) -> dict[str, Any]:
    workspace = workspace.resolve(strict=True)
    os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"] = str(workspace)
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from sentientos.resident_developmental_cognition import _task_family_history_examples
    from sentientos.objective_task_family_registry import (
        FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS,
    )
    from work.negative_guidance_intervention import digest
    from work.verified_history_support_evidence import (
        HistorySupportEvidenceOwner,
        induce_verified_history_rule,
    )

    owner = HistorySupportEvidenceOwner(history_root=history_root,
        cycle_index=cycle_index)
    records = sorted((history_root / "records").glob("*.json"))
    summaries: dict[str, dict[str, Any]] = {}
    context_candidates = 0
    unbound_context_candidates = 0
    context_candidate_counts: dict[str, int] = defaultdict(int)
    context_ids_by_status: dict[str, set[str]] = defaultdict(set)
    stable_rules_by_context: dict[str, set[str]] = defaultdict(set)
    changed_rules_by_context: dict[str, set[str]] = defaultdict(set)
    rejected_record_count = 0
    candidate_count = 0
    records_with_task_family_examples = 0
    records_without_task_family_examples = 0
    withheld_candidate_count = 0
    candidate_status_counts: dict[str, int] = defaultdict(int)
    source_failure_counts: dict[str, int] = defaultdict(int)
    fixed_mapping_match_count = 0
    fixed_mapping_conflict_count = 0
    for path in records:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 4_000_000:
            rejected_record_count += 1
            source_failure_counts["record_path_invalid_or_oversized"] += 1
            continue
        try:
            envelope = json.loads(path.read_text(encoding="utf-8"))
            record_id = envelope.get("record_id")
            record_digest = envelope.get("record_digest")
            if (not isinstance(record_id, str) or not isinstance(record_digest, str)
                    or path.stem != record_id):
                raise ValueError("history_record_envelope_invalid")
            record, _receipt = owner._reload_record(record_id, record_digest)
            examples = _task_family_history_examples(record.get("candidate"),
                task_family_id=task_family)
            if examples:
                records_with_task_family_examples += 1
            else:
                records_without_task_family_examples += 1
            for experience in examples:
                if not isinstance(experience, dict):
                    continue
                source_fact_id = experience.get("source_fact_id")
                source_task_digest = experience.get("source_task_digest")
                if not isinstance(source_fact_id, str):
                    continue
                packet = owner.issue(record_id=record_id,
                    record_digest=record_digest, task_family_id=task_family,
                    source_fact_id=source_fact_id)
                candidate = induce_verified_history_rule(owner, packet=packet,
                    task_family_id=task_family, source_fact_id=source_fact_id)
                candidate_count += 1
                candidate_status = candidate.get("status")
                if not isinstance(candidate_status, str):
                    candidate_status = "invalid_status"
                candidate_status_counts[candidate_status] += 1
                context_id = candidate.get("recurrence_context_id")
                context_status = candidate.get("recurrence_context_status")
                if context_id is None:
                    unbound_context_candidates += 1
                else:
                    context_candidates += 1
                    context_candidate_counts[context_status] += 1
                    context_ids_by_status[context_status].add(context_id)
                if candidate.get("status") != "unique_bounded_affine_rule_induced":
                    withheld_candidate_count += 1
                    continue
                rule = candidate.get("source_rule")
                rule_key = digest(rule)
                registered_mapping = FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS.get(
                    task_family)
                rule_matches_registry = None
                if registered_mapping is not None:
                    rule_matches_registry = (
                        isinstance(rule, dict)
                        and rule.get("operator") == "integer_affine"
                        and type(rule.get("multiplier")) is int
                        and type(rule.get("offset")) is int
                        and (rule["multiplier"], rule["offset"])
                            == tuple(registered_mapping))
                    if rule_matches_registry:
                        fixed_mapping_match_count += 1
                    else:
                        fixed_mapping_conflict_count += 1
                if context_id is not None:
                    if context_status == "stable":
                        stable_rules_by_context[context_id].add(rule_key)
                    elif context_status == "changed":
                        changed_rules_by_context[context_id].add(rule_key)
                row = summaries.setdefault(rule_key, {
                    "rule_digest": rule_key,
                    "independently_verified_candidate_count": 0,
                    "source_task_digests": set(),
                    "source_record_digests": set(),
                    "support_example_counts": set(),
                    "registered_fixed_mapping_match_count": 0,
                    "registered_fixed_mapping_conflict_count": 0,
                    "sources": [],
                })
                row["independently_verified_candidate_count"] += 1
                if rule_matches_registry is True:
                    row["registered_fixed_mapping_match_count"] += 1
                elif rule_matches_registry is False:
                    row["registered_fixed_mapping_conflict_count"] += 1
                if isinstance(source_task_digest, str):
                    row["source_task_digests"].add(source_task_digest)
                row["source_record_digests"].add(record_digest)
                support_count = candidate.get("verified_positive_distinct_input_count")
                row["support_example_counts"].add(support_count)
                row["sources"].append({
                    "record_id": record_id,
                    "record_digest": record_digest,
                    "source_fact_id": source_fact_id,
                    "source_task_digest": source_task_digest,
                    "recurrence_context_id": context_id,
                    "recurrence_context_status": context_status,
                    "recurrence_context_posture": candidate.get(
                        "recurrence_context_posture"),
                    "candidate_digest": candidate["candidate_digest"],
                    "source_evidence_digest": packet["evidence_digest"],
                    "positive_support_count": support_count,
                })
        except Exception as exc:
            rejected_record_count += 1
            # Exception messages in this adapter are stable machine-readable
            # reason codes. Avoid including record paths, IDs, or payloads.
            reason = (str(exc) if isinstance(exc, ValueError)
                and re.fullmatch(r"[a-z0-9_]{1,120}", str(exc))
                else type(exc).__name__)
            source_failure_counts[reason] += 1

    rows = []
    for row in sorted(summaries.values(), key=lambda value: value["rule_digest"]):
        rows.append({
            "rule_digest": row["rule_digest"],
            "independently_verified_candidate_count": row[
                "independently_verified_candidate_count"],
            "distinct_source_task_count": len(row["source_task_digests"]),
            "distinct_source_record_count": len(row["source_record_digests"]),
            "positive_support_count_values": sorted(
                value for value in row["support_example_counts"]
                if type(value) is int),
            "registered_fixed_mapping_match_count": row[
                "registered_fixed_mapping_match_count"],
            "registered_fixed_mapping_conflict_count": row[
                "registered_fixed_mapping_conflict_count"],
            "sources": sorted(row["sources"],
                key=lambda value: (value["source_task_digest"] or "",
                    value["candidate_digest"])),
        })
    body = {
        "schema_version": "sentientos.history_affine_candidate_diversity_inventory:v3",
        "task_family_id": task_family,
        "inventory_implementation_sha256": hashlib.sha256(
            Path(__file__).read_bytes()).hexdigest(),
        "history_record_count": len(records),
        "rejected_or_unusable_record_count": rejected_record_count,
        "owner_verified_candidate_fact_count": candidate_count,
        "records_with_task_family_examples": records_with_task_family_examples,
        "records_without_task_family_examples": records_without_task_family_examples,
        "withheld_candidate_fact_count": withheld_candidate_count,
        "candidate_status_counts": dict(sorted(candidate_status_counts.items())),
        "source_failure_counts": dict(sorted(source_failure_counts.items())),
        "unique_induced_rule_count": len(rows),
        "registered_fixed_mapping_check": {
            "posture": ("registered_fixed_mapping" if
                task_family in FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS else
                "not_applicable"),
            "unique_candidate_count_checked": (
                fixed_mapping_match_count + fixed_mapping_conflict_count),
            "matching_candidate_count": fixed_mapping_match_count,
            "conflicting_candidate_count": fixed_mapping_conflict_count,
            "mapping_values_emitted": False,
        },
        "context_binding_inventory": {
            "context_bound_candidate_count": context_candidates,
            "unbound_candidate_count": unbound_context_candidates,
            "candidate_counts_by_context_status": dict(sorted(
                context_candidate_counts.items())),
            "distinct_context_ids_by_status": {
                status: len(context_ids)
                for status, context_ids in sorted(
                    context_ids_by_status.items())},
            "stable_contexts_with_multiple_rules": sum(
                len(rule_digests) > 1
                for rule_digests in stable_rules_by_context.values()),
            "changed_contexts_with_multiple_rules": sum(
                len(rule_digests) > 1
                for rule_digests in changed_rules_by_context.values()),
            "context_ids_emitted": False,
            "rule_parameters_emitted": False,
        },
        "induced_rules": rows,
        "support_examples_and_answers_retained": False,
        "answer_keys_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
    }
    body["inventory_digest"] = digest(body)
    return body


def write_private(path: Path, value: dict[str, Any], workspace: Path) -> None:
    if os.name != "posix":
        raise ValueError("history_candidate_inventory_private_store_required")
    workspace = workspace.resolve(strict=True)
    if path.exists() or path.is_symlink():
        raise ValueError("history_candidate_inventory_output_exists")
    parent = path.parent.resolve(strict=True)
    if workspace not in parent.parents:
        raise ValueError("history_candidate_inventory_output_outside_workspace")
    if parent.stat().st_mode & 0o077:
        raise ValueError("history_candidate_inventory_output_parent_not_private")
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--history-root", type=Path, required=True)
    parser.add_argument("--cycle-index", type=Path, required=True)
    parser.add_argument("--task-family", required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = inventory(workspace=args.workspace,
        history_root=args.history_root, cycle_index=args.cycle_index,
        task_family=args.task_family)
    if args.output is not None:
        write_private(args.output, result, args.workspace)
    summary = {key: value for key, value in result.items()
        if key != "induced_rules"}
    summary["candidate_rules"] = [{key: value for key, value in row.items()
        if key != "sources"} for row in result["induced_rules"]]
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
