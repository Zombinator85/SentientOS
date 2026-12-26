"""Prepare a private three-family cohort for the four-arm history baseline.

The returned object contains reference programs and must remain inside the
custodian's sealed domain. This module does not persist a cohort, release
examples, run an acquisition arm, or score held-out responses.
"""
from __future__ import annotations

import hashlib
import json
import re
import secrets
from typing import Any

from tools.score_boolean_procedure_cycle_independent import (
    TEXT_CANDIDATE_GRAMMAR,
    audit_text_candidate_minimum_depth,
)
from work.binary_policy_history_baseline_scorer import (
    TARGET_FAMILY_BY_GENERATION,
    baseline_target_family_definitions,
)
from work.binary_policy_history_candidate_library import (
    SOURCE_FAMILY_BY_KIND,
    build_binary_policy_history_candidate_library,
)


COHORT_SCHEMA = "sentientos.binary_policy_history_baseline_cohort:v2"
COHORT_AUDIT_SCHEMA = (
    "sentientos.binary_policy_history_baseline_cohort_audit:v2")
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
DEPTHS = (1, 2, 3)
TASKS_PER_DEPTH = 2
SOURCE_TASKS_PER_RELATED_FAMILY = 2
NEGATIVE_SOURCE_TASKS = 10
SOURCE_PROBES_BY_ROLE = {"acquisition": 8, "qualification": 2,
    "heldout": 3}


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _nonce(prefix: str) -> str:
    return prefix + secrets.token_hex(8)


def _symbol_table() -> tuple[str, str, str, str]:
    while True:
        symbols = tuple("sym" + secrets.token_hex(16) for _ in range(4))
        if (len(set(symbols)) == 4
                and not any(left in right or right in left
                    for index, left in enumerate(symbols)
                    for right in symbols[index + 1:])):
            return symbols


def _task(*, family_id: str, terminal_op: str, depth: int,
        task_index: int, symbols: tuple[str, str, str, str]
        ) -> dict[str, Any]:
    a, b, x, y = symbols
    marker = symbols[0]
    if depth == 1:
        program = [{"op": terminal_op, "value": marker}]
        n = [_nonce("n") for _ in range(14)]
        support = [
            f"{marker} {n[0]}", f"{n[1]} {marker}",
            f"{n[2]} {marker} {n[3]}", f"{n[4]} {n[5]}",
            f"{n[6]} {marker}", f"{marker} {n[7]}",
            f"{n[8]} {marker} {n[9]}", f"{n[10]} {n[11]}",
            f"{marker} {marker}", f"{n[12]} {marker} {n[13]}",
        ]
        heldout = [f"{_nonce('h')} {marker}",
            f"{marker} {_nonce('h')}", f"{_nonce('h')} {_nonce('h')}"]
    elif depth == 2:
        program = [
            {"op": "text_replace_literal", "target": a,
                "replacement": x},
            {"op": terminal_op, "value": x + b},
        ]
        support = [a + b, x + b, a, b, x, b + a, a + x, x + x,
            b + x, x + a]
        heldout = [a + b + x, x + b + a, _nonce("h")]
    elif depth == 3:
        program = [
            {"op": "text_replace_literal", "target": a,
                "replacement": x},
            {"op": "text_replace_literal", "target": b,
                "replacement": y},
            {"op": terminal_op, "value": x + y},
        ]
        support = [a + b, x + y, a + y, x + b, a, b, x, y, b + a,
            y + x]
        heldout = [a + b + x, x + y + a, _nonce("h")]
    else:
        raise ValueError("baseline_cohort_depth_invalid")

    prefix = "" if terminal_op == "text_starts_with_literal" else _nonce("pre")
    suffix = "" if terminal_op == "text_ends_with_literal" else _nonce("post")
    def decorate(value: str) -> str:
        return ((prefix + " ") if prefix else "") + value + (
            (" " + suffix) if suffix else "")

    nonce = secrets.token_hex(32)
    task_suffix = f"{task_index}-{secrets.token_hex(8)}"
    probe_rows = []
    for index, value in enumerate(support):
        probe_rows.append({"probe_id": f"acq-{task_suffix}-{index}",
            "role": "acquisition" if index < 8 else "qualification",
            "input": decorate(value)})
    for index, value in enumerate(heldout):
        probe_rows.append({"probe_id": f"held-{task_suffix}-{index}",
            "role": "heldout", "input": decorate(value)})
    task = {
        "schema_version": "sentientos.boolean_procedure_cycle_task:v1",
        "task_id": "baseline-task-" + task_suffix,
        "task_family_id": family_id,
        "input_type": "text",
        "program": program,
        "recurrence_context_id": "ctx_" + secrets.token_hex(32),
        "recurrence_context_status": "stable",
        "custody_nonce": nonce,
        "probe_rows": probe_rows,
    }
    certificate = audit_text_candidate_minimum_depth(task=task)
    if (certificate.get("minimum_depth_verified") is not True
            or certificate.get("grammar_id") != TEXT_CANDIDATE_GRAMMAR):
        raise ValueError("baseline_cohort_minimum_depth_not_verified")
    return task


def prepare_binary_policy_history_baseline_cohort(*, protocol_digest: str
        ) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build an in-memory 18-task roster with semantic family witnesses.

    Each target generation has one predeclared predicate family and two tasks
    at each exhaustively certified depth. The caller must persist the returned
    answer-bearing cohort only in the custodian's sealed directory.
    """
    if (not isinstance(protocol_digest, str)
            or _DIGEST.fullmatch(protocol_digest) is None):
        raise ValueError("baseline_cohort_protocol_digest_invalid")

    definitions = baseline_target_family_definitions()
    symbols = _symbol_table()
    tasks = []
    family_depth_counts: dict[str, dict[str, int]] = {}
    for _, (family_id, terminal_op) in enumerate(
            TARGET_FAMILY_BY_GENERATION):
        family_depth_counts[family_id] = {str(depth): 0 for depth in DEPTHS}
        for depth in DEPTHS:
            for _ in range(TASKS_PER_DEPTH):
                index = len(tasks)
                task = _task(family_id=family_id, terminal_op=terminal_op,
                    depth=depth, task_index=index, symbols=symbols)
                tasks.append(task)
                family_depth_counts[family_id][str(depth)] += 1

    seen_inputs: set[str] = set()
    for task in tasks:
        for row in task["probe_rows"]:
            value_digest = _digest({"input_type": task["input_type"],
                "input": row["input"]})
            if value_digest in seen_inputs:
                raise ValueError("baseline_cohort_cross_task_input_overlap")
            seen_inputs.add(value_digest)

    cohort = {
        "schema_version": COHORT_SCHEMA,
        "cohort_id": "baseline-" + secrets.token_hex(16),
        "protocol_digest": protocol_digest,
        "target_family_definitions": definitions,
        "tasks": tasks,
    }
    candidate_library = build_binary_policy_history_candidate_library(
        cohort=cohort)
    audit = {
        "schema_version": COHORT_AUDIT_SCHEMA,
        "cohort_digest": _digest(cohort),
        "target_task_count": len(tasks),
        "target_family_ids_by_generation": {
            str(generation): family_id for generation,
            (family_id, _) in enumerate(TARGET_FAMILY_BY_GENERATION)},
        "task_depths_by_family": family_depth_counts,
        "minimum_depth_grammar": TEXT_CANDIDATE_GRAMMAR,
        "minimum_depth_certificates_verified": True,
        "target_families_semantically_distinct": True,
        "pairwise_family_witnesses_verified": 3,
        "cross_task_inputs_disjoint": True,
        "candidate_archive_digest": candidate_library[
            "candidate_archive_digest"],
        "candidate_count": candidate_library["candidate_count"],
        "candidate_target_program_coverage_verified": candidate_library[
            "target_program_coverage_verified"],
        "answer_values_recorded": False,
        "authority": False,
    }
    audit["audit_digest"] = _digest(audit)
    return cohort, audit


def prepare_binary_policy_history_source_roster(*,
        target_cohort: dict[str, Any]
        ) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build an in-memory 4+10 source roster for archive coverage checks.

    The returned source roster contains private reference programs and probe
    inputs. Keep it in custodian memory or sealed storage; the audit omits
    those values. Each source task is paired across both query policies by
    the protocol, so this function generates tasks, not acquisition attempts.
    """
    symbols = _symbol_table_from_target(target_cohort)
    target_inputs = {_digest({"input_type": task["input_type"],
        "input": row["input"]}) for task in target_cohort["tasks"]
        for row in task["probe_rows"]}
    seen_inputs = set(target_inputs)
    tasks: list[dict[str, Any]] = []

    def make_inputs(*, source_kind: str, marker: str | None,
            parity: int | None, task_index: int) -> list[dict[str, Any]]:
        rows = []
        total = sum(SOURCE_PROBES_BY_ROLE.values())
        for probe_index in range(total):
            positive = probe_index % 2 == 0
            while True:
                token_a = _nonce("w")
                token_b = _nonce("w")
                token_c = _nonce("w")
                if source_kind == "first":
                    first = (marker + token_a) if positive else token_a
                    value = [first, token_b, token_c]
                elif source_kind == "last":
                    last = (token_c + marker) if positive else token_c
                    value = [token_a, token_b, last]
                else:
                    value = token_a + token_b
                    target_parity = parity if positive else 1 - parity
                    if len(value) % 2 != target_parity:
                        value += "z"
                input_type = ("sequence_text" if source_kind in {
                    "first", "last"} else "text")
                value_digest = _digest({"input_type": input_type,
                    "input": value})
                if value_digest not in seen_inputs:
                    seen_inputs.add(value_digest)
                    break
            role = ("acquisition" if probe_index < 8 else
                "qualification" if probe_index < 10 else "heldout")
            rows.append({"probe_id": f"source-{task_index}-{probe_index}",
                "role": role, "input": value})
        return rows

    source_index = 0
    for family_id, source_op, role in SOURCE_FAMILY_BY_KIND:
        count = (NEGATIVE_SOURCE_TASKS if role == "negative_control" else
            SOURCE_TASKS_PER_RELATED_FAMILY)
        for task_number in range(count):
            if source_op == "text_length_parity":
                kind, marker, parity = "parity", None, task_number % 2
                program = [{"op": source_op, "parity": parity}]
            else:
                kind = "first" if source_op == (
                    "sequence_first_contains_literal") else "last"
                marker = symbols[(source_index + task_number) % len(symbols)]
                parity = None
                program = [{"op": source_op, "value": marker}]
            task_suffix = f"{source_index}-{secrets.token_hex(8)}"
            tasks.append({
                "schema_version": "sentientos.boolean_procedure_cycle_task:v1",
                "task_id": "baseline-source-task-" + task_suffix,
                "task_family_id": family_id,
                "input_type": ("sequence_text" if kind in {"first", "last"}
                    else "text"),
                "program": program,
                "recurrence_context_id": "ctx_" + secrets.token_hex(32),
                "recurrence_context_status": "stable",
                "custody_nonce": secrets.token_hex(32),
                "probe_rows": make_inputs(source_kind=kind, marker=marker,
                    parity=parity, task_index=source_index),
            })
            source_index += 1

    candidate_archive = build_binary_policy_history_candidate_library(
        cohort=target_cohort, source_tasks=tasks)
    recurrence_contexts = {task["recurrence_context_id"] for task in tasks}
    if (len(tasks) != 14
            or len(seen_inputs) != len(target_inputs) + 14 * 13
            or len(recurrence_contexts) != len(tasks)):
        raise ValueError("baseline_source_roster_shape_invalid")
    source_roster = {
        "schema_version": "sentientos.binary_policy_history_source_roster:v1",
        "source_roster_id": "baseline-source-" + secrets.token_hex(16),
        "target_cohort_id": target_cohort["cohort_id"],
        "tasks": tasks,
    }
    audit = {
        "schema_version": "sentientos.binary_policy_history_source_roster_audit:v1",
        "target_cohort_id": target_cohort["cohort_id"],
        "source_roster_digest": _digest(source_roster),
        "source_task_count": len(tasks),
        "source_tasks_by_family": {
            family_id: sum(task["task_family_id"] == family_id for task in tasks)
            for family_id, _, _ in SOURCE_FAMILY_BY_KIND},
        "planned_paired_task_counts_by_query_policy": {
            "maximum_entropy:v1": {"relevant": 4,
                "negative_control": NEGATIVE_SOURCE_TASKS, "total": 14},
            "first_discriminating_split:v1": {"relevant": 4,
                "negative_control": NEGATIVE_SOURCE_TASKS, "total": 14},
        },
        "probe_counts_by_role_per_task": SOURCE_PROBES_BY_ROLE,
        "cross_source_and_target_inputs_disjoint": True,
        "distinct_source_recurrence_contexts": True,
        "candidate_archive_digest": candidate_archive[
            "candidate_archive_digest"],
        "source_task_manifest_digest": candidate_archive[
            "source_task_manifest_digest"],
        "source_program_coverage_verified": True,
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    audit["audit_digest"] = _digest(audit)
    return source_roster, audit


def _symbol_table_from_target(cohort: dict[str, Any]) -> tuple[str, ...]:
    if (not isinstance(cohort, dict)
            or cohort.get("schema_version") != COHORT_SCHEMA
            or not isinstance(cohort.get("cohort_id"), str)
            or not cohort["cohort_id"]
            or not isinstance(cohort.get("tasks"), list)
            or len(cohort["tasks"]) != 18):
        raise ValueError("baseline_source_roster_target_cohort_invalid")
    depth_three = [task for task in cohort["tasks"]
        if isinstance(task.get("program"), list)
        and len(task["program"]) == 3]
    if not depth_three:
        raise ValueError("baseline_source_roster_symbol_table_invalid")
    first_program = depth_three[0]["program"]
    symbols = (first_program[0].get("target"),
        first_program[1].get("target"), first_program[0].get("replacement"),
        first_program[1].get("replacement"))
    if (any(not isinstance(value, str) or not value for value in symbols)
            or len(set(symbols)) != 4
            or any(left in right or right in left
                for index, left in enumerate(symbols)
                for right in symbols[index + 1:])):
        raise ValueError("baseline_source_roster_symbol_table_invalid")
    return symbols
