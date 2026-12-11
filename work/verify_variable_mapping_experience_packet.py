"""Reopen a multi-run variable-mapping source packet and emit its audit."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.prepare_variable_mapping_source_task import (  # noqa: E402
    _require_private_directory,
)
from work.contrastive_candidate_induction import (  # noqa: E402
    _PACKET_SCHEMA_V9,
)
from work.negative_guidance_intervention import digest  # noqa: E402
from work.rootless_history_boundary_campaign import (  # noqa: E402
    _require_output_outside,
)
from work.verify_contrastive_candidate_packet_rebinding import (  # noqa: E402
    _read_json,
    _semantic_digest,
    _verify_packet,
)
from work.verify_experience_contextual_contrastive_packet import (  # noqa: E402
    _verify_multi_source_intake,
)


def verify(*, archive_root: Path, packet_path: Path, context_path: Path,
        intake_path: Path) -> dict[str, Any]:
    archive_root = archive_root.resolve(strict=True)
    packet = _read_json(packet_path)
    context = _read_json(context_path)
    intake = _read_json(intake_path)
    _verify_packet(packet, _PACKET_SCHEMA_V9)
    provenance = intake.get("source_provenance")
    if (context != packet.get("experience_context")
            or intake.get("schema_version") !=
                "sentientos.contrastive_source_intake:v3"
            or _semantic_digest(intake, "intake_digest") !=
                intake.get("intake_digest")
            or intake.get("packet_digest") != packet.get("packet_digest")
            or intake.get("source_cases_digest") !=
                packet.get("source_cases_digest")
            or intake.get("source_case_evidence_digests") != [
                row.get("evidence_digest") for row in packet["source_cases"]]
            or intake.get("source_case_count") != len(packet["source_cases"])
            or intake.get("source_probe_count") != len({
                (row.get("source_task_digest"),
                    json.loads(row["context_summary"]).get("probe_input"))
                for row in packet["source_cases"]})
            or not isinstance(provenance, list) or not provenance
            or intake.get("source_record_count") != len(provenance)
            or intake.get("source_task_digest_count") != len({
                row.get("source_task_digest") for row in packet["source_cases"]})
            or intake.get("success_case_count") !=
                packet.get("success_case_count")
            or intake.get("failure_case_count") !=
                packet.get("failure_case_count")
            or intake.get("future_target_probe_values_included") is not False
            or intake.get("model_inference_performed") is not False):
        raise ValueError("variable_mapping_experience_intake_binding_invalid")
    if len(provenance) != len({row.get("source_run_id")
            for row in provenance if isinstance(row, dict)}):
        raise ValueError("variable_mapping_experience_source_run_duplicate")
    if intake.get("source_case_selection_posture") != (
            "one_correct_and_one_wrong_per_source_task"):
        raise ValueError("variable_mapping_experience_case_selection_posture_invalid")
    cases_by_run: dict[str, list[dict[str, Any]]] = {}
    for case in packet["source_cases"]:
        run_id, separator, _condition = case["record_id"].rpartition(":")
        if not separator:
            raise ValueError("variable_mapping_experience_case_run_binding_invalid")
        cases_by_run.setdefault(run_id, []).append(case)
    selection = intake.get("source_case_selection")
    if not isinstance(selection, list) or len(selection) != len(provenance):
        raise ValueError("variable_mapping_experience_case_selection_invalid")
    selection_by_run = {row.get("source_run_id"): row
        for row in selection if isinstance(row, dict)}
    if set(selection_by_run) != {row.get("source_run_id")
            for row in provenance if isinstance(row, dict)}:
        raise ValueError("variable_mapping_experience_case_selection_runs_invalid")
    for run_id, cases in cases_by_run.items():
        row = selection_by_run[run_id]
        correct = sum(case["outcome"] == "correct" for case in cases)
        wrong = sum(case["outcome"] == "wrong" for case in cases)
        if (correct != 1 or wrong != 1
                or row.get("selected_correct_count") != correct
                or row.get("selected_wrong_count") != wrong
                or type(row.get("omitted_probe_count")) is not int
                or row["omitted_probe_count"] < 0
                or row.get("selection_order") !=
                    "ascending_probe_input_within_score_class"):
            raise ValueError("variable_mapping_experience_case_selection_counts_invalid")
    _verify_multi_source_intake(archive_root=archive_root, packet=packet,
        intake=intake)
    body = {
        "schema_version": "sentientos.experience_packet_verification_audit:v1",
        "status": "experience_packet_bindings_verified",
        "packet_digest": packet["packet_digest"],
        "source_cases_digest": packet["source_cases_digest"],
        "experience_context_digest": packet["experience_context"][
            "context_digest"],
        "source_case_count": len(packet["source_cases"]),
        "source_probe_count": intake["source_probe_count"],
        "source_run_count": len(provenance),
        "source_case_selection": selection,
        "source_provenance_verified": True,
        "verification_posture": "source_archive_receipts_and_scores_reopened",
        "inference_performed": False,
        "source_run_score_bindings": [{
            "source_cycle_directory": row["source_cycle_directory"],
            "source_run_id": row["source_run_id"],
            "source_task_digest": row["source_task_digest"],
            "source_run_file_sha256": row["source_run_file_sha256"],
            "source_run_digest": row["source_run_digest"],
            "condition_score_digests": row["condition_score_digests"],
        } for row in provenance],
    }
    return {**body, "audit_digest": digest(body)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-root", type=Path, required=True)
    parser.add_argument("--packet", type=Path, required=True)
    parser.add_argument("--context", type=Path, required=True)
    parser.add_argument("--intake", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    inputs = [args.archive_root.resolve(strict=True),
        args.packet.resolve(strict=True), args.context.resolve(strict=True),
        args.intake.resolve(strict=True)]
    _require_output_outside(args.output, inputs)
    report = verify(archive_root=inputs[0], packet_path=inputs[1],
        context_path=inputs[2], intake_path=inputs[3])
    _require_private_directory(args.output.parent.resolve(strict=True))
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(report, stream, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False)
        stream.write("\n")
    os.chmod(args.output, 0o600)
    print(json.dumps({"status": report["status"],
        "audit_digest": report["audit_digest"],
        "source_run_count": report["source_run_count"],
        "source_case_count": report["source_case_count"],
        "source_probe_count": report["source_probe_count"],
        "inference_performed": False}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
