"""Generate an answer-bearing private roster for a three-generation pilot.

The caller must persist the returned cohort only in the custodian's sealed
directory. This function returns the answer-free roster audit separately and
does not release inputs, create receipts, or run a learner.
"""
from __future__ import annotations

import hashlib
import json
import re
import secrets
from collections.abc import Mapping
from typing import Any

from tools.score_boolean_procedure_cycle_independent import (
    CYCLE_CONDITIONS,
    MAX_TARGET_TASKS_PER_GENERATION,
    MIN_TARGET_TASKS_PER_GENERATION,
    TEXT_CANDIDATE_GRAMMAR,
    BooleanProcedureScoreError,
    audit_text_candidate_minimum_depth,
    audit_boolean_procedure_cycle_roster,
    boolean_procedure_task_digest,
)
from tools.search_boolean_procedure_cycle_candidates import (
    DEFAULT_STRATEGY_ORDER,
)


_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
TARGET_TASKS_PER_GENERATION = 2
_TASK_FAMILY = "typed-text-boolean-cycle-v2"
_SEED_TASKS_PER_DEPTH = 6
_SEED_DEPTHS = 3
_SEED_TASK_COUNT = _SEED_TASKS_PER_DEPTH * _SEED_DEPTHS
_SEED_ROSTER_SCHEMA = "sentientos.boolean_procedure_cycle_seed_roster:v1"


def _token() -> str:
    return secrets.token_hex(8)


def _digest(value: Any) -> str:
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(canonical).hexdigest()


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


def prepare_cognition_cycle_cohort(*, cycle_design_digest: str,
        target_tasks_per_generation: int = TARGET_TASKS_PER_GENERATION
        ) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build a fresh matched 7-arm, 3-generation private roster in memory."""
    if (not isinstance(cycle_design_digest, str)
            or _DIGEST.fullmatch(cycle_design_digest) is None):
        raise BooleanProcedureScoreError("boolean_cycle_design_digest_invalid")
    if (type(target_tasks_per_generation) is not int
            or not MIN_TARGET_TASKS_PER_GENERATION
                <= target_tasks_per_generation
                <= MAX_TARGET_TASKS_PER_GENERATION):
        raise BooleanProcedureScoreError(
            "boolean_cycle_target_task_count_invalid")
    generations = []
    for index in range(3):
        tasks = [_task(generation=index, task_index=task_index)
            for task_index in range(target_tasks_per_generation)]
        generations.append({"generation_index": index,
            "generation_id": f"generation-{index}",
            "tasks_by_condition": {
                condition: tasks for condition in CYCLE_CONDITIONS}})
    cohort = {
        "schema_version": "sentientos.boolean_procedure_cycle_roster:v2",
        "cohort_id": "cycle-" + secrets.token_hex(16),
        "cycle_design_digest": cycle_design_digest,
        "target_tasks_per_generation": target_tasks_per_generation,
        "conditions": list(CYCLE_CONDITIONS),
        "generations": generations,
    }
    audit = audit_boolean_procedure_cycle_roster(cohort=cohort)
    if (audit["generation_count"] != 3
            or audit["unique_task_count"] != 3 * target_tasks_per_generation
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
    target_count = cohort.get("target_tasks_per_generation")
    if (type(target_count) is not int
            or not MIN_TARGET_TASKS_PER_GENERATION <= target_count
                <= MAX_TARGET_TASKS_PER_GENERATION):
        raise BooleanProcedureScoreError(
            "boolean_cycle_target_task_count_invalid")
    audit = audit_boolean_procedure_cycle_roster(cohort=cohort)
    if audit["unique_task_count"] != 3 * target_count:
        raise BooleanProcedureScoreError("boolean_cycle_task_count_mismatch")
    return audit


def prepare_cycle_seed_cohort(*, seed_design_digest: str
        ) -> tuple[dict[str, Any], dict[str, Any]]:
    """Prepare a private 18-task source roster for strategy-history bootstrap.

    This produces a plan for later independent scoring; it does not release
    examples, create outcome records, create a source archive, or run a
    learner. Every strategy priority occurs twice at each of three task
    depths so priority is not assigned only to one depth stratum.
    """
    if (not isinstance(seed_design_digest, str)
            or _DIGEST.fullmatch(seed_design_digest) is None):
        raise BooleanProcedureScoreError("boolean_cycle_seed_design_digest_invalid")
    entries = []
    for generation_index in range(_SEED_DEPTHS):
        priorities = list(DEFAULT_STRATEGY_ORDER) * 2
        secrets.SystemRandom().shuffle(priorities)
        for task_index in range(_SEED_TASKS_PER_DEPTH):
            seed_task_index = generation_index * _SEED_TASKS_PER_DEPTH + task_index
            entries.append({
                "seed_task_index": seed_task_index,
                "generation_index": generation_index,
                "strategy_priority_id": priorities[task_index],
                "task": _task(generation=generation_index,
                    task_index=task_index),
            })
    cohort = {
        "schema_version": _SEED_ROSTER_SCHEMA,
        "seed_cohort_id": "cycle-seed-" + secrets.token_hex(16),
        "seed_design_digest": seed_design_digest,
        "task_family_id": _TASK_FAMILY,
        "strategy_order": list(DEFAULT_STRATEGY_ORDER),
        "tasks": entries,
    }
    audit = audit_cycle_seed_cohort(cohort=cohort)
    return cohort, audit


def cycle_task_profile_digest(*, task: Mapping[str, Any]) -> str:
    """Digest answer-free task structure for matched history selection.

    Context nonces, probe inputs, and the task's private program parameters are
    deliberately omitted. The profile distinguishes task family, typed
    operator sequence, and composition depth so history is matched by the
    reusable task shape rather than by a caller-selected label.
    """
    boolean_procedure_task_digest(task=task)
    program = task.get("program")
    if not isinstance(program, list) or not program:
        raise BooleanProcedureScoreError("boolean_cycle_task_profile_invalid")
    operators = []
    for operation in program:
        if (not isinstance(operation, Mapping)
                or not isinstance(operation.get("op"), str)
                or not operation["op"]):
            raise BooleanProcedureScoreError("boolean_cycle_task_profile_invalid")
        operators.append(operation["op"])
    semantic = {
        "schema_version": "sentientos.boolean_procedure_cycle_task_profile:v1",
        "task_family_id": task["task_family_id"],
        "input_type": task["input_type"],
        "output_type": "boolean",
        "operator_sequence": operators,
        "composition_depth": len(operators),
    }
    return _digest(semantic)


def audit_cycle_seed_cohort(*, cohort: Mapping[str, Any]
        ) -> dict[str, Any]:
    """Return only task commitments and balance checks for a private seed roster."""
    expected_fields = {"schema_version", "seed_cohort_id",
        "seed_design_digest", "task_family_id", "strategy_order", "tasks"}
    if (not isinstance(cohort, Mapping) or set(cohort) != expected_fields
            or cohort.get("schema_version") != _SEED_ROSTER_SCHEMA
            or not isinstance(cohort.get("seed_cohort_id"), str)
            or re.fullmatch(r"cycle-seed-[0-9a-f]{32}",
                cohort["seed_cohort_id"]) is None
            or not isinstance(cohort.get("seed_design_digest"), str)
            or _DIGEST.fullmatch(cohort["seed_design_digest"]) is None
            or cohort.get("task_family_id") != _TASK_FAMILY
            or cohort.get("strategy_order") != list(DEFAULT_STRATEGY_ORDER)
            or not isinstance(cohort.get("tasks"), list)
            or len(cohort["tasks"]) != _SEED_TASK_COUNT):
        raise BooleanProcedureScoreError("boolean_cycle_seed_roster_invalid")

    seen_contexts: set[str] = set()
    seen_programs: set[str] = set()
    seen_inputs: set[str] = set()
    priority_counts = {strategy: 0 for strategy in DEFAULT_STRATEGY_ORDER}
    priority_counts_by_depth = {depth: {strategy: 0
        for strategy in DEFAULT_STRATEGY_ORDER} for depth in range(_SEED_DEPTHS)}
    task_digests = []
    for expected_index, entry in enumerate(cohort["tasks"]):
        if (not isinstance(entry, Mapping)
                or set(entry) != {"seed_task_index", "generation_index",
                    "strategy_priority_id", "task"}
                or type(entry.get("seed_task_index")) is not int
                or entry["seed_task_index"] != expected_index
                or type(entry.get("generation_index")) is not int
                or entry["generation_index"] != expected_index
                    // _SEED_TASKS_PER_DEPTH
                or entry.get("strategy_priority_id") not in DEFAULT_STRATEGY_ORDER):
            raise BooleanProcedureScoreError("boolean_cycle_seed_task_index_invalid")
        raw_task = entry.get("task")
        if not isinstance(raw_task, Mapping):
            raise BooleanProcedureScoreError("boolean_cycle_seed_task_invalid")
        task = dict(raw_task)
        task_digest = boolean_procedure_task_digest(task=task)
        if (task["task_family_id"] != _TASK_FAMILY
                or task["input_type"] != "text"
                or len(task["program"]) != entry["generation_index"] + 1
                or task["recurrence_context_status"] != "stable"):
            raise BooleanProcedureScoreError("boolean_cycle_seed_task_scope_invalid")
        if entry["generation_index"] > 0:
            depth_audit = audit_text_candidate_minimum_depth(task=task)
            if (not depth_audit["minimum_depth_verified"]
                    or depth_audit["grammar_id"] != TEXT_CANDIDATE_GRAMMAR):
                raise BooleanProcedureScoreError(
                    "boolean_cycle_seed_task_minimum_depth_not_verified")
        context_id = task["recurrence_context_id"]
        program_digest = _digest({"input_type": task["input_type"],
            "program": task["program"]})
        if context_id in seen_contexts or program_digest in seen_programs:
            raise BooleanProcedureScoreError("boolean_cycle_seed_task_reused")
        seen_contexts.add(context_id)
        seen_programs.add(program_digest)
        for row in task["probe_rows"]:
            input_digest = _digest({"input_type": task["input_type"],
                "input": row["input"]})
            if input_digest in seen_inputs:
                raise BooleanProcedureScoreError(
                    "boolean_cycle_seed_cross_task_input_overlap")
            seen_inputs.add(input_digest)
        strategy = entry["strategy_priority_id"]
        depth = entry["generation_index"]
        priority_counts[strategy] += 1
        priority_counts_by_depth[depth][strategy] += 1
        task_digests.append(task_digest)

    if (any(priority_counts[strategy] != _SEED_TASKS_PER_DEPTH
            for strategy in DEFAULT_STRATEGY_ORDER)
            or any(priority_counts_by_depth[depth][strategy] != 2
                for depth in range(_SEED_DEPTHS)
                for strategy in DEFAULT_STRATEGY_ORDER)):
        raise BooleanProcedureScoreError("boolean_cycle_seed_priority_balance_invalid")
    semantic = {
        "schema_version": "sentientos.boolean_procedure_cycle_seed_roster_audit:v1",
        "seed_cohort_id": cohort["seed_cohort_id"],
        "seed_design_digest": cohort["seed_design_digest"],
        "task_family_id": _TASK_FAMILY,
        "task_count": _SEED_TASK_COUNT,
        "task_digests": task_digests,
        "task_depth_counts": {str(depth + 1): _SEED_TASKS_PER_DEPTH
            for depth in range(_SEED_DEPTHS)},
        "strategy_priority_counts": priority_counts,
        "strategy_priority_counts_by_depth": {
            str(depth + 1): counts
            for depth, counts in priority_counts_by_depth.items()},
        "cross_task_input_overlap_count": 0,
        "unique_recurrence_context_count": len(seen_contexts),
        "minimum_depth_grammar_verified": True,
        "answer_values_recorded": False,
        "reference_answers_evaluated": False,
        "authority": False,
    }
    return {**semantic, "audit_digest": _digest(semantic)}
