"""Report per-record correct-subset affine fit availability without row values."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from sentientos.cognition_retrieval import (
    derive_ordinary_chat_integer_affine_hypothesis,
    derive_ordinary_chat_integer_affine_hypothesis_from_correct_rows,
)
from sentientos.local_model_authority import digest_payload
from sentientos.resident_developmental_cognition import (
    _task_family_history_examples,
)
from work.negative_guidance_intervention import digest


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("json_object_required")
    return value


def diagnose(preview_path: Path, parent_diagnostic_path: Path,
        source_cycle: Path) -> dict[str, Any]:
    preview = _read_json(preview_path)
    parent = _read_json(parent_diagnostic_path)
    if (preview.get("schema_version")
            != "sentientos.resident_vector_check_prompt_preview:v2"
            or parent.get("schema_version")
                != "sentientos.reported_affine_relation_history_fit:v2"
            or parent.get("diagnostic_digest") != digest({
                key: value for key, value in parent.items()
                if key != "diagnostic_digest"})
            or preview.get("cycle_root_id") != source_cycle.name
            or parent.get("task_digest") != preview.get("task_digest")
            or not isinstance(parent.get("run_id"), str)
            or re.fullmatch(r"rootless-cognition-cycle-[a-f0-9]{20}",
                parent["run_id"]) is None):
        raise ValueError("parent_preview_or_source_cycle_binding_invalid")
    ablation = preview.get("affine_vector_check_ablation")
    selected_ids = ablation.get("selected_record_ids") if isinstance(
        ablation, dict) else None
    selected_digests = ablation.get("selected_record_digests") if isinstance(
        ablation, dict) else None
    refs = parent.get("selected_history_record_refs")
    expected_refs = ([{"record_id": record_id,
        "record_digest": record_digest}
        for record_id, record_digest in zip(selected_ids, selected_digests,
            strict=True)] if isinstance(selected_ids, list)
            and isinstance(selected_digests, list) else None)
    if (not isinstance(expected_refs, list) or refs != expected_refs
            or not isinstance(preview.get("task_family_id"), str)):
        raise ValueError("selected_history_refs_mismatch")

    total_rows = 0
    total_correct = 0
    per_record = []
    for record_id, record_digest in zip(selected_ids, selected_digests,
            strict=True):
        if (not isinstance(record_id, str) or not record_id
                or not isinstance(record_digest, str) or not record_digest):
            raise ValueError("selected_history_record_ref_invalid")
        record = _read_json(source_cycle / "resident-cognition/history/records"
            / (record_id + ".json"))
        if (record.get("record_id") != record_id
                or record.get("record_digest") != record_digest
                or not isinstance(record.get("candidate"), dict)):
            raise ValueError("selected_history_record_binding_invalid")
        experiences = _task_family_history_examples(record["candidate"],
            task_family_id=preview["task_family_id"])
        record_rows = 0
        record_correct = 0
        strict_fit = False
        correct_subset_fit = False
        for experience in experiences:
            rows = experience.get("examples")
            if not isinstance(rows, (list, tuple)):
                raise ValueError("score_bound_history_examples_invalid")
            for row in rows:
                if (not isinstance(row, dict)
                        or type(row.get("probe_input")) is not int):
                    raise ValueError("score_bound_history_outcome_invalid")
                abstained = row.get("abstained")
                correct = row.get("evaluator_correct")
                answer = row.get("observed_answer")
                if abstained is True:
                    if answer is not None or correct is not None:
                        raise ValueError("score_bound_abstention_invalid")
                elif (abstained is not False or type(answer) is not int
                        or type(correct) is not bool):
                    raise ValueError("score_bound_answer_outcome_invalid")
                if correct is True:
                    record_correct += 1
            record_rows += len(rows)
            strict_fit = (strict_fit or
                derive_ordinary_chat_integer_affine_hypothesis(
                    preview["task_family_id"], rows) is not None)
            correct_subset_fit = (correct_subset_fit or
                derive_ordinary_chat_integer_affine_hypothesis_from_correct_rows(
                    preview["task_family_id"], rows) is not None)
        total_rows += record_rows
        total_correct += record_correct
        per_record.append({
            "record_id": record_id,
            "record_digest": record_digest,
            "scored_example_count": record_rows,
            "evaluator_correct_example_count": record_correct,
            "strict_candidate_available": strict_fit,
            "correct_subset_candidate_available": correct_subset_fit,
        })
    if (total_rows != parent.get("history_scored_example_count")
            or total_correct != parent.get("correct_history_example_count")):
        raise ValueError("aggregate_history_counts_disagree_with_parent")
    body = {
        "schema_version": "sentientos.ordinary_chat_correct_subset_history_fit:v1",
        "source_cycle_id": source_cycle.name,
        "task_digest": preview["task_digest"],
        "task_family_id": preview["task_family_id"],
        "parent_score_diagnostic_digest": parent["diagnostic_digest"],
        "selected_record_count": len(per_record),
        "scored_example_count": total_rows,
        "evaluator_correct_example_count": total_correct,
        "strict_candidate_available_from_history": any(
            row["strict_candidate_available"] for row in per_record),
        "correct_subset_candidate_available_from_history": any(
            row["correct_subset_candidate_available"] for row in per_record),
        "selected_record_outcome_summaries": per_record,
        "example_values_retained": False,
        "answer_values_retained": False,
        "hypothesis_values_retained": False,
        "inference_performed": False,
        "learning_established": False,
        "authority": False,
    }
    return {**body, "diagnostic_digest": digest(body)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", type=Path, required=True)
    parser.add_argument("--parent-diagnostic", type=Path, required=True)
    parser.add_argument("--source-cycle", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify-existing", action="store_true")
    args = parser.parse_args()
    report = diagnose(args.preview, args.parent_diagnostic,
        args.source_cycle.resolve(strict=True))
    encoded = json.dumps(report, sort_keys=True, indent=2) + "\n"
    if args.verify_existing:
        if not args.output.is_file() or args.output.read_text(
                encoding="utf-8") != encoded:
            raise ValueError("existing_diagnostic_mismatch")
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(encoded)
    print(json.dumps({key: report[key] for key in (
        "schema_version", "diagnostic_digest", "selected_record_count",
        "scored_example_count", "evaluator_correct_example_count",
        "correct_subset_candidate_available_from_history",
        "inference_performed", "learning_established", "authority")},
        sort_keys=True))


if __name__ == "__main__":
    main()
