"""Build one answer-free, fixed candidate archive for the history baseline.

The archive contains only bounded grammar hypotheses. It contains no cohort
task roster, probe inputs, expected outputs, or custody material. The
custodian may release this archive unchanged to every matched arm.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Any

from sentientos.experimental_procedural_skill import (
    build_experimental_program_candidate,
)
from work.binary_policy_history_baseline_scorer import (
    TARGET_FAMILY_BY_GENERATION,
)
from work.binary_policy_history_selection import (
    binary_policy_procedure_archive_digest,
)


ARCHIVE_SCHEMA = "sentientos.binary_policy_history_candidate_archive:v2"
_COHORT_SCHEMA = "sentientos.binary_policy_history_baseline_cohort:v2"
MAX_CANDIDATES = 4096
SOURCE_FAMILY_BY_KIND = (
    ("baseline-source-first-token-literal-v1",
        "sequence_first_contains_literal", "related_source"),
    ("baseline-source-last-token-literal-v1",
        "sequence_last_contains_literal", "related_source"),
    ("baseline-source-character-parity-v1",
        "text_length_parity", "negative_control"),
)


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _symbols_from_cohort(cohort: Mapping[str, Any]) -> tuple[str, ...]:
    if (not isinstance(cohort, Mapping)
            or cohort.get("schema_version") != _COHORT_SCHEMA
            or not isinstance(cohort.get("cohort_id"), str)
            or not cohort["cohort_id"]
            or not isinstance(cohort.get("tasks"), list)
            or len(cohort["tasks"]) != 18):
        raise ValueError("baseline_candidate_archive_cohort_invalid")
    depth_three = [task for task in cohort["tasks"]
        if isinstance(task, Mapping)
        and isinstance(task.get("program"), list)
        and len(task["program"]) == 3]
    if len(depth_three) != 6:
        raise ValueError("baseline_candidate_archive_symbol_table_invalid")
    first_program = depth_three[0]["program"]
    if (any(not isinstance(operation, Mapping) for operation in first_program)
            or first_program[0].get("op") != "text_replace_literal"
            or first_program[1].get("op") != "text_replace_literal"
            or not isinstance(first_program[0].get("target"), str)
            or not isinstance(first_program[0].get("replacement"), str)
            or not isinstance(first_program[1].get("target"), str)
            or not isinstance(first_program[1].get("replacement"), str)):
        raise ValueError("baseline_candidate_archive_symbol_table_invalid")
    symbols = tuple(first_program[index][field] for index, field in (
        (0, "target"), (1, "target"), (0, "replacement"),
        (1, "replacement")))
    if (len(set(symbols)) != 4
            or any(not value for value in symbols)
            or any(left in right or right in left
                for index, left in enumerate(symbols)
                for right in symbols[index + 1:])):
        raise ValueError("baseline_candidate_archive_symbol_table_invalid")
    return symbols


def build_binary_policy_history_candidate_library(*,
        cohort: Mapping[str, Any],
        source_tasks: list[Mapping[str, Any]] | None = None
        ) -> dict[str, Any]:
    """Build a fixed candidate set covering every task in one private cohort.

    The cohort's four random literals are shared across all target tasks.
    Optional source tasks must use candidates already represented in the same
    fixed archive. Target hypotheses use a canonical grammar: one-literal
    predicates; one replacement followed by a predicate, with the replacement
    direction ordered and its source absent from the final predicate literal;
    or two independent, disjoint replacements ordered by source literal and
    followed by a predicate over their replacement literals. This removes
    known redundant encodings before acquisition. Candidate IDs and the
    archive digest are deterministic for the supplied cohort.
    """
    symbols = _symbols_from_cohort(cohort)
    library_context = "ctx_" + _digest({
        "namespace": ARCHIVE_SCHEMA,
        "cohort_id": cohort["cohort_id"],
    })[7:]
    candidates_by_program: dict[tuple[str, bytes], dict[str, Any]] = {}

    def add(family_id: str, terminal_op: str,
            program: list[dict[str, Any]], *,
            input_type: str = "text") -> None:
        program_digest = _digest({"task_family_id": family_id,
            "program": program})
        key = (family_id, _canonical(program))
        if key not in candidates_by_program:
            candidates_by_program[key] = build_experimental_program_candidate(
                candidate_id="baseline-" + program_digest[7:],
                task_family_id=family_id,
                input_type=input_type,
                output_type="boolean",
                program=program,
                recurrence_context_id=library_context,
            )

    for family_id, terminal_op in TARGET_FAMILY_BY_GENERATION:
        for literal in symbols:
            add(family_id, terminal_op, [{"op": terminal_op,
                "value": literal}])
        for target in symbols:
            for replacement in symbols:
                if target >= replacement:
                    continue
                for tail in symbols:
                    if target in replacement + tail:
                        continue
                    add(family_id, terminal_op, [
                        {"op": "text_replace_literal", "target": target,
                            "replacement": replacement},
                        {"op": terminal_op, "value": replacement + tail},
                    ])
        for first_target in symbols:
            for second_target in symbols:
                if first_target >= second_target:
                    continue
                for first_replacement in symbols:
                    for second_replacement in symbols:
                        literals = (first_target, second_target,
                            first_replacement, second_replacement)
                        if (len(set(literals)) != 4
                                or first_target >= first_replacement
                                or second_target >= second_replacement):
                            continue
                        add(family_id, terminal_op, [
                            {"op": "text_replace_literal",
                                "target": first_target,
                                "replacement": first_replacement},
                            {"op": "text_replace_literal",
                                "target": second_target,
                                "replacement": second_replacement},
                            {"op": terminal_op,
                                "value": first_replacement
                                    + second_replacement},
                        ])

    for family_id, source_op, _ in SOURCE_FAMILY_BY_KIND:
        if source_op == "text_length_parity":
            for parity in (0, 1):
                add(family_id, source_op, [{"op": source_op,
                    "parity": parity}])
        else:
            for literal in symbols:
                add(family_id, source_op, [
                    {"op": source_op, "value": literal}],
                    input_type="sequence_text")

    candidates = sorted(candidates_by_program.values(),
        key=lambda row: row["candidate_digest"])
    if not candidates or len(candidates) > MAX_CANDIDATES:
        raise ValueError("baseline_candidate_archive_bound_invalid")
    covered = {(candidate["task_family_id"],
        _canonical(candidate["program"])) for candidate in candidates}
    tasks = cohort["tasks"]
    if any((task.get("task_family_id"), _canonical(task.get("program")))
            not in covered for task in tasks):
        raise ValueError("baseline_candidate_archive_target_coverage_failed")
    source_tasks = [] if source_tasks is None else source_tasks
    if (not isinstance(source_tasks, list)
            or any(not isinstance(task, Mapping)
                or not isinstance(task.get("task_family_id"), str)
                or not isinstance(task.get("program"), list)
                for task in source_tasks)):
        raise ValueError("baseline_candidate_archive_source_tasks_invalid")
    if any((task["task_family_id"], _canonical(task["program"]))
            not in covered for task in source_tasks):
        raise ValueError("baseline_candidate_archive_source_coverage_failed")
    source_task_manifest_digest = _digest([{
        "task_family_id": task["task_family_id"],
        "program": task["program"],
    } for task in source_tasks])
    archive_digest = binary_policy_procedure_archive_digest(candidates)
    source_family_candidate_counts = {
        family_id: sum(candidate["task_family_id"] == family_id
            for candidate in candidates)
        for family_id, _, _ in SOURCE_FAMILY_BY_KIND
    }
    semantic = {
        "schema_version": ARCHIVE_SCHEMA,
        "cohort_id": cohort["cohort_id"],
        "symbol_table_digest": _digest(list(symbols)),
        "candidate_count": len(candidates),
        "candidate_archive_digest": archive_digest,
        "candidates": candidates,
        "source_family_candidate_counts": source_family_candidate_counts,
        "target_task_count": len(tasks),
        "target_program_coverage_verified": True,
        "source_task_count": len(source_tasks),
        "source_task_manifest_digest": source_task_manifest_digest,
        "source_program_coverage_verified": bool(source_tasks),
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "authority": False,
        "persistent_write_performed": False,
    }
    return {**semantic, "archive_digest": _digest(semantic)}


def verify_binary_policy_history_candidate_library(*,
        cohort: Mapping[str, Any], archive: Mapping[str, Any],
        source_tasks: list[Mapping[str, Any]] | None = None
        ) -> dict[str, Any]:
    """Rebuild and compare a candidate archive against its sealed cohort."""
    expected = build_binary_policy_history_candidate_library(
        cohort=cohort, source_tasks=source_tasks)
    if not isinstance(archive, Mapping) or dict(archive) != expected:
        raise ValueError("baseline_candidate_archive_replay_mismatch")
    return {
        "schema_version":
            "sentientos.binary_policy_history_candidate_archive_verification:v1",
        "archive_digest": expected["archive_digest"],
        "candidate_archive_digest": expected["candidate_archive_digest"],
        "target_program_coverage_verified": True,
        "source_program_coverage_verified": bool(source_tasks),
        "answer_values_recorded": False,
        "authority": False,
    }
