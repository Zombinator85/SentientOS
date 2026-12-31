"""Custodian-side construction of matched, answer-free query-arm inputs.

This module freezes one support-fit candidate inventory from a task's released
acquisition examples, then projects the identical inventory and query-only
probe pool to the existing maximum-entropy and first-split runner policies.
It does not score a candidate, release query answers, or create a cohort by
itself. Callers must bind its receipt into a separately sealed cohort.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from sentientos.experimental_binary_feedback_acquisition import (
    QUERY_POLICY_FIRST_SPLIT,
    QUERY_POLICY_MAX_ENTROPY,
    select_binary_output_match_query,
)
from sentientos.experimental_procedural_skill import (
    build_experimental_program_candidate,
)
from work.binary_policy_history_baseline_scorer import (
    BaselineScoreError,
    build_binary_policy_history_empty_history_selection,
    create_binary_policy_history_feedback_response,
)
from tools.score_boolean_procedure_cycle_independent import (
    boolean_procedure_task_digest,
    release_boolean_procedure_acquisition_examples,
)
from tools.search_boolean_procedure_cycle_candidates import (
    SEARCH_GRAMMAR,
    _validate_acquisition_release,
    propose_cycle_candidate_pool,
)


SCHEMA_VERSION = "sentientos.native_query_policy_pilot_inventory:v1"
QUERY_POLICY_IDS = (QUERY_POLICY_MAX_ENTROPY, QUERY_POLICY_FIRST_SPLIT)
MAX_QUERY_PROGRAM_EVALUATIONS = 65_536
PILOT_BUNDLE_SCHEMA = "sentientos.native_query_policy_pilot_bundle:v1"
PILOT_FREEZE_SCHEMA = "sentientos.native_query_policy_pilot_freeze:v1"
PILOT_IMPLEMENTATION_FILES = (
    "sentientos/experimental_binary_feedback_acquisition.py",
    "sentientos/experimental_procedural_skill.py",
    "tools/binary_policy_history_lifecycle.py",
    "tools/run_binary_policy_history_acquisition.py",
    "tools/score_boolean_procedure_cycle_independent.py",
    "tools/score_boolean_procedure_cycle_packets.py",
    "tools/search_boolean_procedure_cycle_candidates.py",
    "tools/cognition_cycle_runner_process.py",
    "tools/prepare_cognition_cycle_cohort.py",
    "tools/cognition_cycle_custodian_action.py",
    "work/binary_policy_history_acquisition.py",
    "work/binary_policy_history_baseline_scorer.py",
    "work/native_query_policy_pilot.py",
)
PILOT_SCORER_FILES = (
    "tools/score_boolean_procedure_cycle_independent.py",
    "tools/score_boolean_procedure_cycle_packets.py",
    "work/binary_policy_history_baseline_scorer.py",
)


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def current_query_policy_pilot_implementation_file_digests() -> dict[str, str]:
    repo_root = Path(__file__).resolve(strict=True).parent.parent
    observed = {}
    for relative in PILOT_IMPLEMENTATION_FILES:
        try:
            observed[relative] = "sha256:" + hashlib.sha256(
                (repo_root / relative).read_bytes()).hexdigest()
        except OSError as exc:
            raise ValueError(
                "query_policy_pilot_implementation_unavailable") from exc
    return observed


def current_query_policy_pilot_scorer_digest() -> str:
    implementations = current_query_policy_pilot_implementation_file_digests()
    return _digest({path: implementations[path] for path in PILOT_SCORER_FILES})


def native_query_policy_pilot_protocol_plan(*, tasks_per_generation: int = 2,
        maximum_support_fit_candidates: int = 32, query_probe_count: int = 4,
        max_feedback_labels: int = 1,
        max_candidate_evaluations: int = 5_000_000) -> dict[str, Any]:
    """Pin the smallest fresh three-depth matched query-policy cohort."""
    if (type(tasks_per_generation) is not int
            or not 2 <= tasks_per_generation <= 16
            or type(maximum_support_fit_candidates) is not int
            or not 1 <= maximum_support_fit_candidates <= 4096
            or type(query_probe_count) is not int
            or not 1 <= query_probe_count <= 64
            or type(max_feedback_labels) is not int
            or not 0 <= max_feedback_labels <= query_probe_count
            or type(max_candidate_evaluations) is not int
            or not 1 <= max_candidate_evaluations <= 5_000_000):
        raise ValueError("query_policy_pilot_protocol_input_invalid")
    semantic = {"schema_version":
            "sentientos.native_query_policy_pilot_protocol:v1",
        "task_family_id": "text-procedure-v1",
        "generation_count": 3,
        "tasks_per_generation": tasks_per_generation,
        "target_depths_by_generation": [1, 2, 3],
        "candidate_pool_policy": "single_pass_support_fit:v1",
        "maximum_support_fit_candidates": maximum_support_fit_candidates,
        "max_candidate_evaluations": max_candidate_evaluations,
        "query_probe_generation": "ordered_acquisition_vocabulary_pairs_with_task_marker:v1",
        "query_probe_count": query_probe_count,
        "query_policy_ids": list(QUERY_POLICY_IDS),
        "max_feedback_labels_per_task": max_feedback_labels,
        "query_inputs_disjoint_from_all_scored_task_inputs": True,
        "qualification_precedes_heldout_scoring": True,
        "oracle_feedback": "signed_binary_output_match:v1",
        "model_inference": False, "cuda_used": False,
        "gpu_used": False, "authority": False}
    return {**semantic, "protocol_digest": _digest(semantic)}


def generate_disjoint_query_probe_pools(*, tasks: Sequence[Mapping[str, Any]],
        query_probe_count: int) -> dict[str, list[dict[str, str]]]:
    """Derive unlabeled query inputs from each task's acquisition vocabulary.

    A task-specific marker makes probes distinct across tasks. Every generated
    input is checked against all acquisition, qualification, and held-out
    inputs before a pool is returned. No reference outputs are evaluated.
    """
    if (not isinstance(tasks, Sequence)
            or isinstance(tasks, (str, bytes, bytearray)) or not tasks
            or type(query_probe_count) is not int
            or not 1 <= query_probe_count <= 64
            or any(not isinstance(task, Mapping) for task in tasks)):
        raise ValueError("query_policy_pilot_probe_generation_invalid")
    from tools.score_boolean_procedure_cycle_independent import (
        boolean_procedure_task_digest, release_boolean_procedure_acquisition_examples,
    )

    task_inputs = {_digest(row["input"]) for task in tasks
        for row in task.get("probe_rows", []) if isinstance(row, Mapping)
        and isinstance(row.get("input"), str)}
    all_query_inputs: set[str] = set()
    result: dict[str, list[dict[str, str]]] = {}
    seen_task_digests: set[str] = set()
    for task in tasks:
        task_digest = boolean_procedure_task_digest(task=task)
        if task_digest in seen_task_digests:
            raise ValueError("query_policy_pilot_probe_task_duplicate")
        seen_task_digests.add(task_digest)
        release = release_boolean_procedure_acquisition_examples(task=task)
        _, _, _, words, input_type = _validate_acquisition_release(release)
        if input_type != "text":
            raise ValueError("query_policy_pilot_probe_task_type_invalid")
        vocabulary = sorted(set(words))
        marker = "qp" + task_digest[7:23]
        rows: list[dict[str, str]] = []
        for index, (left, right) in enumerate(itertools.product(
                vocabulary, repeat=2)):
            value = f"{left} {right} {marker}{index:03d}"
            input_digest = _digest(value)
            if input_digest in task_inputs or input_digest in all_query_inputs:
                continue
            rows.append({"probe_id": f"qp-{task_digest[7:19]}-{index:03d}",
                "input": value})
            all_query_inputs.add(input_digest)
            if len(rows) == query_probe_count:
                break
        if len(rows) != query_probe_count:
            raise ValueError("query_policy_pilot_probe_pool_too_small")
        result[task_digest] = rows
    return result


def _target_is_in_declared_grammar(*, target_program: Sequence[Any],
        words: Sequence[str], input_type: str) -> bool:
    if input_type != "text":
        return False
    vocabulary = set(words)
    odd_word = next((word for word in words if len(word) % 2 == 1), None)

    def is_predicate(operation: Any, *, length_only: bool = False) -> bool:
        if not isinstance(operation, Mapping):
            return False
        name = operation.get("op")
        if name == "text_length_parity":
            return (set(operation) == {"op", "parity"}
                and type(operation.get("parity")) is int
                and operation["parity"] in {0, 1})
        if name == "text_length_modulo":
            modulus = operation.get("modulus")
            residue = operation.get("residue")
            return (set(operation) == {"op", "modulus", "residue"}
                and type(modulus) is int and 2 <= modulus <= 16
                and type(residue) is int and 0 <= residue < modulus
                and (not length_only or modulus == 3))
        return (not length_only and name in {
                "text_contains_literal", "text_starts_with_literal",
                "text_ends_with_literal"}
            and set(operation) == {"op", "value"}
            and isinstance(operation.get("value"), str)
            and operation["value"] in vocabulary)

    def is_rewrite(operation: Any) -> bool:
        if not isinstance(operation, Mapping):
            return False
        replacement = operation.get("replacement")
        return (set(operation) == {"op", "preceding_token", "target_token",
                "replacement"}
            and operation.get("op") == "text_replace_after_token"
            and operation.get("preceding_token") in vocabulary
            and operation.get("target_token") in vocabulary
            and isinstance(replacement, str)
            and replacement in ({""} if odd_word is None
                else {"", odd_word}))

    if len(target_program) == 1:
        return is_predicate(target_program[0])
    if len(target_program) == 2:
        return is_rewrite(target_program[0]) and is_predicate(
            target_program[1], length_only=True)
    if len(target_program) == 3:
        return (is_rewrite(target_program[0])
            and is_rewrite(target_program[1])
            and is_predicate(target_program[2], length_only=True))
    return False


def build_matched_query_policy_inventory(*, task: Mapping[str, Any],
        query_probe_pool: Sequence[Mapping[str, Any]],
        maximum_support_fit_candidates: int,
        max_feedback_labels: int,
        max_candidate_evaluations: int = 5_000_000) -> dict[str, Any]:
    """Build matched answer-free inputs for both existing query policies.

    The candidate pool is generated only from the acquisition release. Query
    inputs are separately supplied and must be disjoint from every task probe,
    including acquisition, qualification, and held-out rows. The returned
    inventory contains no task program, reference outputs, or probe labels.
    """
    if (not isinstance(task, Mapping)
            or task.get("input_type") != "text"
            or not isinstance(query_probe_pool, Sequence)
            or isinstance(query_probe_pool, (str, bytes, bytearray))
            or not query_probe_pool
            or len(query_probe_pool) > 256
            or type(maximum_support_fit_candidates) is not int
            or not 1 <= maximum_support_fit_candidates <= 4096
            or type(max_feedback_labels) is not int
            or not 0 <= max_feedback_labels <= len(query_probe_pool)
            or type(max_candidate_evaluations) is not int
            or not 1 <= max_candidate_evaluations <= 5_000_000):
        raise ValueError("query_policy_pilot_input_invalid")
    checked_task_digest = boolean_procedure_task_digest(task=task)
    task_family_id = task.get("task_family_id")
    task_inputs = {_digest(row["input"]) for row in task["probe_rows"]}
    query_rows: list[dict[str, Any]] = []
    query_ids: set[str] = set()
    query_inputs: set[str] = set()
    for row in query_probe_pool:
        if (not isinstance(row, Mapping)
                or set(row) != {"probe_id", "input"}
                or not isinstance(row.get("probe_id"), str)
                or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,255}",
                    row["probe_id"]) is None
                or row["probe_id"] in query_ids
                or not isinstance(row.get("input"), str)
                or len(row["input"]) > 4096):
            raise ValueError("query_policy_pilot_probe_invalid")
        input_digest = _digest(row["input"])
        if input_digest in query_inputs or input_digest in task_inputs:
            raise ValueError("query_policy_pilot_probe_overlap")
        query_ids.add(row["probe_id"])
        query_inputs.add(input_digest)
        query_rows.append({"probe_id": row["probe_id"],
            "input": row["input"]})

    release = release_boolean_procedure_acquisition_examples(task=task)
    _, _, _, words, _ = _validate_acquisition_release(release)
    if task_family_id != task.get("task_family_id"):
        raise ValueError("query_policy_pilot_task_family_invalid")
    pool = propose_cycle_candidate_pool(
        acquisition_release=release,
        maximum_support_fit_candidates=maximum_support_fit_candidates,
        max_candidate_evaluations=max_candidate_evaluations)
    if (pool.get("status") not in {
                "support_fit_pool_limit_reached", "search_exhausted",
                "search_budget_exceeded"}
            or not isinstance(pool.get("candidate_pool"), list)):
        raise ValueError("query_policy_pilot_candidate_pool_invalid")
    candidates = [build_experimental_program_candidate(
        candidate_id=f"query-pool-{index:04d}",
        task_family_id=task_family_id, input_type=task["input_type"],
        output_type="boolean", program=row["candidate_program"],
        recurrence_context_id=task["recurrence_context_id"])
        for index, row in enumerate(pool["candidate_pool"])]
    candidate_digests = [row["candidate_digest"] for row in candidates]
    candidate_set_digest = _digest(sorted(candidate_digests))
    query_pool_digest = _digest(query_rows)
    grammar_representable = _target_is_in_declared_grammar(
        target_program=task["program"], words=words,
        input_type=task["input_type"])
    target_in_pool = any(_canonical(row["program"])
        == _canonical(task["program"])
        for row in candidates)
    distinct_program_count = len({_canonical(row["program"])
        for row in candidates})
    query_arm_eligibility_reason = (
        "fewer_than_two_distinct_programs" if distinct_program_count < 2
        else "selector_evaluation_bound_exceeded"
        if distinct_program_count * len(query_rows)
            > MAX_QUERY_PROGRAM_EVALUATIONS else None)
    query_arm_eligible = query_arm_eligibility_reason is None
    semantic = {
        "schema_version": SCHEMA_VERSION,
        "task_digest": checked_task_digest,
        "task_family_id": task_family_id,
        "acquisition_release_digest": release["release_digest"],
        "candidate_pool_digest": pool["search_digest"],
        "declared_grammar_id": pool["grammar_id"],
        "maximum_support_fit_candidates": maximum_support_fit_candidates,
        "candidate_set_digest": candidate_set_digest,
        "candidate_count": len(candidates),
        "candidate_pool_complete": pool["candidate_pool_complete"],
        "candidate_pool_status": pool["status"],
        "grammar_representable": grammar_representable,
        "target_in_bounded_pool": target_in_pool,
        "distinct_program_count": distinct_program_count,
        "query_arm_eligible": query_arm_eligible,
        "query_arm_eligibility_reason": query_arm_eligibility_reason,
        "query_selector_program_probe_evaluation_bound":
            MAX_QUERY_PROGRAM_EVALUATIONS,
        "candidate_programs_enumerated": pool[
            "candidate_programs_enumerated"],
        "candidate_evaluations": pool["candidate_evaluations"],
        "max_candidate_evaluations": max_candidate_evaluations,
        "candidate_example_evaluations": pool[
            "candidate_example_evaluations"],
        "support_label_count": pool["support_label_count"],
        "query_pool_digest": query_pool_digest,
        "query_probe_count": len(query_rows),
        "max_feedback_labels": max_feedback_labels,
        "query_policy_ids": list(QUERY_POLICY_IDS),
        "query_inputs_disjoint_from_task_probes": True,
        "qualification_performed": False,
        "heldout_answers_accessed": False,
        "target_program_accessed_by_candidate_search": False,
        "authority": False,
    }
    return {**semantic, "inventory_digest": _digest(semantic),
        "candidates": candidates, "query_probe_pool": query_rows}


def verify_matched_query_policy_inventory(*, task: Mapping[str, Any],
        inventory: Mapping[str, Any]
        ) -> dict[str, Any]:
    """Verify inventory commitments and ensure both arms share exact inputs."""
    if not isinstance(inventory, Mapping):
        raise ValueError("query_policy_pilot_inventory_invalid")
    semantic = {key: value for key, value in inventory.items()
        if key not in {"inventory_digest", "candidates", "query_probe_pool"}}
    candidates = inventory.get("candidates")
    probes = inventory.get("query_probe_pool")
    task_digest = boolean_procedure_task_digest(task=task)
    release = release_boolean_procedure_acquisition_examples(task=task)
    _, _, _, words, _ = _validate_acquisition_release(release)
    regenerated_pool = propose_cycle_candidate_pool(
        acquisition_release=release,
        maximum_support_fit_candidates=inventory.get(
            "maximum_support_fit_candidates"),
        max_candidate_evaluations=inventory.get("max_candidate_evaluations"))
    expected_candidates = [build_experimental_program_candidate(
        candidate_id=f"query-pool-{index:04d}",
        task_family_id=task.get("task_family_id"),
        input_type=task.get("input_type"), output_type="boolean",
        program=row["candidate_program"],
        recurrence_context_id=task.get("recurrence_context_id"))
        for index, row in enumerate(regenerated_pool.get("candidate_pool", []))]
    target_program = _canonical(task["program"])
    target_in_pool = any(_canonical(row.get("program")) == target_program
        for row in candidates if isinstance(row, Mapping))
    task_inputs = {_digest(row["input"]) for row in task["probe_rows"]}
    query_inputs = set()
    query_ids = set()
    query_shape_valid = True
    for row in probes if isinstance(probes, list) else []:
        if (not isinstance(row, Mapping)
                or set(row) != {"probe_id", "input"}
                or not isinstance(row.get("probe_id"), str)
                or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,255}",
                    row["probe_id"]) is None
                or not isinstance(row.get("input"), str)
                or len(row["input"]) > 4096):
            query_shape_valid = False
            break
        query_ids.add(row["probe_id"])
        query_inputs.add(_digest(row["input"]))
    if (len(query_ids) != len(probes) or len(query_inputs) != len(probes)
            or query_inputs.intersection(task_inputs)):
        query_shape_valid = False
    expected_fields = {
        "schema_version", "task_digest", "task_family_id",
        "acquisition_release_digest", "candidate_pool_digest",
        "declared_grammar_id", "maximum_support_fit_candidates",
        "candidate_set_digest", "candidate_count",
        "candidate_pool_complete", "candidate_pool_status",
        "grammar_representable", "target_in_bounded_pool",
        "distinct_program_count", "query_arm_eligible",
        "query_arm_eligibility_reason",
        "query_selector_program_probe_evaluation_bound",
        "candidate_programs_enumerated",
        "candidate_evaluations", "candidate_example_evaluations",
        "max_candidate_evaluations", "support_label_count",
        "query_pool_digest", "query_probe_count",
        "max_feedback_labels", "query_policy_ids",
        "query_inputs_disjoint_from_task_probes",
        "qualification_performed", "heldout_answers_accessed",
        "target_program_accessed_by_candidate_search", "authority",
    }
    if (set(semantic) != expected_fields
            or not isinstance(candidates, list)
            or any(not isinstance(row, Mapping) for row in candidates)
            or not isinstance(probes, list)
            or any(not isinstance(row, Mapping) for row in probes)
            or inventory.get("schema_version") != SCHEMA_VERSION
            or inventory.get("inventory_digest") != _digest(semantic)
            or inventory.get("task_digest") != task_digest
            or inventory.get("task_family_id") != task.get("task_family_id")
            or inventory.get("acquisition_release_digest")
                != release["release_digest"]
            or not query_shape_valid
            or not isinstance(probes, list) or not probes
            or len(probes) > 256
            or inventory.get("query_policy_ids") != list(QUERY_POLICY_IDS)
            or (not candidates and inventory.get("candidate_pool_status")
                not in {"search_exhausted", "search_budget_exceeded"})
            or inventory.get("candidate_pool_status") not in {
                "support_fit_pool_limit_reached", "search_exhausted",
                "search_budget_exceeded"}
            or inventory.get("declared_grammar_id") != SEARCH_GRAMMAR
            or inventory.get("candidate_pool_digest")
                != regenerated_pool.get("search_digest")
            or inventory.get("candidate_pool_status")
                != regenerated_pool.get("status")
            or inventory.get("candidate_pool_complete")
                != regenerated_pool.get("candidate_pool_complete")
            or candidates != expected_candidates
            or any(inventory.get(field) != regenerated_pool.get(pool_field)
                for field, pool_field in (
                    ("candidate_programs_enumerated",
                        "candidate_programs_enumerated"),
                    ("candidate_evaluations", "candidate_evaluations"),
                    ("candidate_example_evaluations",
                        "candidate_example_evaluations"),
                    ("support_label_count", "support_label_count")))
            or type(inventory.get("maximum_support_fit_candidates")) is not int
            or not 1 <= inventory["maximum_support_fit_candidates"] <= 4096
            or any(row.get("task_family_id") != inventory.get("task_family_id")
                for row in candidates)
            or any(dict(row) != build_experimental_program_candidate(
                candidate_id=row.get("candidate_id"),
                task_family_id=row.get("task_family_id"),
                input_type=row.get("input_type"),
                output_type=row.get("output_type"),
                program=row.get("program"),
                recurrence_context_id=row.get(
                    "target_recurrence_context_id"))
                for row in candidates)
            or _digest(sorted(row["candidate_digest"] for row in candidates))
                != inventory.get("candidate_set_digest")
            or _digest(probes) != inventory.get("query_pool_digest")
            or inventory.get("query_inputs_disjoint_from_task_probes") is not True
            or type(inventory.get("candidate_pool_complete")) is not bool
            or inventory.get("candidate_pool_status") not in {
                "support_fit_pool_limit_reached", "search_exhausted",
                "search_budget_exceeded"}
            or type(inventory.get("grammar_representable")) is not bool
            or inventory["grammar_representable"]
                != _target_is_in_declared_grammar(
                    target_program=task["program"], words=words,
                    input_type=task["input_type"])
            or type(inventory.get("target_in_bounded_pool")) is not bool
            or inventory["target_in_bounded_pool"] != target_in_pool
            or type(inventory.get("candidate_count")) is not int
            or inventory["candidate_count"] != len(candidates)
            or type(inventory.get("distinct_program_count")) is not int
            or not 0 <= inventory["distinct_program_count"] <= len(candidates)
            or inventory["distinct_program_count"] != len({
                _canonical(row["program"]) for row in candidates})
            or type(inventory.get("query_arm_eligible")) is not bool
            or inventory["query_arm_eligible"]
                != (inventory["distinct_program_count"] >= 2
                    and inventory["distinct_program_count"] * len(probes)
                        <= MAX_QUERY_PROGRAM_EVALUATIONS)
            or inventory.get("query_arm_eligibility_reason") != (
                None if inventory["query_arm_eligible"]
                else "fewer_than_two_distinct_programs"
                if inventory["distinct_program_count"] < 2
                else "selector_evaluation_bound_exceeded")
            or inventory.get("query_selector_program_probe_evaluation_bound")
                != MAX_QUERY_PROGRAM_EVALUATIONS
            or type(inventory.get("query_probe_count")) is not int
            or inventory["query_probe_count"] != len(probes)
            or type(inventory.get("max_feedback_labels")) is not int
            or not 0 <= inventory["max_feedback_labels"] <= len(probes)
            or type(inventory.get("max_candidate_evaluations")) is not int
            or not 1 <= inventory["max_candidate_evaluations"] <= 5_000_000
            or any(type(inventory.get(field)) is not int
                or inventory[field] < 0 for field in (
                    "candidate_programs_enumerated", "candidate_evaluations",
                    "candidate_example_evaluations", "support_label_count"))
            or inventory.get("qualification_performed") is not False
            or inventory.get("heldout_answers_accessed") is not False
            or inventory.get("target_program_accessed_by_candidate_search") is not False
            or inventory.get("authority") is not False):
        raise ValueError("query_policy_pilot_inventory_invalid")
    arm_inputs = {policy_id: {
        "task_digest": inventory["task_digest"],
        "task_family_id": inventory["task_family_id"],
        "candidates": list(candidates),
        "acquisition_probe_pool": list(probes),
        "max_feedback_labels": inventory["max_feedback_labels"],
        "selected_query_policy_id": policy_id,
    } for policy_id in QUERY_POLICY_IDS} if inventory[
        "query_arm_eligible"] else {}
    return {"schema_version":
            "sentientos.native_query_policy_pilot_inventory_verification:v1",
        "inventory_digest": inventory["inventory_digest"],
        "candidate_set_digest": inventory["candidate_set_digest"],
        "query_pool_digest": inventory["query_pool_digest"],
        "query_arm_eligible": inventory["query_arm_eligible"],
        "matched_candidate_inventory": True,
        "matched_query_pool": True,
        "heldout_disjointness_bound": True,
        "arm_inputs": arm_inputs,
        "authority": False}


def aggregate_custodian_coverage_diagnosis(*, rows: Sequence[Mapping[str, Any]]
        ) -> dict[str, Any]:
    """Return coverage and target-survival counts after every feedback step.

    This function is custodian-only. Each input row carries the private task,
    its inventory, candidate digests independently replayed after each
    released feedback label, and remaining query-probe IDs from that replay.
    The result exposes no task IDs, program digests, probe IDs, inputs, or
    expected outputs. Callers must verify signed feedback before supplying
    the replayed survivor trajectory and remaining query probes.

    At each replay step, both existing query policies are evaluated against
    exactly the remaining disjoint probes. The aggregate reports whether a
    query is still available and the selector's candidate/probe work; this is
    diagnostic work and must be accounted separately from the original run.
    """
    if (not isinstance(rows, Sequence)
            or isinstance(rows, (str, bytes, bytearray)) or not rows):
        raise ValueError("query_policy_pilot_diagnosis_rows_invalid")
    counts = {
        "candidate_pool_complete_task_count": 0,
        "candidate_pool_incomplete_task_count": 0,
        "grammar_representable_task_count": 0,
        "grammar_unrepresentable_task_count": 0,
        "target_in_bounded_pool_task_count": 0,
        "multiple_target_hypotheses_in_bounded_pool_task_count": 0,
        "target_absent_due_grammar_limit_task_count": 0,
        "target_absent_due_search_budget_task_count": 0,
        "target_absent_due_candidate_pool_limit_task_count": 0,
        "target_absent_despite_complete_representable_grammar_task_count": 0,
        "feedback_observed_task_count": 0,
        "survival_eligible_task_count": 0,
        "target_survived_feedback_task_count": 0,
        "post_feedback_multiple_hypotheses_task_count": 0,
        "post_feedback_ambiguous_task_count": 0,
    }
    per_step: dict[int, dict[str, int]] = {}
    for row in rows:
        if (not isinstance(row, Mapping)
                or set(row) != {"task", "inventory", "feedback_label_count",
                    "survivor_candidate_digests_by_feedback_step",
                    "remaining_query_probe_ids_by_feedback_step"}
                or not isinstance(row.get("task"), Mapping)
                or not isinstance(row.get("inventory"), Mapping)
                or type(row.get("feedback_label_count")) is not int
                or row["feedback_label_count"] < 0
                or not isinstance(row.get(
                    "survivor_candidate_digests_by_feedback_step"), list)
                or not isinstance(row.get(
                    "remaining_query_probe_ids_by_feedback_step"), list)):
            raise ValueError("query_policy_pilot_diagnosis_row_invalid")
        task = row["task"]
        inventory = row["inventory"]
        verify_matched_query_policy_inventory(task=task, inventory=inventory)
        if boolean_procedure_task_digest(task=task) != inventory["task_digest"]:
            raise ValueError("query_policy_pilot_diagnosis_task_binding_invalid")
        counts["candidate_pool_complete_task_count" if inventory[
            "candidate_pool_complete"] else
            "candidate_pool_incomplete_task_count"] += 1
        if inventory["grammar_representable"]:
            counts["grammar_representable_task_count"] += 1
        else:
            counts["grammar_unrepresentable_task_count"] += 1
        target_program = _canonical(task["program"])
        target_candidates = [candidate for candidate in inventory["candidates"]
            if _canonical(candidate["program"]) == target_program]
        present = bool(target_candidates)
        if (present != inventory["target_in_bounded_pool"]
                or (present and not inventory["grammar_representable"])):
            raise ValueError("query_policy_pilot_diagnosis_coverage_mismatch")
        if present:
            counts["target_in_bounded_pool_task_count"] += 1
            if inventory["distinct_program_count"] > 1:
                counts["multiple_target_hypotheses_in_bounded_pool_task_count"] += 1
        elif not inventory["grammar_representable"]:
            counts["target_absent_due_grammar_limit_task_count"] += 1
        elif inventory["candidate_pool_status"] == "search_budget_exceeded":
            counts["target_absent_due_search_budget_task_count"] += 1
        elif inventory["candidate_pool_status"] == "support_fit_pool_limit_reached":
            counts["target_absent_due_candidate_pool_limit_task_count"] += 1
        elif inventory["candidate_pool_complete"]:
            counts[
                "target_absent_despite_complete_representable_grammar_task_count"
            ] += 1
        else:
            raise ValueError("query_policy_pilot_incomplete_pool_status_invalid")

        labels = row["feedback_label_count"]
        trajectory = row["survivor_candidate_digests_by_feedback_step"]
        remaining_probe_ids_by_step = row[
            "remaining_query_probe_ids_by_feedback_step"]
        if (labels > inventory["max_feedback_labels"] or labels != len(trajectory)
                or labels != len(remaining_probe_ids_by_step)
                or (labels > 0 and not inventory["query_arm_eligible"])):
            raise ValueError("query_policy_pilot_diagnosis_survivors_invalid")
        candidate_digests = {candidate["candidate_digest"]
            for candidate in inventory["candidates"]}
        target_candidate_digests = {candidate["candidate_digest"]
            for candidate in target_candidates}
        prior_survivors = candidate_digests
        final_target_survived = False
        if labels:
            counts["feedback_observed_task_count"] += 1
        for step_index, survivor_digests in enumerate(trajectory):
            if (not isinstance(survivor_digests, list) or not survivor_digests
                    or any(not isinstance(digest, str)
                        for digest in survivor_digests)):
                raise ValueError(
                    "query_policy_pilot_diagnosis_survivors_invalid")
            step_survivors = set(survivor_digests)
            if (len(step_survivors) != len(survivor_digests)
                    or not step_survivors.issubset(candidate_digests)
                    or not step_survivors.issubset(prior_survivors)):
                raise ValueError(
                    "query_policy_pilot_diagnosis_survivors_invalid")
            prior_survivors = step_survivors
            surviving_programs = {_canonical(candidate["program"])
                for candidate in inventory["candidates"]
                if candidate["candidate_digest"] in prior_survivors}
            step = per_step.setdefault(step_index, {
                "feedback_observed_task_count": 0,
                "survival_eligible_task_count": 0,
                "target_survived_task_count": 0,
                "multiple_hypotheses_task_count": 0,
                "post_feedback_ambiguous_task_count": 0,
                "remaining_query_probe_task_count": 0,
                "selector_query_selected_policy_count": 0,
                "selector_no_discriminating_query_policy_count": 0,
                "selector_candidate_unique_policy_count": 0,
                "selector_no_probe_remaining_policy_count": 0,
                "selector_program_probe_evaluations": 0,
                "target_survived_with_multiple_hypotheses_and_query_available_task_count": 0,
                "target_survived_with_multiple_hypotheses_and_no_query_task_count": 0,
                "target_survived_with_multiple_hypotheses_and_no_probe_task_count": 0})
            step["feedback_observed_task_count"] += 1
            if len(surviving_programs) > 1:
                step["multiple_hypotheses_task_count"] += 1
            final_target_survived = bool(target_candidate_digests.intersection(
                prior_survivors))
            if present:
                step["survival_eligible_task_count"] += 1
                if final_target_survived:
                    step["target_survived_task_count"] += 1
                    if len(surviving_programs) > 1:
                        step["post_feedback_ambiguous_task_count"] += 1
            probe_ids = remaining_probe_ids_by_step[step_index]
            available_probe_ids = {probe["probe_id"] for probe in
                inventory["query_probe_pool"]}
            if (not isinstance(probe_ids, list)
                    or any(not isinstance(probe_id, str)
                        for probe_id in probe_ids)
                    or len(probe_ids) != len(set(probe_ids))
                    or not set(probe_ids).issubset(available_probe_ids)):
                raise ValueError(
                    "query_policy_pilot_diagnosis_remaining_probes_invalid")
            remaining_probes = [probe for probe in
                inventory["query_probe_pool"]
                if probe["probe_id"] in set(probe_ids)]
            if remaining_probes:
                step["remaining_query_probe_task_count"] += 1
            query_available = False
            if inventory["query_arm_eligible"]:
                surviving_candidates = [candidate for candidate in
                    inventory["candidates"] if candidate[
                        "candidate_digest"] in prior_survivors]
                for policy_id in QUERY_POLICY_IDS:
                    if not remaining_probes:
                        step[
                            "selector_no_probe_remaining_policy_count"] += 1
                        continue
                    query = select_binary_output_match_query(
                        candidates=surviving_candidates,
                        probe_pool=remaining_probes,
                        query_policy_id=policy_id)
                    step["selector_program_probe_evaluations"] += query[
                        "program_probe_evaluations"]
                    if query["status"] == "query_selected":
                        step["selector_query_selected_policy_count"] += 1
                        query_available = True
                    elif query["status"] == "no_discriminating_query":
                        step[
                            "selector_no_discriminating_query_policy_count"] += 1
                    elif query["status"] == "candidate_unique":
                        step[
                            "selector_candidate_unique_policy_count"] += 1
                    else:
                        raise ValueError(
                            "query_policy_pilot_diagnosis_selector_status_invalid")
            if final_target_survived and len(surviving_programs) > 1:
                if query_available:
                    step[
                        "target_survived_with_multiple_hypotheses_and_query_available_task_count"
                    ] += 1
                elif remaining_probes:
                    step[
                        "target_survived_with_multiple_hypotheses_and_no_query_task_count"
                    ] += 1
                else:
                    step[
                        "target_survived_with_multiple_hypotheses_and_no_probe_task_count"
                    ] += 1
        if present and labels:
            counts["survival_eligible_task_count"] += 1
            if final_target_survived:
                counts["target_survived_feedback_task_count"] += 1
                final_programs = {_canonical(candidate["program"])
                    for candidate in inventory["candidates"]
                    if candidate["candidate_digest"] in prior_survivors}
                if len(final_programs) > 1:
                    counts["post_feedback_ambiguous_task_count"] += 1
        if labels and len({_canonical(candidate["program"])
                for candidate in inventory["candidates"]
                if candidate["candidate_digest"] in prior_survivors}) > 1:
            counts["post_feedback_multiple_hypotheses_task_count"] += 1
    semantic = {"schema_version":
            "sentientos.native_query_policy_pilot_coverage_diagnosis:v3",
        "task_count": len(rows), **counts,
        "feedback_step_counts": [{"step_index": step_index, **step}
            for step_index, step in sorted(per_step.items())],
        "survival_unobserved_task_count": len(rows)
            - counts["survival_eligible_task_count"],
        "target_programs_revealed": False,
        "answer_values_revealed": False,
        "authority": False}
    return {**semantic, "diagnosis_digest": _digest(semantic)}


def freeze_matched_query_policy_pilot_bundle(*, tasks: Sequence[Mapping[str, Any]],
        query_probe_pools: Mapping[str, Sequence[Mapping[str, Any]]],
        maximum_support_fit_candidates: int, max_feedback_labels: int,
        max_candidate_evaluations: int, protocol_digest: str,
        scorer_software_digest: str, signing_key_id: str,
        implementation_file_digests: Mapping[str, str] | None = None
        ) -> dict[str, Any]:
    """Commit a custodian-private matched cohort before query execution.

    Tasks include private target programs and therefore belong only in the
    sealed bundle. The corresponding learner inputs are obtained separately
    with :func:`verify_matched_query_policy_pilot_bundle`.
    """
    current_pins = current_query_policy_pilot_implementation_file_digests()
    if implementation_file_digests is None:
        implementation_file_digests = current_pins
    if (not isinstance(tasks, Sequence)
            or isinstance(tasks, (str, bytes, bytearray))
            or not 1 <= len(tasks) <= 256
            or not isinstance(query_probe_pools, Mapping)
            or any(not isinstance(value, str)
                or re.fullmatch(r"sha256:[0-9a-f]{64}", value) is None
                for value in (protocol_digest, scorer_software_digest))
            or not isinstance(signing_key_id, str)
            or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}",
                signing_key_id) is None
            or not isinstance(implementation_file_digests, Mapping)
            or not implementation_file_digests
            or dict(implementation_file_digests) != current_pins
            or scorer_software_digest
                != current_query_policy_pilot_scorer_digest()
            or any(not isinstance(path, str) or not path
                or path.startswith(("/", "\\"))
                or re.fullmatch(r"[A-Za-z]:.*", path)
                or not isinstance(digest, str)
                or re.fullmatch(r"sha256:[0-9a-f]{64}", digest) is None
                for path, digest in implementation_file_digests.items())):
        raise ValueError("query_policy_pilot_freeze_input_invalid")
    task_digests = [boolean_procedure_task_digest(task=task)
        for task in tasks]
    if (len(set(task_digests)) != len(task_digests)
            or set(query_probe_pools) != set(task_digests)):
        raise ValueError("query_policy_pilot_freeze_roster_invalid")
    task_inputs: set[str] = set()
    contexts: set[str] = set()
    task_ids: set[str] = set()
    for task, task_digest in zip(tasks, task_digests):
        if (not isinstance(task, Mapping)
                or not isinstance(task.get("task_id"), str)
                or not task["task_id"]
                or task["task_id"] in task_ids
                or not isinstance(task.get("recurrence_context_id"), str)
                or not task["recurrence_context_id"]
                or task["recurrence_context_id"] in contexts):
            raise ValueError("query_policy_pilot_freeze_task_identity_invalid")
        task_ids.add(task["task_id"])
        contexts.add(task["recurrence_context_id"])
        task_inputs.update(_digest(row["input"]) for row in task["probe_rows"])
        if boolean_procedure_task_digest(task=task) != task_digest:
            raise ValueError("query_policy_pilot_freeze_task_digest_invalid")
    all_query_inputs: set[str] = set()
    inventories = []
    for task, task_digest in zip(tasks, task_digests):
        query_rows = query_probe_pools[task_digest]
        inventory = build_matched_query_policy_inventory(task=task,
            query_probe_pool=query_rows,
            maximum_support_fit_candidates=maximum_support_fit_candidates,
            max_feedback_labels=max_feedback_labels,
            max_candidate_evaluations=max_candidate_evaluations)
        query_inputs = {_digest(row["input"]) for row in inventory[
            "query_probe_pool"]}
        if task_inputs.intersection(query_inputs) or all_query_inputs.intersection(
                query_inputs):
            raise ValueError("query_policy_pilot_freeze_global_input_overlap")
        all_query_inputs.update(query_inputs)
        inventories.append(inventory)
    inventories.sort(key=lambda row: row["task_digest"])
    sorted_task_digests = sorted(task_digests)
    freeze_semantic = {
        "schema_version": PILOT_FREEZE_SCHEMA,
        "protocol_digest": protocol_digest,
        "scorer_software_digest": scorer_software_digest,
        "signing_key_id": signing_key_id,
        "task_count": len(tasks),
        "task_roster_digest": _digest(sorted_task_digests),
        "inventory_set_digest": _digest(sorted(row["inventory_digest"]
            for row in inventories)),
        "implementation_file_digests": dict(sorted(
            implementation_file_digests.items())),
        "query_inputs_globally_disjoint_from_task_probes": True,
        "query_inputs_unique_across_tasks": True,
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    freeze = {**freeze_semantic, "freeze_digest": _digest(freeze_semantic)}
    return {"schema_version": PILOT_BUNDLE_SCHEMA, "freeze": freeze,
        "tasks": [dict(task) for task in tasks],
        "inventories": inventories}


def verify_matched_query_policy_pilot_bundle(*, bundle: Mapping[str, Any]
        ) -> dict[str, Any]:
    """Verify the sealed cohort and global query/score input separation."""
    if (not isinstance(bundle, Mapping)
            or set(bundle) != {"schema_version", "freeze", "tasks",
                "inventories"}
            or bundle.get("schema_version") != PILOT_BUNDLE_SCHEMA
            or not isinstance(bundle.get("freeze"), Mapping)
            or not isinstance(bundle.get("tasks"), list)
            or not isinstance(bundle.get("inventories"), list)):
        raise ValueError("query_policy_pilot_bundle_invalid")
    freeze = bundle["freeze"]
    semantic = {key: value for key, value in freeze.items()
        if key != "freeze_digest"}
    tasks = bundle["tasks"]
    inventories = bundle["inventories"]
    task_by_digest = {boolean_procedure_task_digest(task=task): task
        for task in tasks if isinstance(task, Mapping)}
    if (len(task_by_digest) != len(tasks)
            or set(task_by_digest) != {row.get("task_digest")
                for row in inventories if isinstance(row, Mapping)}
            or len(inventories) != len(tasks)
            or freeze.get("schema_version") != PILOT_FREEZE_SCHEMA
            or freeze.get("task_count") != len(tasks)
            or freeze.get("task_roster_digest")
                != _digest(sorted(task_by_digest))
            or freeze.get("inventory_set_digest") != _digest(sorted(
                row.get("inventory_digest") for row in inventories
                if isinstance(row, Mapping)))
            or freeze.get("query_inputs_globally_disjoint_from_task_probes") is not True
            or freeze.get("query_inputs_unique_across_tasks") is not True
            or freeze.get("answer_values_recorded") is not False
            or freeze.get("heldout_answers_accessed") is not False
            or freeze.get("authority") is not False
            or freeze.get("freeze_digest") != _digest(semantic)):
        raise ValueError("query_policy_pilot_bundle_freeze_invalid")
    if (freeze.get("implementation_file_digests")
            != current_query_policy_pilot_implementation_file_digests()
            or freeze.get("scorer_software_digest")
                != current_query_policy_pilot_scorer_digest()
            or any(not isinstance(freeze.get(field), str)
                or re.fullmatch(r"sha256:[0-9a-f]{64}",
                    freeze[field]) is None for field in (
                        "protocol_digest", "scorer_software_digest"))
            or not isinstance(freeze.get("signing_key_id"), str)
            or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}",
                freeze["signing_key_id"]) is None):
        raise ValueError("query_policy_pilot_bundle_implementation_binding_invalid")
    task_inputs: set[str] = set()
    query_inputs: set[str] = set()
    query_arm_eligible = 0
    for inventory in inventories:
        task = task_by_digest[inventory["task_digest"]]
        verified = verify_matched_query_policy_inventory(task=task,
            inventory=inventory)
        task_inputs.update(_digest(row["input"]) for row in task["probe_rows"])
        current_queries = {_digest(row["input"]) for row in inventory[
            "query_probe_pool"]}
        if query_inputs.intersection(current_queries):
            raise ValueError("query_policy_pilot_bundle_query_overlap")
        query_inputs.update(current_queries)
        query_arm_eligible += int(verified["query_arm_eligible"])
    if task_inputs.intersection(query_inputs):
        raise ValueError("query_policy_pilot_bundle_task_overlap")
    return {"schema_version":
            "sentientos.native_query_policy_pilot_bundle_verification:v1",
        "freeze_digest": freeze["freeze_digest"],
        "task_count": len(tasks),
        "query_arm_eligible_task_count": query_arm_eligible,
        "global_query_task_disjointness_verified": True,
        "answer_values_revealed": False,
        "authority": False}


def create_matched_query_policy_feedback_packet(*, task: Mapping[str, Any],
        inventory: Mapping[str, Any], freeze_digest: str,
        selected_query_policy_id: str,
        policy_selection_receipt_digest: str, query: Mapping[str, Any],
        sequence_index: int, protocol_digest: str,
        scorer_software_digest: str, signing_key_id: str,
        signer: Any, public_key: bytes,
        prior_feedback_packets: Sequence[Mapping[str, Any]] = ()) -> dict[str, Any]:
    """Use the existing signed-feedback protocol with a frozen dynamic pool.

    This is an Oracle-side adapter. It takes the task and private inventory
    from a custodian-sealed cohort, recomputes the existing empty-history
    policy selection, and delegates query replay, prior feedback verification,
    target-bit evaluation, and signing to the established baseline scorer.
    It does not add a query or feedback algorithm.
    """
    if (selected_query_policy_id not in QUERY_POLICY_IDS
            or not isinstance(freeze_digest, str)
            or re.fullmatch(r"sha256:[0-9a-f]{64}", freeze_digest) is None
            or not isinstance(protocol_digest, str)
            or re.fullmatch(r"sha256:[0-9a-f]{64}", protocol_digest) is None
            or not isinstance(scorer_software_digest, str)
            or re.fullmatch(r"sha256:[0-9a-f]{64}",
                scorer_software_digest) is None
            or not isinstance(signing_key_id, str)
            or not callable(signer)
            or not isinstance(public_key, bytes) or len(public_key) != 32
            or type(sequence_index) is not int or sequence_index < 0
            or not isinstance(prior_feedback_packets, Sequence)
            or isinstance(prior_feedback_packets, (str, bytes, bytearray))
            or len(prior_feedback_packets) != sequence_index):
        raise ValueError("query_policy_pilot_feedback_binding_invalid")
    verified = verify_matched_query_policy_inventory(task=task,
        inventory=inventory)
    if (not verified["query_arm_eligible"]
            or selected_query_policy_id not in verified["arm_inputs"]):
        raise ValueError("query_policy_pilot_feedback_arm_ineligible")
    arm = verified["arm_inputs"][selected_query_policy_id]
    try:
        selection, selection_inputs, inventory_verifier, outcome_verifier = (
            build_binary_policy_history_empty_history_selection(
                candidates=arm["candidates"],
                acquisition_probe_pool=arm["acquisition_probe_pool"],
                task=task, freeze_digest=freeze_digest,
                default_strategy_id=selected_query_policy_id))
        if (selection.get("selection_receipt_digest")
                != policy_selection_receipt_digest
                or selection.get("selected_strategy_id")
                    != selected_query_policy_id):
            raise ValueError("query_policy_pilot_feedback_selection_mismatch")
        return create_binary_policy_history_feedback_response(
            task=task, task_digest=inventory["task_digest"],
            task_family_id=inventory["task_family_id"],
            candidates=arm["candidates"],
            acquisition_probe_pool=arm["acquisition_probe_pool"],
            query=query, selected_query_policy_id=selected_query_policy_id,
            policy_selection_receipt_digest=policy_selection_receipt_digest,
            sequence_index=sequence_index, selection_receipt=selection,
            selection_inputs=selection_inputs,
            history_inventory_verifier=inventory_verifier,
            outcome_evidence_verifier=outcome_verifier,
            protocol_digest=protocol_digest,
            scorer_software_digest=scorer_software_digest,
            signing_key_id=signing_key_id, signer=signer,
            prior_feedback_packets=prior_feedback_packets,
            public_key=public_key)
    except BaselineScoreError as exc:
        raise ValueError("query_policy_pilot_feedback_replay_failed") from exc
