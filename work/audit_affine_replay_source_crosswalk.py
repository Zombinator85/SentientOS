"""Owner-reverify source records named by an affine replay summary.

This read-only CPU audit checks record-ID correspondence and independently
reprojects any requested task-family evidence from the named records. It does
not reverify the replay's model-invocation receipts or output vectors; the
summary artifact itself is not a substitute for the full run evidence.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from typing import Any


def audit(*, workspace: Path, history_root: Path, cycle_index: Path,
        replay_artifact: Path, task_families: tuple[str, ...]) -> dict[str, Any]:
    if os.name != "posix":
        raise ValueError("replay_source_crosswalk_posix_store_required")
    workspace = workspace.resolve(strict=True)
    if replay_artifact.is_symlink():
        raise ValueError("replay_source_crosswalk_artifact_invalid")
    replay_artifact = replay_artifact.resolve(strict=True)
    if (not replay_artifact.is_file()
            or replay_artifact.stat().st_size > 4_000_000
            or not task_families
            or len(task_families) > 8
            or len(set(task_families)) != len(task_families)
            or any(not isinstance(family, str) or not family
                or len(family) > 160 for family in task_families)):
        raise ValueError("replay_source_crosswalk_inputs_invalid")
    os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"] = str(workspace)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from sentientos.objective_task_family_registry import (
        FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS,
    )
    from sentientos.resident_developmental_cognition import (
        _task_family_history_examples,
    )
    from work.negative_guidance_intervention import digest
    from work.verified_history_support_evidence import (
        HistorySupportEvidenceOwner,
        induce_verified_history_rule,
    )

    raw_artifact = replay_artifact.read_bytes()
    try:
        replay = json.loads(raw_artifact)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("replay_source_crosswalk_artifact_invalid") from exc
    if not isinstance(replay, dict):
        raise ValueError("replay_source_crosswalk_artifact_invalid")
    preview = replay.get("post_run_ranked_history_preview")
    if not isinstance(preview, dict):
        raise ValueError("replay_source_crosswalk_preview_missing")

    def record_ids(field: str) -> list[str]:
        values = preview.get(field)
        if (not isinstance(values, list)
                or any(not isinstance(value, str) or not value
                    or len(value) > 256 or Path(value).name != value
                    or "/" in value or "\\" in value for value in values)
                or len(values) > 256 or len(values) != len(set(values))):
            raise ValueError("replay_source_crosswalk_record_ids_invalid")
        return list(values)

    retrieved_ids = record_ids("retrieved_record_ids")
    delivered_ids = record_ids("delivered_record_ids")
    if any(record_id not in set(retrieved_ids) for record_id in delivered_ids):
        raise ValueError("replay_source_crosswalk_delivery_not_retrieved")

    owner = HistorySupportEvidenceOwner(history_root=history_root,
        cycle_index=cycle_index)
    records_dir = history_root / "records"
    if records_dir.is_symlink() or not records_dir.is_dir():
        raise ValueError("replay_source_crosswalk_history_store_invalid")
    verified_records: dict[str, dict[str, Any]] = {}
    for record_id in retrieved_ids:
        path = records_dir / f"{record_id}.json"
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 4_000_000:
            raise ValueError("replay_source_crosswalk_record_unavailable")
        try:
            envelope = json.loads(path.read_text(encoding="utf-8"))
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise ValueError("replay_source_crosswalk_record_invalid") from exc
        if (not isinstance(envelope, dict)
                or envelope.get("record_id") != record_id
                or not isinstance(envelope.get("record_digest"), str)):
            raise ValueError("replay_source_crosswalk_record_identity_invalid")
        record, _receipt = owner._reload_record(record_id,
            envelope["record_digest"])
        verified_records[record_id] = record

    family_summaries: dict[str, dict[str, Any]] = {}
    for family in task_families:
        status_counts: dict[str, int] = {}
        rule_digests: set[str] = set()
        candidate_count = match_count = conflict_count = context_count = 0
        registry_mapping = FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS.get(family)
        for record_id in delivered_ids:
            record = verified_records[record_id]
            experiences = _task_family_history_examples(
                record.get("candidate"), task_family_id=family)
            for experience in experiences:
                source_fact_id = experience.get("source_fact_id")
                if not isinstance(source_fact_id, str):
                    continue
                envelope = json.loads((records_dir / f"{record_id}.json").read_text(
                    encoding="utf-8"))
                packet = owner.issue(record_id=record_id,
                    record_digest=envelope["record_digest"],
                    task_family_id=family, source_fact_id=source_fact_id)
                candidate = induce_verified_history_rule(owner, packet=packet,
                    task_family_id=family, source_fact_id=source_fact_id)
                candidate_count += 1
                status = candidate.get("status")
                status_key = status if isinstance(status, str) else "missing_status"
                status_counts[status_key] = status_counts.get(status_key, 0) + 1
                if candidate.get("recurrence_context_id") is not None:
                    context_count += 1
                if status != "unique_bounded_affine_rule_induced":
                    continue
                rule = candidate.get("source_rule")
                rule_digests.add(digest(rule))
                if registry_mapping is not None:
                    matches = (isinstance(rule, dict)
                        and rule.get("operator") == "integer_affine"
                        and type(rule.get("multiplier")) is int
                        and type(rule.get("offset")) is int
                        and (rule["multiplier"], rule["offset"])
                            == tuple(registry_mapping))
                    if matches:
                        match_count += 1
                    else:
                        conflict_count += 1
        family_summaries[family] = {
            "owner_verified_candidate_fact_count": candidate_count,
            "candidate_status_counts": dict(sorted(status_counts.items())),
            "unique_induced_rule_count": len(rule_digests),
            "registered_mapping_match_count": match_count,
            "registered_mapping_conflict_count": conflict_count,
            "registered_mapping_check_posture": (
                "registered_fixed_mapping" if registry_mapping is not None
                else "not_applicable"),
            "context_bound_candidate_count": context_count,
        }

    return {
        "schema_version": "sentientos.affine_replay_source_crosswalk:v1",
        "status": "replay_record_ids_owner_reverified",
        "replay_artifact_sha256": hashlib.sha256(raw_artifact).hexdigest(),
        "campaign_audit_digest": replay.get("campaign_audit_digest"),
        "transfer_run_digest": replay.get("transfer_run_digest"),
        "source_strategy_digest": replay.get("source_strategy_digest"),
        "retrieved_record_count": len(retrieved_ids),
        "delivered_record_count": len(delivered_ids),
        "owner_reverified_retrieved_record_count": len(verified_records),
        "owner_reverified_delivered_record_count": len(delivered_ids),
        "family_evidence": family_summaries,
        "answer_keys_read": False,
        "raw_record_ids_emitted": False,
        "support_values_emitted": False,
        "replay_model_receipts_reverified": False,
        "replay_answer_vectors_reverified": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--history-root", type=Path, required=True)
    parser.add_argument("--cycle-index", type=Path, required=True)
    parser.add_argument("--replay-artifact", type=Path, required=True)
    parser.add_argument("--task-family", action="append", default=[])
    args = parser.parse_args()
    result = audit(workspace=args.workspace, history_root=args.history_root,
        cycle_index=args.cycle_index, replay_artifact=args.replay_artifact,
        task_families=tuple(args.task_family))
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
