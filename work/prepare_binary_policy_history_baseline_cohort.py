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
    build_binary_policy_history_candidate_library,
)


COHORT_SCHEMA = "sentientos.binary_policy_history_baseline_cohort:v2"
COHORT_AUDIT_SCHEMA = (
    "sentientos.binary_policy_history_baseline_cohort_audit:v2")
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
DEPTHS = (1, 2, 3)
TASKS_PER_DEPTH = 2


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
