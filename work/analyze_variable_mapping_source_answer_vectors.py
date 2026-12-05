"""Summarize published source answer vectors without exposing answers."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "artifacts" / "experiments" / (
    "variable_mapping_source_answer_vectors_20261205.json")
DEFAULT_OUTPUT = ROOT / "artifacts" / "experiments" / (
    "variable_mapping_source_answer_vector_analysis_20261205.json")
CONDITIONS = ("history_present", "history_withheld", "history_restored")
OUTCOMES = ("correct", "wrong", "abstain")


def _canonical_digest(value: dict[str, Any]) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _read_artifact(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 8_000_000:
        raise ValueError("source_vector_artifact_file_invalid")
    value = json.loads(path.read_text(encoding="utf-8"),
        parse_constant=lambda token: (_ for _ in ()).throw(
            ValueError("source_vector_nonfinite_json_number")))
    if not isinstance(value, dict):
        raise ValueError("source_vector_artifact_object_required")
    body = {key: item for key, item in value.items()
        if key != "artifact_digest"}
    if value.get("artifact_digest") != _canonical_digest(body):
        raise ValueError("source_vector_artifact_digest_invalid")
    return value


def _outcome(answer: Any, expected: Any) -> str:
    if answer is None:
        return "abstain"
    if (type(answer) is not int or type(expected) is not int):
        raise ValueError("source_vector_answer_type_invalid")
    return "correct" if answer == expected else "wrong"


def analyze(source: dict[str, Any]) -> dict[str, Any]:
    if (source.get("condition_ids") != list(CONDITIONS)
            or source.get("held_out_tasks_or_answers_included") is not False
            or source.get("resident_history_store_modified") is not False):
        raise ValueError("source_vector_artifact_scope_invalid")
    records = source.get("records")
    if not isinstance(records, list) or not records:
        raise ValueError("source_vector_records_invalid")

    totals = {condition: Counter() for condition in CONDITIONS}
    transitions = Counter()
    present_restored_equal = 0
    all_equal = 0
    probe_count = 0
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("source_vector_record_invalid")
        expected = record.get("expected_answers")
        conditions = record.get("conditions")
        if (not isinstance(expected, list) or not expected
                or not isinstance(conditions, dict)
                or set(conditions) != set(CONDITIONS)):
            raise ValueError("source_vector_record_shape_invalid")
        answers: dict[str, list[Any]] = {}
        for condition in CONDITIONS:
            answers[condition] = conditions[condition].get("observed_answers")
            if (not isinstance(answers[condition], list)
                    or len(answers[condition]) != len(expected)):
                raise ValueError("source_vector_condition_shape_invalid")
            for truth, answer in zip(expected, answers[condition], strict=True):
                totals[condition][_outcome(answer, truth)] += 1
        probe_count += len(expected)
        for truth, withheld, present in zip(
                expected, answers["history_withheld"],
                answers["history_present"], strict=True):
            transitions[(_outcome(withheld, truth),
                _outcome(present, truth))] += 1
        present_restored_equal += (
            answers["history_present"] == answers["history_restored"])
        all_equal += len({tuple(answers[c]) for c in CONDITIONS}) == 1

    return {
        "schema_version": "sentientos.variable_mapping_source_vector_analysis:v1",
        "source_artifact_digest": source["artifact_digest"],
        "source_task_count": len(records),
        "probe_count": probe_count,
        "conditions": {
            condition: {outcome: totals[condition][outcome]
                for outcome in OUTCOMES}
            for condition in CONDITIONS},
        "paired_probe_transitions": {
            "from": "history_withheld",
            "to": "history_present",
            "counts": [
                {"from": before, "to": after,
                    "count": transitions[(before, after)]}
                for before in OUTCOMES for after in OUTCOMES]},
        "task_answer_stability": {
            "present_equals_restored": present_restored_equal,
            "all_three_conditions_equal": all_equal,
            "task_count": len(records)},
        "held_out_material_included": False,
        "answer_vectors_included": False,
        "resident_history_input": False,
        "causal_or_learning_claim": False,
        "artifact_digest": "",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    requested_output = args.output.absolute()
    if requested_output.is_symlink():
        parser.error("output must not be a symlink")
    output = requested_output.resolve()
    if output.parent.resolve() != (ROOT / "artifacts" / "experiments").resolve():
        parser.error("output must be directly under artifacts/experiments")
    if output.exists():
        parser.error("output must be a new file")
    try:
        report = analyze(_read_artifact(args.input))
        report["artifact_digest"] = _canonical_digest({
            key: value for key, value in report.items()
            if key != "artifact_digest"})
        descriptor = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL
            | getattr(os, "O_NOFOLLOW", 0), 0o644)
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(report, sort_keys=True, indent=2,
                ensure_ascii=False, allow_nan=False) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
    except (OSError, ValueError, KeyError, TypeError,
            json.JSONDecodeError) as exc:
        parser.exit(2, f"blocked: {exc}\n")
    print(json.dumps({"output": str(output),
        "artifact_digest": report["artifact_digest"],
        "source_task_count": report["source_task_count"],
        "probe_count": report["probe_count"],
        "conditions": report["conditions"],
        "task_answer_stability": report["task_answer_stability"],
        "held_out_material_included": False,
        "causal_or_learning_claim": False}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
