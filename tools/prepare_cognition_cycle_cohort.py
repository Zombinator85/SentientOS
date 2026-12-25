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
    BooleanProcedureScoreError,
    audit_boolean_procedure_cycle_roster,
)


_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_TASKS_PER_GENERATION = 2
_TASK_FAMILY = "typed-text-boolean-cycle-v1"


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
        marker = "mark" + _token()
        reversed_marker = marker[::-1]
        program = [{"op": "text_reverse"},
            {"op": "text_contains_literal", "value": marker}]
        acquisition = (f"start {reversed_marker} end", f"start {marker} end",
            f"{reversed_marker} {_token()}")
        qualification = (f"qual {_token()} {reversed_marker}",
            f"qual {marker} {_token()}")
        heldout = (f"held {_token()} {reversed_marker}",
            f"held {marker} {_token()}", f"{reversed_marker} held")
    elif generation == 2:
        preceding = "pre" + _token()
        target = "old" + _token()
        replacement = "new" + _token()
        marker = replacement[::-1]
        program = [{"op": "text_replace_after_token",
                "preceding_token": preceding, "target_token": target,
                "replacement": replacement},
            {"op": "text_reverse"},
            {"op": "text_contains_literal", "value": marker}]
        acquisition = (f"{preceding} {target} {_token()}",
            f"{preceding} other {_token()}", f"{_token()} {preceding} {target}")
        qualification = (f"qual {preceding} {target} {_token()}",
            f"qual {preceding} other {_token()}")
        heldout = (f"held {preceding} {target} {_token()}",
            f"held {preceding} other {_token()}",
            f"{_token()} {preceding} {target} held")
    else:
        raise ValueError("cognition_cycle_generation_index_invalid")

    for index, value in enumerate(acquisition):
        add("acquisition", f"a{index}", value)
    for index, value in enumerate(qualification):
        add("qualification", f"q{index}", value)
    for index, value in enumerate(heldout):
        add("heldout", f"h{index}", value)
    return {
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
