"""Generate an answer-bearing private roster for a three-generation pilot.

The caller must persist the returned cohort only in the custodian's sealed
directory. This function returns the answer-free roster audit separately and
does not release inputs, create receipts, or run a learner.
"""
from __future__ import annotations

import re
import secrets
from collections.abc import Mapping
from typing import Any

from tools.score_boolean_procedure_cycle_independent import (
    CYCLE_CONDITIONS,
    TEXT_CANDIDATE_GRAMMAR,
    BooleanProcedureScoreError,
    audit_text_candidate_minimum_depth,
    audit_boolean_procedure_cycle_roster,
)


_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_TASKS_PER_GENERATION = 2
_TASK_FAMILY = "typed-text-boolean-cycle-v2"


def _token() -> str:
    return secrets.token_hex(8)


def _task(*, generation: int, task_index: int) -> dict[str, Any]:
    nonce = secrets.token_hex(32)
    task_suffix = f"g{generation}-t{task_index}-{nonce[:8]}"
    probes: list[dict[str, Any]] = []

    def add(role: str, label: str, value: str) -> None:
        probes.append({"probe_id": f"{label}-{task_suffix}",
            "role": role, "input": value})

    if generation == 0:
        marker = "mark" + _token()
        program = [{"op": "text_contains_literal", "value": marker}]
        acquisition = (f"start {marker} end", f"clear {_token()}",
            marker)
        qualification = (f"qual {marker} {_token()}", f"qual {_token()}")
        heldout = (f"held {_token()} {marker}", f"held {_token()}",
            f"{marker} held {_token()}")
    elif generation == 1:
        preceding = "pre" + _token()
        target = "target" + _token()
        replacement = "decoy" + _token()
        program = [{"op": "text_replace_after_token",
                "preceding_token": preceding, "target_token": target,
                "replacement": replacement},
            {"op": "text_length_parity", "parity": 1}]
        flags = (True, False, True, False, True, False, True, False)
        values = []
        seen_values: set[str] = set()
        for matched in flags:
            tokens = ([preceding, target, replacement, "tail"] if matched
                else [preceding, replacement, target, "tail"])
            while True:
                separators = [" " * (1 + secrets.randbelow(3))
                    for _ in range(len(tokens) - 1)]
                value = "".join(token + separators[index]
                    for index, token in enumerate(tokens[:-1])) + tokens[-1]
                if len(value) % 2:
                    separators[-1] += " "
                    value = "".join(token + separators[index]
                        for index, token in enumerate(tokens[:-1])) + tokens[-1]
                if value not in seen_values:
                    seen_values.add(value)
                    break
            values.append(value)
        acquisition = tuple(values[:3])
        qualification = tuple(values[3:5])
        heldout = tuple(values[5:])
    elif generation == 2:
        preceding_a = "prea" + _token()
        target_a = "targeta" + _token()
        replacement_a = "decoya" + _token()
        preceding_b = "preb" + _token()
        target_b = "targetb" + _token()
        replacement_b = "decoyb" + _token()
        program = [
            {"op": "text_replace_after_token",
                "preceding_token": preceding_a, "target_token": target_a,
                "replacement": replacement_a},
            {"op": "text_replace_after_token",
                "preceding_token": preceding_b, "target_token": target_b,
                "replacement": replacement_b},
            {"op": "text_length_parity", "parity": 1},
        ]
        flag_pairs = ((False, False), (False, True), (True, False),
            (True, True), (False, False), (True, False), (False, True),
            (True, True))
        values = []
        seen_values: set[str] = set()
        for match_a, match_b in flag_pairs:
            tokens_a = ([preceding_a, target_a, replacement_a] if match_a
                else [preceding_a, replacement_a, target_a])
            tokens_b = ([preceding_b, target_b, replacement_b] if match_b
                else [preceding_b, replacement_b, target_b])
            tokens = [*tokens_a, *tokens_b, "tail"]
            while True:
                separators = [" " * (1 + secrets.randbelow(3))
                    for _ in range(len(tokens) - 1)]
                value = "".join(token + separators[index]
                    for index, token in enumerate(tokens[:-1])) + tokens[-1]
                if len(value) % 2:
                    separators[-1] += " "
                    value = "".join(token + separators[index]
                        for index, token in enumerate(tokens[:-1])) + tokens[-1]
                if value not in seen_values:
                    seen_values.add(value)
                    break
            values.append(value)
        acquisition = tuple(values[:3])
        qualification = tuple(values[3:5])
        heldout = tuple(values[5:])
    else:
        raise ValueError("cognition_cycle_generation_index_invalid")

    for index, value in enumerate(acquisition):
        add("acquisition", f"a{index}", value)
    for index, value in enumerate(qualification):
        add("qualification", f"q{index}", value)
    for index, value in enumerate(heldout):
        add("heldout", f"h{index}", value)
    task = {
        "schema_version": "sentientos.boolean_procedure_cycle_task:v1",
        "task_id": "task-" + task_suffix,
        "task_family_id": _TASK_FAMILY,
        "input_type": "text",
        "program": program,
        "recurrence_context_id": "ctx_" + secrets.token_hex(32),
        "recurrence_context_status": "stable",
        "custody_nonce": nonce,
        "probe_rows": probes,
    }
    if generation > 0:
        depth_audit = audit_text_candidate_minimum_depth(task=task)
        if not depth_audit["minimum_depth_verified"]:
            raise BooleanProcedureScoreError(
                "boolean_cycle_task_minimum_depth_not_verified")
        if depth_audit["grammar_id"] != TEXT_CANDIDATE_GRAMMAR:
            raise BooleanProcedureScoreError(
                "boolean_cycle_task_candidate_grammar_mismatch")
    return task


def prepare_cognition_cycle_cohort(*, cycle_design_digest: str
        ) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build a fresh matched 7-arm, 3-generation private roster in memory."""
    if (not isinstance(cycle_design_digest, str)
            or _DIGEST.fullmatch(cycle_design_digest) is None):
        raise BooleanProcedureScoreError("boolean_cycle_design_digest_invalid")
    generations = []
    for index in range(3):
        tasks = [_task(generation=index, task_index=task_index)
            for task_index in range(_TASKS_PER_GENERATION)]
        generations.append({"generation_index": index,
            "generation_id": f"generation-{index}",
            "tasks_by_condition": {
                condition: tasks for condition in CYCLE_CONDITIONS}})
    cohort = {
        "schema_version": "sentientos.boolean_procedure_cycle_roster:v1",
        "cohort_id": "cycle-" + secrets.token_hex(16),
        "cycle_design_digest": cycle_design_digest,
        "conditions": list(CYCLE_CONDITIONS),
        "generations": generations,
    }
    audit = audit_boolean_procedure_cycle_roster(cohort=cohort)
    if (audit["generation_count"] != 3
            or audit["unique_task_count"] != 3 * _TASKS_PER_GENERATION
            or not audit["matched_task_rosters_verified"]
            or audit["cross_task_input_overlap_count"] != 0
            or audit["cross_generation_program_reuse_count"] != 0):
        raise BooleanProcedureScoreError("boolean_cycle_generated_roster_invalid")
    return cohort, audit


def verify_cohort_matches_design(*, cohort: Mapping[str, Any],
        cycle_design_digest: str) -> dict[str, Any]:
    """Re-audit a saved private cohort against its frozen design binding."""
    if (not isinstance(cohort, Mapping)
            or cohort.get("cycle_design_digest") != cycle_design_digest):
        raise BooleanProcedureScoreError("boolean_cycle_design_binding_mismatch")
    audit = audit_boolean_procedure_cycle_roster(cohort=cohort)
    if audit["unique_task_count"] != 3 * _TASKS_PER_GENERATION:
        raise BooleanProcedureScoreError("boolean_cycle_task_count_mismatch")
    return audit
