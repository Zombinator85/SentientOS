"""Bind an audited history record set to a new task commitment."""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.developmental_history_intervention_experiment import (
    MAX_EXPERIMENT_ARTIFACT_BYTES,
)
from sentientos.resident_developmental_writeback import DevelopmentalHistoryStore
from work.negative_guidance_intervention import digest
from work.rootless_history_boundary_campaign import (
    _persist_or_verify,
    _require_output_outside,
)
from work.summarize_rootless_history_campaign_calibration import _read_json


_ALLOWLIST_FIELDS = {
    "allowlist_digest", "authority", "basis", "cycle_root_id",
    "inference_performed", "learning_established", "record_digests",
    "record_ids", "schema_version", "source_receipt_digest", "task_digest",
}
_SHA256 = re.compile(r"sha256:[0-9a-f]{64}\Z")
_RECORD_ID = re.compile(r"devrec-[0-9a-f]{24}\Z")


def rebind(source_allowlist: Path, source_cycle: Path,
        task_digest: str) -> dict[str, Any]:
    if source_cycle.is_symlink():
        raise ValueError("source_cycle_root_symlink")
    cycle = source_cycle.resolve(strict=True)
    if not cycle.is_dir():
        raise ValueError("source_cycle_root_not_directory")
    if not isinstance(task_digest, str) or _SHA256.fullmatch(task_digest) is None:
        raise ValueError("target_task_digest_invalid")

    value = _read_json(source_allowlist,
        max_bytes=MAX_EXPERIMENT_ARTIFACT_BYTES)
    if (set(value) != _ALLOWLIST_FIELDS
            or value.get("schema_version") !=
                "sentientos.historical_examples_record_allowlist:v1"
            or value.get("cycle_root_id") != cycle.name
            or type(value.get("authority")) is not bool
            or value.get("authority") is not False
            or value.get("inference_performed") is not False
            or value.get("learning_established") is not False
            or not isinstance(value.get("basis"), str)
            or not value["basis"]
            or not isinstance(value.get("task_digest"), str)
            or _SHA256.fullmatch(value["task_digest"]) is None
            or not isinstance(value.get("source_receipt_digest"), str)
            or re.fullmatch(r"[0-9a-f]{64}",
                value["source_receipt_digest"]) is None):
        raise ValueError("source_allowlist_binding_invalid")

    source_payload = {key: item for key, item in value.items()
        if key != "allowlist_digest"}
    if value.get("allowlist_digest") != digest(source_payload):
        raise ValueError("source_allowlist_digest_mismatch")
    record_ids = value.get("record_ids")
    record_digests = value.get("record_digests")
    if (not isinstance(record_ids, list) or not 1 <= len(record_ids) <= 16
            or any(not isinstance(record_id, str)
                or _RECORD_ID.fullmatch(record_id) is None
                for record_id in record_ids)
            or len(set(record_ids)) != len(record_ids)
            or not isinstance(record_digests, dict)
            or set(record_digests) != set(record_ids)
            or any(not isinstance(record_digest, str)
                or _SHA256.fullmatch(record_digest) is None
                for record_digest in record_digests.values())):
        raise ValueError("source_allowlist_record_refs_invalid")

    store = DevelopmentalHistoryStore(cycle / "resident-cognition" / "history")
    for record_id in record_ids:
        record = store.get(record_id)
        if record.record_digest != record_digests[record_id]:
            raise ValueError("source_allowlist_record_digest_mismatch")

    bound = {key: item for key, item in source_payload.items()
        if key != "task_digest"}
    bound["task_digest"] = task_digest
    return {**bound, "allowlist_digest": digest(bound)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-allowlist", type=Path, required=True)
    parser.add_argument("--source-cycle", type=Path, required=True)
    parser.add_argument("--task-digest", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify-existing", action="store_true")
    args = parser.parse_args()

    report = rebind(args.source_allowlist, args.source_cycle,
        args.task_digest)
    _require_output_outside(args.output, [args.source_cycle])
    disposition = _persist_or_verify(report, args.output,
        verify_existing=args.verify_existing)
    print(f"allowlist_digest={report['allowlist_digest']} "
        f"record_count={len(report['record_ids'])} disposition={disposition}")


if __name__ == "__main__":
    main()
