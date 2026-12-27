"""Custodian-side answer-free overlap audit for binary-history rosters.

Only task input types and reference programs are used. Probe rows, expected
outputs, custody nonces, task IDs, and answer-bearing archive fields are never
read or emitted by this audit.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import math
import os
import re
import stat
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from tools.score_boolean_procedure_cycle_independent import _reference_answer
from tools.score_boolean_procedure_cycle_packets import (
    _valid_binary_history_overlap_audit,
)


_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_BUNDLE_SCHEMA = "sentientos.binary_policy_history_baseline_bundle:v1"
_MAX_PROGRAMS_PER_ROSTER = 64


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _bytes_digest(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def _program_view(task: Any) -> dict[str, Any]:
    if (not isinstance(task, Mapping)
            or task.get("input_type") not in {"text", "sequence_text"}
            or not isinstance(task.get("program"), list)
            or not task["program"] or len(task["program"]) > 16
            or any(not isinstance(operation, Mapping)
                for operation in task["program"])):
        raise ValueError("binary_history_overlap_program_invalid")
    return {"input_type": task["input_type"],
        "program": [dict(operation) for operation in task["program"]]}


def _program_digest(task: Mapping[str, Any]) -> str:
    return _digest(_program_view(task))


def _literal_operands(program: Sequence[Mapping[str, Any]]) -> tuple[str, ...]:
    values = set()
    for operation in program:
        for field in ("value", "target", "replacement", "preceding_token",
                "target_token"):
            value = operation.get(field)
            if isinstance(value, str) and value:
                values.add(value)
    return tuple(sorted(values))


def _period(programs: Sequence[Sequence[Mapping[str, Any]]]) -> int:
    factors = [2]
    for program in programs:
        for operation in program:
            modulus = operation.get("modulus")
            if type(modulus) is int and 2 <= modulus <= 16:
                factors.append(modulus)
            if operation.get("op") in {"text_length_parity",
                    "sequence_length_parity"}:
                factors.append(2)
    return math.lcm(*factors)


def _witness_inputs(*, left: Mapping[str, Any],
        right: Mapping[str, Any]) -> list[Any]:
    input_type = left["input_type"]
    programs = (left["program"], right["program"])
    if input_type == "sequence_text":
        literals = sorted(set(_literal_operands(programs[0]))
            | set(_literal_operands(programs[1])))
        neutral = "sentientos-overlap-neutral"
        values: list[Any] = [[]]
        for length in range(1, 6):
            values.append([neutral] * length)
            for literal in literals:
                for position in range(length):
                    row = [neutral] * length
                    row[position] = literal
                    values.append(row)
        for first, last in itertools.product(literals, repeat=2):
            values.extend(([first, last], [first, neutral, last],
                [neutral, first, last]))
        unique = {_canonical(value): value for value in values}
        return [unique[key] for key in sorted(unique)]

    period = _period(programs)
    literals = sorted(set(_literal_operands(programs[0]))
        | set(_literal_operands(programs[1])))
    neutral = "q"
    values: set[str] = {neutral * length for length in range(period)}
    for literal in literals:
        values.add(literal)
        for padding in range(period):
            neutral_padding = neutral * padding
            values.add(neutral_padding + literal)
            values.add(literal + neutral_padding)
            values.add(literal + neutral_padding + literal)
    for first, second in itertools.combinations(literals, 2):
        values.add(first + second)
        values.add(second + first)
    return sorted(values, key=lambda value: (len(value), value))


def _find_witness(*, left: Mapping[str, Any],
        right: Mapping[str, Any]) -> str | None:
    if left["input_type"] != right["input_type"]:
        return None
    for value in _witness_inputs(left=left, right=right):
        try:
            left_output = _reference_answer(left, value)
            right_output = _reference_answer(right, value)
        except (KeyError, TypeError, ValueError, IndexError):
            return None
        if left_output != right_output:
            return _digest({"input_type": left["input_type"],
                "input": value, "left_output": left_output,
                "right_output": right_output})
    return None


def _task_programs(*, tasks: Any, source_label: str
        ) -> list[dict[str, Any]]:
    if (not isinstance(tasks, list) or not tasks
            or len(tasks) > _MAX_PROGRAMS_PER_ROSTER):
        raise ValueError("binary_history_overlap_roster_shape_invalid")
    programs = []
    for index, task in enumerate(tasks):
        view = _program_view(task)
        programs.append({"source_label": source_label,
            "task_index": index, **view,
            "program_digest": _digest(view)})
    return programs


def load_preserved_programs(*, private_directory: Path
        ) -> tuple[list[dict[str, Any]], list[str]]:
    """Load only type/program views from sealed, preserved bundle files."""
    import grp

    absolute = private_directory.absolute()
    root_info = absolute.lstat()
    root = absolute.resolve(strict=True)
    sealed_gid = grp.getgrnam("sentient-cycle-sealed").gr_gid
    if (stat.S_ISLNK(root_info.st_mode) or not stat.S_ISDIR(root_info.st_mode)
            or root_info.st_uid != os.geteuid()
            or root_info.st_gid != sealed_gid
            or stat.S_IMODE(root_info.st_mode) != 0o750
            or root != absolute):
        raise ValueError("binary_history_overlap_private_directory_invalid")
    paths = sorted(root.glob("binary-history-baseline-bundle*.json"))
    programs: list[dict[str, Any]] = []
    bundle_digests = []
    for path in paths:
        info = path.lstat()
        if (stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode)
                or info.st_uid != os.geteuid()
                or info.st_gid != sealed_gid
                or stat.S_IMODE(info.st_mode) != 0o440):
            raise ValueError("binary_history_overlap_bundle_permissions_invalid")
        raw = path.read_bytes()
        bundle = json.loads(raw)
        if (not isinstance(bundle, Mapping)
                or bundle.get("schema_version") != _BUNDLE_SCHEMA
                or not isinstance(bundle.get("freeze"), Mapping)
                or not isinstance(bundle.get("target_cohort"), Mapping)
                or not isinstance(bundle.get("source_roster"), Mapping)):
            raise ValueError("binary_history_overlap_bundle_invalid")
        freeze = bundle["freeze"]
        target = bundle["target_cohort"]
        source = bundle["source_roster"]
        freeze_schema = freeze.get("schema_version")
        if (freeze_schema not in {
                    "sentientos.binary_policy_history_baseline_freeze:v1",
                    "sentientos.binary_policy_history_baseline_freeze:v2"}
                or freeze.get("freeze_digest") != _digest({key: value
                    for key, value in freeze.items()
                    if key != "freeze_digest"})
                or freeze.get("answer_values_recorded") is not False
                or freeze.get("authority") is not False
                or (freeze_schema.endswith(":v2")
                    and (not _valid_binary_history_overlap_audit(
                            freeze.get("preserved_bundle_overlap_audit"))
                        or freeze.get("preserved_bundle_overlap_audit_digest")
                            != freeze["preserved_bundle_overlap_audit"].get(
                                "audit_digest")))
                or freeze.get("target_cohort_digest")
                != _bytes_digest(_canonical(target))
                or freeze.get("source_roster_digest")
                    != _bytes_digest(_canonical(source))
                or freeze.get("target_task_count") != len(target.get("tasks", []))
                or freeze.get("source_task_count") != len(source.get("tasks", []))
                or freeze.get("answer_values_recorded") is not False):
            raise ValueError("binary_history_overlap_bundle_binding_invalid")
        bundle_digest = _bytes_digest(raw)
        bundle_digests.append(bundle_digest)
        programs.extend(_task_programs(tasks=target.get("tasks"),
            source_label=f"{bundle_digest}:target"))
        programs.extend(_task_programs(tasks=source.get("tasks"),
            source_label=f"{bundle_digest}:source"))
    if not programs:
        raise ValueError("binary_history_overlap_preserved_inventory_empty")
    return programs, sorted(bundle_digests)


def audit_binary_policy_history_roster_overlap(*, target_tasks: Any,
        source_tasks: Any, preserved_programs: Sequence[Mapping[str, Any]],
        preserved_bundle_digests: Sequence[str]) -> dict[str, Any]:
    """Require witness-separated fresh programs against every preserved task."""
    targets = _task_programs(tasks=target_tasks, source_label="fresh-target")
    sources = _task_programs(tasks=source_tasks, source_label="fresh-source")
    if (not isinstance(preserved_programs, Sequence)
            or isinstance(preserved_programs, (str, bytes))
            or not preserved_programs
            or not isinstance(preserved_bundle_digests, Sequence)
            or isinstance(preserved_bundle_digests, (str, bytes))
            or not preserved_bundle_digests
            or any(not isinstance(value, str) or _DIGEST.fullmatch(value) is None
                for value in preserved_bundle_digests)):
        raise ValueError("binary_history_overlap_preserved_inventory_empty")
    preserved = []
    for index, raw in enumerate(preserved_programs):
        view = _program_view(raw)
        preserved.append({"source_label": f"preserved-{index}",
            "task_index": index, **view,
            "program_digest": _digest(view)})

    comparisons: dict[str, list[tuple[Mapping[str, Any], Mapping[str, Any]]]] = {
        "target_vs_preserved": [(fresh, old) for fresh in targets
            for old in preserved],
        "source_vs_preserved": [(fresh, old) for fresh in sources
            for old in preserved],
        "target_vs_source": [(target, source) for target in targets
            for source in sources],
        "target_program_pairs": [(left, right)
            for i, left in enumerate(targets) for right in targets[i + 1:]
        ],
        "related_source_families": [(left, right)
            for i, left in enumerate(sources) for right in sources[i + 1:]
            if left["input_type"] == right["input_type"] == "text"],
    }
    summary: dict[str, Any] = {}
    for stratum, pairs in comparisons.items():
        compared = exact = not_distinguished = 0
        evidence_rows = []
        for left, right in pairs:
            if left["input_type"] != right["input_type"]:
                continue
            compared += 1
            is_exact = left["program_digest"] == right["program_digest"]
            exact += int(is_exact)
            witness_digest = None if is_exact else _find_witness(
                left=left, right=right)
            if witness_digest is None:
                not_distinguished += 1
            evidence_rows.append({"left": left["program_digest"],
                "right": right["program_digest"], "exact": is_exact,
                "witness_digest": witness_digest})
        summary[stratum] = {"same_input_type_pair_count": compared,
            "exact_program_match_count": exact,
            "not_semantically_distinguished_count": not_distinguished,
            "comparison_digest": _digest(evidence_rows)}
    total_pairs = sum(row["same_input_type_pair_count"]
        for row in summary.values())
    exact_matches = sum(row["exact_program_match_count"]
        for row in summary.values())
    unresolved = sum(row["not_semantically_distinguished_count"]
        for row in summary.values())
    semantic = {"schema_version":
            "sentientos.binary_policy_history_roster_overlap_audit:v1",
        "fresh_target_program_count": len(targets),
        "fresh_source_program_count": len(sources),
        "preserved_bundle_count": len(preserved_bundle_digests),
        "preserved_bundle_digests": sorted(preserved_bundle_digests),
        "same_input_type_pair_count": total_pairs,
        "exact_program_match_count": exact_matches,
        "not_semantically_distinguished_count": unresolved,
        "comparisons_by_stratum": summary,
        "answer_values_accessed": False,
        "probe_rows_accessed": False,
        "authority": False}
    if total_pairs == 0 or exact_matches or unresolved:
        raise ValueError("binary_history_overlap_audit_failed:" + _digest(semantic))
    return {**semantic, "audit_digest": _digest(semantic)}
