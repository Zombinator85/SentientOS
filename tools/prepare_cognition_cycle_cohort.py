"""Generate an answer-bearing private roster for a three-generation pilot.

The caller must persist the returned cohort only in the custodian's sealed
directory. This function returns the answer-free roster audit separately and
does not release inputs, create receipts, or run a learner.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import re
import secrets
from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

from tools.score_boolean_procedure_cycle_independent import (
    CYCLE_CONDITIONS,
    MAX_TARGET_TASKS_PER_GENERATION,
    MIN_TARGET_TASKS_PER_GENERATION,
    TEXT_CANDIDATE_GRAMMAR,
    TEXT_OPERATOR_PROFILE_DEPTHS,
    TEXT_OPERATOR_PROFILE_OPERATORS,
    TASK_SCHEMA_V2,
    BooleanProcedureScoreError,
    audit_text_candidate_minimum_depth,
    audit_sequence_candidate_minimum_depth,
    audit_boolean_procedure_cycle_roster,
    boolean_procedure_task_digest,
)
from tools.boolean_procedure_cycle_library import (
    CycleLibraryCandidateError,
    build_cycle_library_candidate_inventory,
    verify_cycle_library_candidate_inventory,
)
from tools import score_boolean_procedure_cycle_independent as cycle_scorer
from sentientos.experimental_procedural_skill import (
    build_sequence_map_text_operation,
)
from sentientos.experimental_procedural_skill_archive import (
    verify_experimental_procedure_archive,
)
from tools.search_boolean_procedure_cycle_candidates import (
    DEFAULT_STRATEGY_ORDER,
    SharedPrefixExecutionCache,
    SEQUENCE_SEARCH_GRAMMAR,
    _apply as _search_apply,
    _candidate_programs as _text_candidate_programs,
    _fits as _search_candidate_fits,
    _sequence_candidate_programs,
)


_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
TARGET_TASKS_PER_GENERATION = 2
SEQUENCE_BALANCED_TASKS_PER_GENERATION = 6
TEXT_COHORT_FAMILY = "text-procedure-v1"
SEQUENCE_COHORT_FAMILY = "sequence-procedure-typed-v1"
COHORT_FAMILIES = frozenset({TEXT_COHORT_FAMILY, SEQUENCE_COHORT_FAMILY})
_TASK_FAMILY = "typed-text-boolean-cycle-v2"
_SEED_TASKS_PER_DEPTH = 6
_SEED_DEPTHS = 3
_SEED_TASK_COUNT = _SEED_TASKS_PER_DEPTH * _SEED_DEPTHS
_SEED_ROSTER_SCHEMA = "sentientos.boolean_procedure_cycle_seed_roster:v1"
_PROFILE_SCHEDULED_SEED_ROSTER_SCHEMA = (
    "sentientos.boolean_procedure_cycle_seed_roster:v2")
_SEQUENCE_SEED_ROSTER_SCHEMA = (
    "sentientos.boolean_procedure_cycle_sequence_seed_roster:v1")
_MAX_SEQUENCE_PREFREEZE_CANDIDATES = (
    cycle_scorer.MAX_SEQUENCE_CANDIDATE_PROGRAMS)
_MAX_TEXT_HELDOUT_CANDIDATE_PROGRAMS = 100_000
_MAX_TEXT_HELDOUT_INPUTS = 16_384
_TEXT_HELDOUT_PROBE_COUNT = 8
TEXT_PROFILE_CONDITIONAL_MODULO3 = "conditional-modulo3"
TEXT_PROFILE_DOUBLE_CONDITIONAL_MODULO3 = "double-conditional-modulo3"
TEXT_PROFILE_DEPTHS = TEXT_OPERATOR_PROFILE_DEPTHS
_TEXT_PROFILE_OPERATORS = TEXT_OPERATOR_PROFILE_OPERATORS


def sequence_target_depth_schedule(*, target_tasks_per_generation: int
        ) -> list[list[int]]:
    """Return the canonical per-generation sequence target-depth roster."""
    if type(target_tasks_per_generation) is not int:
        raise BooleanProcedureScoreError(
            "boolean_cycle_sequence_task_count_invalid")
    if target_tasks_per_generation == TARGET_TASKS_PER_GENERATION:
        return [[depth] * target_tasks_per_generation for depth in (2, 3, 4)]
    if target_tasks_per_generation == SEQUENCE_BALANCED_TASKS_PER_GENERATION:
        balanced = [depth for depth in (2, 3, 4)
            for _ in range(SEQUENCE_BALANCED_TASKS_PER_GENERATION // 3)]
        return [list(balanced) for _ in range(3)]
    raise BooleanProcedureScoreError(
        "boolean_cycle_sequence_task_count_invalid")


def _token() -> str:
    return secrets.token_hex(8)


def _positive_compositions(total: int, parts: int) -> list[tuple[int, ...]]:
    """Enumerate positive integer partitions into a fixed number of gaps."""
    if parts == 1:
        return [(total,)] if total >= 1 else []
    patterns = []
    for first in range(1, total - parts + 2):
        patterns.extend((first, *rest) for rest in
            _positive_compositions(total - first, parts - 1))
    return patterns


def _spaced_text(tokens: Sequence[str], separators: Sequence[int]) -> str:
    if len(separators) != len(tokens) - 1:
        raise ValueError("boolean_cycle_separator_pattern_invalid")
    return "".join(token + " " * separators[index]
        for index, token in enumerate(tokens[:-1])) + tokens[-1]


def _select_discriminative_text_heldout_inputs(*,
        task: Mapping[str, Any]) -> list[str]:
    """Select balanced held-out inputs that partition visible-fit candidates.

    Candidate hypotheses come only from the acquisition vocabulary and the
    declared learner search grammar. Acquisition and qualification examples
    determine the surviving hypothesis set. The trusted task generator uses
    the private reference program only to balance the sealed evaluation labels;
    this function returns input strings and never releases their answers.
    """
    checked = cycle_scorer._validate_task(task)
    if checked["input_type"] != "text":
        raise BooleanProcedureScoreError(
            "boolean_cycle_text_holdout_input_invalid")
    acquisition = [row for row in checked["probe_rows"]
        if row["role"] == "acquisition"]
    visible = [row for row in checked["probe_rows"]
        if row["role"] in {"acquisition", "qualification"}]
    words = tuple(sorted({word for row in acquisition
        for word in row["input"].split()}))
    if not words:
        raise BooleanProcedureScoreError(
            "boolean_cycle_text_holdout_vocabulary_empty")
    examples = [{"input": row["input"],
        "expected_output": cycle_scorer._reference_answer(
            checked, row["input"])} for row in visible]

    candidates: list[tuple[str, list[dict[str, Any]]]] = []
    candidate_digests: set[str] = set()
    for _, program in _text_candidate_programs(words,
            DEFAULT_STRATEGY_ORDER):
        candidate_digest = _digest(program)
        if candidate_digest in candidate_digests:
            continue
        candidate_digests.add(candidate_digest)
        if len(candidate_digests) > _MAX_TEXT_HELDOUT_CANDIDATE_PROGRAMS:
            raise BooleanProcedureScoreError(
                "boolean_cycle_text_holdout_candidate_bound_exceeded")
        if _search_candidate_fits(program, examples,
                candidate_digest=candidate_digest):
            candidates.append((candidate_digest, program))
    if not candidates:
        raise BooleanProcedureScoreError(
            "boolean_cycle_text_holdout_candidate_set_empty")

    # Depth 1 needs subsets so the pool includes both marker-present and
    # marker-absent inputs. Composed tasks use full token permutations, keeping
    # every candidate input at the same character length.
    target_depth = len(checked["program"])
    if target_depth not in {1, 2, 3}:
        raise BooleanProcedureScoreError(
            "boolean_cycle_text_holdout_depth_unsupported")
    lengths = (range(1, len(words) + 1) if target_depth == 1
        else (len(words),))
    blocked_orders = {tuple(row["input"].split())
        for row in checked["probe_rows"]}
    pool: list[str] = []
    for length in lengths:
        for tokens in itertools.permutations(words, length):
            if tokens in blocked_orders:
                continue
            pool.append(" ".join(tokens))
            if len(pool) > _MAX_TEXT_HELDOUT_INPUTS:
                raise BooleanProcedureScoreError(
                    "boolean_cycle_text_holdout_input_bound_exceeded")
    if len(pool) < _TEXT_HELDOUT_PROBE_COUNT:
        raise BooleanProcedureScoreError(
            "boolean_cycle_text_holdout_pool_too_small")

    predictions_by_candidate: list[list[bool]] = [
        [] for _ in candidates]
    candidate_prefixes = [program[:-1] for _, program in candidates]
    candidate_final_operations = [program[-1] for _, program in candidates]
    candidate_prefix_digests = [
        tuple(_digest(operation) for operation in prefix)
        for prefix in candidate_prefixes]
    cache_capacity = max(1, sum(len(prefix)
        for prefix in candidate_prefixes))
    for input_value in pool:
        input_digest = _digest(input_value)
        prefix_cache = SharedPrefixExecutionCache(capacity=cache_capacity)
        for candidate_index, prefix in enumerate(candidate_prefixes):
            value = (prefix_cache.apply_with_digests(input_value, prefix,
                input_digest=input_digest,
                operation_digests=candidate_prefix_digests[candidate_index])
                if prefix else input_value)
            value = _search_apply(value,
                candidate_final_operations[candidate_index])
            if type(value) is not bool:
                raise BooleanProcedureScoreError(
                    "boolean_cycle_text_holdout_candidate_output_invalid")
            predictions_by_candidate[candidate_index].append(value)
    predictions = [tuple(outputs) for outputs in predictions_by_candidate]

    target_digest = _digest(checked["program"])
    target_index = next((index for index, (digest, _) in enumerate(candidates)
        if digest == target_digest), None)
    if target_index is None:
        raise BooleanProcedureScoreError(
            "boolean_cycle_text_holdout_target_not_in_candidate_set")
    target_outputs = predictions[target_index]
    if any(target_outputs[index]
            != cycle_scorer._reference_answer(checked, input_value)
            for index, input_value in enumerate(pool)):
        raise BooleanProcedureScoreError(
            "boolean_cycle_text_holdout_target_executor_mismatch")

    signatures = [tuple() for _ in candidates]
    selected: list[int] = []
    for target_output in (False, True):
        remaining = [index for index, output in enumerate(target_outputs)
            if output is target_output]
        if len(remaining) < _TEXT_HELDOUT_PROBE_COUNT // 2:
            raise BooleanProcedureScoreError(
                "boolean_cycle_text_holdout_target_class_too_small")
        for _ in range(_TEXT_HELDOUT_PROBE_COUNT // 2):
            best_index: int | None = None
            best_score: tuple[int, int] | None = None
            for pool_index in remaining:
                partitions = Counter(signature + (
                    prediction[pool_index],)
                    for signature, prediction in zip(signatures, predictions))
                score = (len(partitions),
                    -sum(size * size for size in partitions.values()))
                if best_score is None or score > best_score:
                    best_index, best_score = pool_index, score
            if best_index is None:
                raise BooleanProcedureScoreError(
                    "boolean_cycle_text_holdout_selection_failed")
            selected.append(best_index)
            remaining.remove(best_index)
            signatures = [signature + (prediction[best_index],)
                for signature, prediction in zip(signatures, predictions)]
    return [pool[index] for index in selected]


def _digest(value: Any) -> str:
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(canonical).hexdigest()


def bind_sequence_task_to_verified_procedure_archive(*,
        task: Mapping[str, Any], archive: Mapping[str, Any],
        eligible_source_skill_ids: Sequence[str]
        ) -> dict[str, Any]:
    """Bind map operations to an inspected qualified archive before freeze.

    The sealed task carries only the archive commitment and source skill
    digests. This function is for the trusted custodian side, which can inspect
    the archive; the independent scorer later checks the sealed binding without
    receiving private source receipts.
    """
    if not isinstance(task, Mapping) or not isinstance(archive, Mapping):
        raise BooleanProcedureScoreError("boolean_cycle_archive_binding_invalid")
    if (task.get("schema_version")
            != "sentientos.boolean_procedure_cycle_task:v1"
            or not isinstance(task.get("program"), list)):
        raise BooleanProcedureScoreError("boolean_cycle_task_schema_invalid")
    try:
        checked_archive = verify_experimental_procedure_archive(archive)
    except Exception as exc:
        raise BooleanProcedureScoreError(
            "boolean_cycle_source_archive_invalid") from exc
    procedures = {row["skill_id"]: row
        for row in checked_archive["procedures"]}
    if (not isinstance(eligible_source_skill_ids, Sequence)
            or isinstance(eligible_source_skill_ids, (str, bytes, bytearray))
            or any(not isinstance(item, str) for item in eligible_source_skill_ids)
            or list(eligible_source_skill_ids)
                != sorted(set(eligible_source_skill_ids))):
        raise BooleanProcedureScoreError(
            "boolean_cycle_source_allowlist_invalid")
    eligible_sources: dict[str, Mapping[str, Any]] = {}
    for skill_id in eligible_source_skill_ids:
        source = procedures.get(skill_id)
        if (source is None or source["input_type"] != "text"
                or source["output_type"] != "text"):
            raise BooleanProcedureScoreError(
                "boolean_cycle_source_skill_not_eligible")
        eligible_sources[skill_id] = source
    source_digests = {source["skill_digest"]
        for source in eligible_sources.values()}
    for operation in task.get("program", []):
        if not isinstance(operation, Mapping) or operation.get("op") != "sequence_map_text":
            continue
        source_id = operation.get("source_skill_id")
        if not isinstance(source_id, str):
            raise BooleanProcedureScoreError(
                "boolean_cycle_source_skill_not_allowlisted")
        source = eligible_sources.get(source_id)
        if source is None:
            raise BooleanProcedureScoreError(
                "boolean_cycle_source_skill_not_allowlisted")
        try:
            expected_operation = build_sequence_map_text_operation(source)
        except Exception as exc:
            raise BooleanProcedureScoreError(
                "boolean_cycle_source_skill_not_mappable") from exc
        if dict(operation) != expected_operation:
            raise BooleanProcedureScoreError(
                "boolean_cycle_source_operation_archive_mismatch")
    bound = dict(task)
    bound["schema_version"] = TASK_SCHEMA_V2
    bound["source_procedure_archive_digest"] = checked_archive["archive_digest"]
    bound["source_skill_digests"] = sorted(source_digests)
    boolean_procedure_task_digest(task=bound)
    return bound


def audit_sequence_task_prefreeze_identifiability(*,
        task: Mapping[str, Any],
        library_inventory: Mapping[str, Any] | None = None
        ) -> dict[str, Any]:
    """Check finite-grammar uniqueness over the complete sealed probe roster.

    This is a custodian-only audit: it temporarily evaluates acquisition,
    qualification, and held-out reference outcomes, then returns only counts
    and commitments. The learning runner must still receive only the normal
    acquisition release. The candidate set is exactly the finite sequence
    search grammar plus the separately verified library projection supplied by
    the custodian. Candidate enumeration is run once, without manufacturing an
    acquisition-release packet containing qualification or held-out labels.
    """
    checked = cycle_scorer._validate_task(task)
    if checked["input_type"] != "sequence_text":
        raise BooleanProcedureScoreError(
            "boolean_cycle_sequence_prefreeze_input_type_invalid")
    examples = [{"probe_id": row["probe_id"], "role": row["role"],
        "input": row["input"],
        "expected_output": cycle_scorer._reference_answer(checked, row["input"])}
        for row in checked["probe_rows"]]
    acquisition_examples = [row for row in examples
        if row["role"] == "acquisition"]
    visible_examples = [row for row in examples
        if row["role"] in {"acquisition", "qualification"}]
    library_candidates: Sequence[Mapping[str, Any]] = ()
    if library_inventory is not None:
        try:
            verified_inventory = verify_cycle_library_candidate_inventory(
                inventory=library_inventory,
                expected_archive_digest=checked[
                    "source_procedure_archive_digest"],
                input_type="text", output_type="text")
        except CycleLibraryCandidateError as exc:
            raise BooleanProcedureScoreError(
                "boolean_cycle_prefreeze_library_inventory_invalid") from exc
        library_candidates = verified_inventory["candidates"]
        if any(candidate["source_skill_digest"] not in checked[
                "source_skill_digests"] for candidate in library_candidates):
            raise BooleanProcedureScoreError(
                "boolean_cycle_prefreeze_library_allowlist_mismatch")
    words = tuple(sorted({word for row in acquisition_examples
        for item in row["input"] for word in item.split()}))
    fitting_digests: list[str] = []
    fitting_shapes: list[str] = []
    visible_fitting_depths: list[int] = []
    candidate_digests: set[str] = set()
    enumerated = 0
    status = "search_exhausted"
    target_digest = _digest(checked["program"])
    target_depth = cycle_scorer._recursive_program_cost(checked["program"])
    visible_target_match_count = 0
    for _, candidate_program in _sequence_candidate_programs(
            words=words, examples=acquisition_examples,
            strategy_order=("text_literal_predicate",
                "single_conditional_rewrite", "double_conditional_rewrite"),
            library_candidates=library_candidates):
        candidate_digest = _digest(candidate_program)
        if candidate_digest in candidate_digests:
            continue
        candidate_digests.add(candidate_digest)
        enumerated += 1
        if enumerated > _MAX_SEQUENCE_PREFREEZE_CANDIDATES:
            status = "candidate_count_bound_exceeded"
            break
        if _search_candidate_fits(candidate_program, examples,
                candidate_digest=candidate_digest):
            fitting_digests.append(candidate_digest)
            fitting_shapes.append(" ".join(
                operation["op"] + ("(" + "+".join(inner["op"]
                    for inner in operation["program"]) + ")"
                    if operation["op"] == "sequence_map_text" else "")
                for operation in candidate_program))
        if _search_candidate_fits(candidate_program, visible_examples,
                candidate_digest=candidate_digest):
            candidate_depth = cycle_scorer._recursive_program_cost(
                candidate_program)
            visible_fitting_depths.append(candidate_depth)
            visible_target_match_count += candidate_digest == target_digest
    target_matches = fitting_digests.count(target_digest)
    minimum_candidate_depth = (min(visible_fitting_depths)
        if visible_fitting_depths else None)
    semantic = {
        "schema_version":
            "sentientos.sequence_task_prefreeze_identifiability:v2",
        "task_digest": boolean_procedure_task_digest(task=checked),
        "candidate_grammar_id": SEQUENCE_SEARCH_GRAMMAR,
        "prefreeze_status": status,
        "full_roster_probe_count": len(examples),
        "acquisition_answer_count_evaluated": sum(
            row["role"] == "acquisition" for row in checked["probe_rows"]),
        "qualification_answer_count_evaluated": sum(
            row["role"] == "qualification" for row in checked["probe_rows"]),
        "heldout_answer_count_evaluated": sum(
            row["role"] == "heldout" for row in checked["probe_rows"]),
        "candidate_programs_enumerated": enumerated,
        "candidate_programs_evaluated": enumerated,
        "visible_probe_count": len(visible_examples),
        "visible_fitting_candidate_count": len(visible_fitting_depths),
        "minimum_candidate_depth": minimum_candidate_depth,
        "minimum_depth_fitting_candidate_count": sum(
            depth == minimum_candidate_depth for depth
                in visible_fitting_depths),
        "target_program_depth": target_depth,
        "target_program_is_minimum_depth_candidate": (
            status == "search_exhausted"
            and minimum_candidate_depth == target_depth
            and visible_target_match_count == 1),
        "minimum_candidate_depth_verified": (
            status == "search_exhausted" and minimum_candidate_depth is not None),
        "full_roster_fitting_candidate_count": len(fitting_digests),
        "full_roster_fitting_candidate_operation_shapes": sorted(
            fitting_shapes),
        "target_program_digest_match_count": target_matches,
        "target_program_is_unique_in_declared_grammar": (
            status == "search_exhausted" and len(fitting_digests) == 1
            and target_matches == 1),
        "answer_values_recorded": False,
        "heldout_answers_accessed": True,
        "authority": False,
    }
    return {**semantic, "audit_digest": _digest(semantic)}


def _sequence_probe_rows(*, generation: int, variant: int,
        source_map_operation: Mapping[str, Any] | None,
        marker: str, tag: str,
        terminal_operator: str | None = None
        ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    task_program: list[dict[str, Any]]
    if generation == 0:
        first, second = marker.split(" ", 1)
        predicate = ("text_contains_literal" if variant == 0
            else "text_starts_with_literal")
        task_program = [{"op": "sequence_join_whitespace"},
            {"op": predicate, "value": marker}]

        def positive(index: int, role: str) -> list[str]:
            lead = f"lead{tag}{role}{index}"
            tail = f"tail{tag}{role}{index}"
            return ([f"{lead} {first} {second} {tail}"]
                if predicate == "text_contains_literal" and index == 0
                else [f"{first} {second} {tail}"])

        def negative(index: int, role: str) -> list[str]:
            gap = f"gap{tag}{role}{index}"
            lead = f"lead{tag}{role}{index}"
            return ([f"{first} {gap} {second}" if index == 0
                else f"{second} {lead} {first}"]
                if predicate == "text_contains_literal" else
                [f"{lead} {first} {second}" if index == 0
                    else f"{first} {gap} {second}"])

        inputs = [("acquisition", positive(0, "a"), True),
            ("acquisition", positive(1, "a"), True),
            ("acquisition", negative(0, "a"), False),
            ("acquisition", negative(1, "a"), False),
            ("qualification", positive(0, "q"), True),
            ("qualification", negative(0, "q"), False),
            ("heldout", positive(1, "h"), True),
            ("heldout", negative(1, "h"), False)]
    else:
        if source_map_operation is None:
            raise BooleanProcedureScoreError(
                "boolean_cycle_sequence_source_program_missing")
        operation = dict(source_map_operation)
        balanced_terminal = terminal_operator is not None
        terminal_operator = terminal_operator or (
            "sequence_contains_literal" if variant == 0
            else "sequence_last_contains_literal")
        if terminal_operator not in {
                "sequence_contains_literal",
                "sequence_first_contains_literal",
                "sequence_last_contains_literal"}:
            raise BooleanProcedureScoreError(
                "boolean_cycle_sequence_terminal_operator_invalid")
        task_program = [operation, {"op": terminal_operator, "value": marker}]

        source_program = operation["program"]
        match_operation = (source_program[0]
            if source_program[-1].get("op") == "text_suffix"
            else source_program[-1])

        def match_element(index: int, role: str, separator: str = " ") -> str:
            if (len(source_program) == 2
                    and source_program[1].get("op")
                        == "text_replace_after_token"):
                first, second = source_program
                return (f"lead{tag}{role}{index} "
                    f"{first['preceding_token']}{separator}"
                    f"{first['target_token']} {second['target_token']}")
            return (f"lead{tag}{role}{index} {match_operation['preceding_token']}"
                f"{separator}{match_operation['target_token']}")

        def no_match_element(index: int, role: str, *,
                break_second_condition: bool) -> str:
            if (len(source_program) == 2
                    and source_program[-1].get("op") == "text_suffix"):
                source_op = source_program[0]
                return (f"lead{tag}{role}{index} {source_op['preceding_token']} "
                    f"{source_op['replacement']} gap{tag}{role}{index} "
                    f"{source_op['target_token']}")
            if (len(source_program) == 2
                    and source_program[1].get("op")
                        == "text_replace_after_token"):
                first, second = source_program
                gap = f"gap{tag}{role}{index}"
                if break_second_condition:
                    return (f"lead{tag}{role}{index} "
                        f"{first['preceding_token']} {first['target_token']} "
                        f"{gap} {second['target_token']}")
                return (f"lead{tag}{role}{index} "
                    f"{first['preceding_token']} {gap} "
                    f"{first['target_token']} {second['target_token']}")
            parts = [f"lead{tag}{role}{index}"]
            for operation_index, source_op in enumerate(source_program):
                if source_op.get("op") != "text_replace_after_token":
                    raise BooleanProcedureScoreError(
                        "boolean_cycle_sequence_source_shape_invalid")
                parts.extend([source_op["preceding_token"],
                    f"gap{tag}{role}{index}x{operation_index}",
                    source_op["target_token"]])
            return " ".join(parts)

        def sequence(*, role: str, row_index: int, matching_positions: set[int],
                spacing: str = " ") -> list[str]:
            return [match_element(row_index * 2 + position, role, spacing)
                if position in matching_positions else
                no_match_element(row_index * 2 + position, role,
                    break_second_condition=row_index % 2 == 1)
                for position in range(2)]

        if balanced_terminal:
            if terminal_operator == "sequence_first_contains_literal":
                positive_positions, second_positive_positions = {0}, {0}
                negative_positions = {1}
            elif terminal_operator == "sequence_last_contains_literal":
                positive_positions, second_positive_positions = {1}, {1}
                negative_positions = {0}
            else:
                positive_positions, second_positive_positions = {0}, {1}
                negative_positions = set()
            acquisition = [
                (sequence(role="a", row_index=0,
                    matching_positions=positive_positions), True),
                (sequence(role="a", row_index=1,
                    matching_positions=second_positive_positions,
                    spacing="  "), True),
                (sequence(role="a", row_index=2,
                    matching_positions=negative_positions), False),
                (sequence(role="a", row_index=3,
                    matching_positions=negative_positions), False),
            ]
            qualification = [
                (sequence(role="q", row_index=0,
                    matching_positions=second_positive_positions), True),
                (sequence(role="q", row_index=1,
                    matching_positions=negative_positions), False),
            ]
            heldout = [
                (sequence(role="h", row_index=0,
                    matching_positions=positive_positions, spacing="  "), True),
                (sequence(role="h", row_index=1,
                    matching_positions=negative_positions), False),
            ]
        elif variant == 0:
            acquisition = [
                (sequence(role="a", row_index=0, matching_positions={0}), True),
                (sequence(role="a", row_index=1, matching_positions={1},
                    spacing="  "), True),
                (sequence(role="a", row_index=2, matching_positions=set()), False),
                (sequence(role="a", row_index=3, matching_positions=set()), False),
            ]
            qualification = [
                (sequence(role="q", row_index=0, matching_positions={1}), True),
                (sequence(role="q", row_index=1, matching_positions=set()), False),
            ]
            heldout = [
                (sequence(role="h", row_index=0, matching_positions={0},
                    spacing="  "), True),
                (sequence(role="h", row_index=1, matching_positions=set()), False),
            ]
        else:
            acquisition = [
                (sequence(role="a", row_index=0, matching_positions={1}), True),
                (sequence(role="a", row_index=1, matching_positions={1},
                    spacing="  "), True),
                (sequence(role="a", row_index=2, matching_positions={0}), False),
                (sequence(role="a", row_index=3, matching_positions=set()), False),
            ]
            qualification = [
                (sequence(role="q", row_index=0, matching_positions={1}), True),
                (sequence(role="q", row_index=1, matching_positions={0}), False),
            ]
            heldout = [
                (sequence(role="h", row_index=0, matching_positions={1},
                    spacing="  "), True),
                (sequence(role="h", row_index=1, matching_positions={0}), False),
            ]
        inputs = [("acquisition", value, label)
            for value, label in acquisition]
        inputs.extend(("qualification", value, label)
            for value, label in qualification)
        inputs.extend(("heldout", value, label) for value, label in heldout)

    probe_rows = []
    for index, (role, value, _) in enumerate(inputs):
        probe_rows.append({"probe_id": f"p{index}-{tag}",
            "role": role, "input": value})
    return task_program, probe_rows


def prepare_sequence_cycle_cohort(*, cycle_design_digest: str,
        source_archive: Mapping[str, Any],
        target_tasks_per_generation: int = TARGET_TASKS_PER_GENERATION
        ) -> tuple[dict[str, Any], dict[str, Any]]:
    """Prepare a private matched three-generation sequence-composition roster.

    The caller must keep the returned answer-bearing cohort in custodian-only
    storage. Every task is bound to the same verified qualified source archive
    and must pass the finite prefreeze candidate-uniqueness audit before the
    cohort is returned.
    """
    if (not isinstance(cycle_design_digest, str)
            or _DIGEST.fullmatch(cycle_design_digest) is None):
        raise BooleanProcedureScoreError("boolean_cycle_design_digest_invalid")
    if (type(target_tasks_per_generation) is not int
            or target_tasks_per_generation not in {
            TARGET_TASKS_PER_GENERATION,
            SEQUENCE_BALANCED_TASKS_PER_GENERATION}):
        raise BooleanProcedureScoreError(
            "boolean_cycle_sequence_task_count_invalid")
    try:
        checked_archive = verify_experimental_procedure_archive(source_archive)
        library_inventory = build_cycle_library_candidate_inventory(
            archive=checked_archive,
            expected_archive_digest=checked_archive["archive_digest"],
            input_type="text", output_type="text")
    except Exception as exc:
        raise BooleanProcedureScoreError(
            "boolean_cycle_sequence_source_archive_invalid") from exc
    source_rows = library_inventory["candidates"]
    eligible_ids = [row["source_skill_id"] for row in source_rows]
    single_sources = [row for row in source_rows
        if len(row["candidate_program"]) == 1
        and row["candidate_program"][0].get("op") == "text_replace_after_token"
        and isinstance(row["candidate_program"][0].get("replacement"), str)
        and row["candidate_program"][0]["replacement"]
        and not any(char.isspace()
            for char in row["candidate_program"][0]["replacement"])]
    double_sources = [row for row in source_rows
        if len(row["candidate_program"]) == 2
        and row["candidate_program"][0].get("op") == "text_replace_after_token"
        and row["candidate_program"][1].get("op") in {
            "text_suffix", "text_replace_after_token"}
        and isinstance(row["candidate_program"][0].get("replacement"), str)
        and row["candidate_program"][0]["replacement"]
        and (row["candidate_program"][1].get("op")
            != "text_suffix" or (
                isinstance(row["candidate_program"][1].get("value"), str)
                and row["candidate_program"][1]["value"]))
        and (row["candidate_program"][1].get("op")
            != "text_replace_after_token" or (
                row["candidate_program"][0]["replacement"]
                    == row["candidate_program"][1]["preceding_token"]
                and
                isinstance(row["candidate_program"][1].get("replacement"), str)
                and row["candidate_program"][1]["replacement"]))
        and not any(char.isspace() for char in
            row["candidate_program"][0]["replacement"]
                + (row["candidate_program"][1].get("value", "")
                    if row["candidate_program"][1].get("op")
                        == "text_suffix" else
                    row["candidate_program"][1].get("replacement", "")))]
    if not single_sources or not double_sources:
        raise BooleanProcedureScoreError(
            "boolean_cycle_sequence_source_shapes_missing")

    balanced_source_choices: dict[int, list[tuple[Mapping[str, Any], str]]] = {}
    if target_tasks_per_generation == SEQUENCE_BALANCED_TASKS_PER_GENERATION:
        for depth, rows in ((3, single_sources), (4, double_sources)):
            unique_rows = {row["candidate_program_digest"]: row
                for row in rows}
            choices = [(row, "sequence_contains_literal")
                for row in unique_rows.values()]
            if len(choices) < 6:
                raise BooleanProcedureScoreError(
                    "boolean_cycle_sequence_balanced_source_choices_insufficient")
            balanced_source_choices[depth] = secrets.SystemRandom().sample(
                choices, 6)

    generations = []
    task_prefreeze_audits: list[dict[str, Any]] = []
    family_id = SEQUENCE_COHORT_FAMILY
    for generation_index in range(3):
        tasks = []
        depth_schedule = sequence_target_depth_schedule(
            target_tasks_per_generation=target_tasks_per_generation)[
                generation_index]
        if target_tasks_per_generation == SEQUENCE_BALANCED_TASKS_PER_GENERATION:
            secrets.SystemRandom().shuffle(depth_schedule)
        variants_by_depth: dict[int, int] = {}
        for task_index, target_depth in enumerate(depth_schedule):
            variant = variants_by_depth.get(target_depth, 0)
            variants_by_depth[target_depth] = variant + 1
            tag = secrets.token_hex(3)
            terminal_operator = None
            source_row: Mapping[str, Any] | None = None
            source_map_operation: Mapping[str, Any] | None = None
            task_depth_generation = target_depth - 2
            if target_depth == 2:
                marker = f"word{tag} signal"
            else:
                if target_tasks_per_generation == (
                        SEQUENCE_BALANCED_TASKS_PER_GENERATION):
                    choice_index = generation_index * 2 + variant
                    source_row, terminal_operator = (
                        balanced_source_choices[target_depth][choice_index])
                else:
                    source_row = (single_sources[variant % len(single_sources)]
                        if target_depth == 3 else
                        double_sources[variant % len(double_sources)])
                embedded = {
                    "op": "sequence_map_text",
                    "source_skill_id": source_row["source_skill_id"],
                    "source_skill_digest": source_row["source_skill_digest"],
                    "source_program_digest": source_row[
                        "candidate_program_digest"],
                    "program": source_row["candidate_program"],
                }
                source_map_operation = embedded
                conditional = source_row["candidate_program"][0]
                marker = conditional["replacement"]
                if target_depth == 4:
                    second_operation = source_row["candidate_program"][1]
                    marker = (marker + second_operation["value"]
                        if second_operation.get("op") == "text_suffix"
                        else second_operation["replacement"])
            program, probe_rows = _sequence_probe_rows(
                generation=task_depth_generation, variant=variant,
                source_map_operation=source_map_operation,
                marker=marker, tag=tag,
                terminal_operator=terminal_operator)
            task = {
                "schema_version": "sentientos.boolean_procedure_cycle_task:v1",
                "task_id": (f"sequence-g{generation_index}-d{target_depth}-"
                    f"t{task_index}-{tag}"),
                "task_family_id": family_id,
                "input_type": "sequence_text",
                "program": program,
                "recurrence_context_id": "ctx_" + secrets.token_hex(32),
                "recurrence_context_status": "stable",
                "custody_nonce": secrets.token_hex(32),
                "probe_rows": probe_rows,
            }
            task = bind_sequence_task_to_verified_procedure_archive(
                task=task, archive=checked_archive,
                eligible_source_skill_ids=eligible_ids)
            prefreeze = audit_sequence_task_prefreeze_identifiability(
                task=task, library_inventory=library_inventory)
            independent_depth = audit_sequence_candidate_minimum_depth(
                task=task, library_inventory=library_inventory)
            if (not prefreeze[
                    "target_program_is_unique_in_declared_grammar"]
                    or not prefreeze[
                        "target_program_is_minimum_depth_candidate"]
                    or not independent_depth[
                        "target_program_is_minimum_depth_candidate"]):
                raise BooleanProcedureScoreError(
                    "boolean_cycle_sequence_prefreeze_identifiability_failed:"
                    f"g{generation_index}-v{variant}-"
                    f"{prefreeze['prefreeze_status']}-"
                    f"{prefreeze['full_roster_fitting_candidate_count']}-"
                    f"{prefreeze['target_program_digest_match_count']}-"
                    f"{'|'.join(prefreeze['full_roster_fitting_candidate_operation_shapes'])}")
            task_prefreeze_audits.append({**prefreeze,
                "independent_minimum_depth_certificate": independent_depth})
            tasks.append(task)
        generations.append({"generation_index": generation_index,
            "generation_id": f"sequence-generation-{generation_index}",
            "tasks_by_condition": {
                condition: tasks for condition in CYCLE_CONDITIONS}})
    cohort = {
        "schema_version": "sentientos.boolean_procedure_cycle_roster:v2",
        "cohort_id": "sequence-cycle-" + secrets.token_hex(16),
        "cycle_design_digest": cycle_design_digest,
        "target_tasks_per_generation": target_tasks_per_generation,
        "conditions": list(CYCLE_CONDITIONS),
        "generations": generations,
    }
    sequence_depth_certificates = {
        item["task_digest"]: item["independent_minimum_depth_certificate"]
        for item in task_prefreeze_audits}
    roster_audit = audit_boolean_procedure_cycle_roster(cohort=cohort,
        sequence_minimum_depth_certificates=sequence_depth_certificates)
    if not all(row["minimum_candidate_depth_verified"]
            and row["candidate_grammar_id"] == SEQUENCE_SEARCH_GRAMMAR
            for row in roster_audit["generation_rows"]):
        raise BooleanProcedureScoreError(
            "boolean_cycle_sequence_roster_depth_audit_incomplete")
    semantic = {"schema_version":
            "sentientos.sequence_cycle_prefreeze_cohort_audit:v2",
        "cohort_id": cohort["cohort_id"],
        "cycle_design_digest": cycle_design_digest,
        "source_procedure_archive_digest": checked_archive["archive_digest"],
        "source_skill_count": len(source_rows),
        "task_prefreeze_audits": task_prefreeze_audits,
        "roster_audit": roster_audit,
        "private_answers_recorded": False,
        "authority": False}
    return cohort, {**semantic, "audit_digest": _digest(semantic)}


def audit_sequence_cycle_minimum_depth(*, cohort: Mapping[str, Any],
        source_archive: Mapping[str, Any]) -> dict[str, Any]:
    """Rebuild the independent sequence-depth certificates for a frozen roster.

    The returned audit contains only task and archive commitments plus
    answer-free depth certificates. Each certificate uses acquisition and
    qualification outcomes only; held-out labels are never evaluated.
    """
    try:
        first_task = cohort["generations"][0]["tasks_by_condition"][
            cohort["conditions"][0]][0]
        if first_task.get("task_family_id") != SEQUENCE_COHORT_FAMILY:
            raise BooleanProcedureScoreError(
                "boolean_cycle_sequence_depth_family_invalid")
        archive_digest = first_task["source_procedure_archive_digest"]
        inventory = build_cycle_library_candidate_inventory(
            archive=source_archive, expected_archive_digest=archive_digest,
            input_type="text", output_type="text")
        tasks_by_digest: dict[str, Mapping[str, Any]] = {}
        for generation in cohort["generations"]:
            tasks = generation["tasks_by_condition"][cohort["conditions"][0]]
            for task in tasks:
                task_digest = boolean_procedure_task_digest(task=task)
                tasks_by_digest[task_digest] = task
        task_certificates = []
        for task_digest, task in sorted(tasks_by_digest.items()):
            certificate = audit_sequence_candidate_minimum_depth(
                task=task, library_inventory=inventory)
            if not certificate["target_program_is_minimum_depth_candidate"]:
                raise BooleanProcedureScoreError(
                    "boolean_cycle_sequence_minimum_depth_not_verified")
            task_certificates.append({"task_digest": task_digest,
                "certificate": certificate})
        certificate_map = {row["task_digest"]: row["certificate"]
            for row in task_certificates}
        roster_audit = audit_boolean_procedure_cycle_roster(cohort=cohort,
            sequence_minimum_depth_certificates=certificate_map)
        if not all(row["minimum_candidate_depth_verified"]
                and row["candidate_grammar_id"] == SEQUENCE_SEARCH_GRAMMAR
                for row in roster_audit["generation_rows"]):
            raise BooleanProcedureScoreError(
                "boolean_cycle_sequence_roster_depth_audit_incomplete")
    except (KeyError, TypeError, ValueError) as exc:
        if isinstance(exc, BooleanProcedureScoreError):
            raise
        raise BooleanProcedureScoreError(
            "boolean_cycle_sequence_depth_audit_invalid") from exc
    semantic = {"schema_version":
            "sentientos.sequence_cycle_minimum_depth_audit:v1",
        "cohort_digest": _digest(cohort),
        "source_procedure_archive_digest": inventory[
            "procedure_archive_digest"],
        "candidate_inventory_digest": inventory["inventory_digest"],
        "task_certificates": task_certificates,
        "generation_depth_verified": True,
        "answer_values_recorded": False,
        "authority": False}
    return {**semantic, "audit_digest": _digest(semantic)}


def _task(*, generation: int, task_index: int,
        program_depth: int | None = None,
        operator_profile_id: str | None = None) -> dict[str, Any]:
    nonce = secrets.token_hex(32)
    task_suffix = f"g{generation}-t{task_index}-{nonce[:8]}"
    probes: list[dict[str, Any]] = []

    def add(role: str, label: str, value: str) -> None:
        probes.append({"probe_id": f"{label}-{task_suffix}",
            "role": role, "input": value})

    program_depth = generation + 1 if program_depth is None else program_depth
    if program_depth == 1:
        marker = "mark" + _token()
        program = [{"op": "text_contains_literal", "value": marker}]
        acquisition = (f"start {marker} end", f"clear {_token()}",
            marker)
        qualification = (f"qual {marker} {_token()}", f"qual {_token()}")
        heldout = (f"held {_token()} {marker}", f"held {_token()}",
            f"{marker} held {_token()}")
    elif program_depth == 2:
        preceding = "pre" + _token()
        # Keep the target in the actual learner grammar: it can delete the
        # conditional token, but it cannot propose an arbitrary replacement.
        target = "target" + _token() + "x"
        spacer = "decoy" + _token()
        program = [{"op": "text_replace_after_token",
                "preceding_token": preceding, "target_token": target,
                "replacement": ""},
            {"op": "text_length_parity", "parity": 1}]
        flags = (True, False, True, False, True, False, True, False)
        values = []
        separator_patterns = _positive_compositions(8, 3)
        secrets.SystemRandom().shuffle(separator_patterns)
        for index, matched in enumerate(flags):
            tokens = ([preceding, target, spacer, "tail"] if matched
                else [preceding, spacer, target, "tail"])
            values.append(_spaced_text(tokens, separator_patterns[index]))
        acquisition = tuple(values[:3])
        qualification = tuple(values[3:5])
        heldout = tuple(values[5:])
    elif program_depth == 3:
        preceding_a = "prea" + _token()
        target_a = "targeta" + _token()
        spacer_a = "decoya" + _token()
        preceding_b = "preb" + _token()
        target_b = "targetb" + _token()
        spacer_b = "decoyb" + _token()
        program = [
            {"op": "text_replace_after_token",
                "preceding_token": preceding_a, "target_token": target_a,
                "replacement": ""},
            {"op": "text_replace_after_token",
                "preceding_token": preceding_b, "target_token": target_b,
                "replacement": ""},
            {"op": "text_length_parity", "parity": 1},
        ]
        flag_pairs = ((False, False), (False, True), (True, False),
            (True, True), (False, False), (True, False), (False, True),
            (True, True))
        values = []
        separator_patterns = _positive_compositions(11, 6)
        secrets.SystemRandom().shuffle(separator_patterns)
        for index, (match_a, match_b) in enumerate(flag_pairs):
            tokens_a = ([preceding_a, target_a, spacer_a] if match_a
                else [preceding_a, spacer_a, target_a])
            tokens_b = ([preceding_b, target_b, spacer_b] if match_b
                else [preceding_b, spacer_b, target_b])
            tokens = [*tokens_a, *tokens_b, "tail"]
            values.append(_spaced_text(tokens, separator_patterns[index]))
        acquisition = tuple(values[:3])
        qualification = tuple(values[3:5])
        heldout = tuple(values[5:])
    else:
        raise ValueError("cognition_cycle_generation_index_invalid")

    if operator_profile_id is not None:
        expected_depth = TEXT_PROFILE_DEPTHS.get(operator_profile_id)
        if (expected_depth is None or expected_depth != program_depth
                or len(program) != expected_depth):
            raise ValueError("cognition_cycle_operator_profile_invalid")
        rewrite_targets = [operation["target_token"]
            for operation in program
            if operation["op"] == "text_replace_after_token"]
        if (not rewrite_targets
                or len(rewrite_targets) != expected_depth - 1):
            raise ValueError("cognition_cycle_operator_profile_invalid")
        residue = (len(acquisition[0]) - len(rewrite_targets[0])) % 3
        program[-1] = {"op": "text_length_modulo", "modulus": 3,
            "residue": residue}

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
    heldout_inputs = _select_discriminative_text_heldout_inputs(task=task)
    task["probe_rows"] = [row for row in task["probe_rows"]
        if row["role"] != "heldout"]
    task["probe_rows"].extend({"probe_id": f"h{index}-{task_suffix}",
        "role": "heldout", "input": input_value}
        for index, input_value in enumerate(heldout_inputs))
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
        target_tasks_per_generation: int = TARGET_TASKS_PER_GENERATION,
        target_depths_by_generation: Sequence[Any] | None = None,
        target_profile_ids_by_generation: Sequence[Any] | None = None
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
    if target_depths_by_generation is None:
        target_depths: list[Any] = [1, 2, 3]
    elif (not isinstance(target_depths_by_generation, (tuple, list))
            or len(target_depths_by_generation) != 3
            or not (
                all(type(depth) is int and depth in {1, 2, 3}
                    for depth in target_depths_by_generation)
                or all(isinstance(depths, (tuple, list))
                    and len(depths) == target_tasks_per_generation
                    and all(type(depth) is int and depth in {1, 2, 3}
                        for depth in depths)
                    for depths in target_depths_by_generation))):
        raise BooleanProcedureScoreError(
            "boolean_cycle_target_depth_schedule_invalid")
    else:
        target_depths = [list(depths) if isinstance(depths, (tuple, list))
            else depths for depths in target_depths_by_generation]
    if target_profile_ids_by_generation is not None:
        if target_depths_by_generation is not None:
            raise BooleanProcedureScoreError(
                "boolean_cycle_profile_depth_schedule_conflict")
        if (not isinstance(target_profile_ids_by_generation, (tuple, list))
                or len(target_profile_ids_by_generation) != 3
                or any(not isinstance(row, (tuple, list))
                    or len(row) != target_tasks_per_generation
                    or any(not isinstance(profile_id, str)
                        or profile_id not in TEXT_PROFILE_DEPTHS
                        for profile_id in row)
                    for row in target_profile_ids_by_generation)):
            raise BooleanProcedureScoreError(
                "boolean_cycle_target_profile_schedule_invalid")
        target_profile_ids = [list(row)
            for row in target_profile_ids_by_generation]
        target_depths = [[TEXT_PROFILE_DEPTHS[profile_id]
            for profile_id in row] for row in target_profile_ids]
    else:
        target_profile_ids = None

    generations = []
    for index in range(3):
        task_depths = (target_depths[index]
            if isinstance(target_depths[index], list)
            else [target_depths[index]] * target_tasks_per_generation)
        task_profiles = (target_profile_ids[index]
            if target_profile_ids is not None else
            [None] * target_tasks_per_generation)
        tasks = [_task(generation=index, task_index=task_index,
            program_depth=task_depths[task_index],
            operator_profile_id=task_profiles[task_index])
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
        "target_depths_by_generation": target_depths,
        "conditions": list(CYCLE_CONDITIONS),
        "generations": generations,
    }
    if target_profile_ids is not None:
        cohort["target_profile_ids_by_generation"] = target_profile_ids
    audit = audit_boolean_procedure_cycle_roster(cohort=cohort)
    if target_profile_ids is not None:
        for generation_index, generation in enumerate(generations):
            tasks = generation["tasks_by_condition"][CYCLE_CONDITIONS[0]]
            for task_index, task in enumerate(tasks):
                profile_id = target_profile_ids[generation_index][task_index]
                operator_names = tuple(operation.get("op")
                    for operation in task["program"])
                if operator_names != _TEXT_PROFILE_OPERATORS[profile_id]:
                    raise BooleanProcedureScoreError(
                        "boolean_cycle_generated_profile_mismatch")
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
    profile_schedule = cohort.get("target_profile_ids_by_generation")
    if profile_schedule is not None:
        if (not isinstance(profile_schedule, list) or len(profile_schedule) != 3
                or any(not isinstance(row, list) or len(row) != target_count
                    or any(not isinstance(profile_id, str)
                        or profile_id not in TEXT_PROFILE_DEPTHS
                        for profile_id in row)
                    for row in profile_schedule)):
            raise BooleanProcedureScoreError(
                "boolean_cycle_target_profile_schedule_invalid")
        depth_schedule = cohort.get("target_depths_by_generation")
        expected_depths = [[TEXT_PROFILE_DEPTHS[profile_id]
            for profile_id in row] for row in profile_schedule]
        if depth_schedule != expected_depths:
            raise BooleanProcedureScoreError(
                "boolean_cycle_roster_profile_depth_mismatch")
        for generation_index, generation in enumerate(
                cohort.get("generations", [])):
            tasks = generation["tasks_by_condition"][CYCLE_CONDITIONS[0]]
            for task_index, task in enumerate(tasks):
                if tuple(operation.get("op") for operation in task["program"])                         != _TEXT_PROFILE_OPERATORS[
                            profile_schedule[generation_index][task_index]]:
                    raise BooleanProcedureScoreError(
                        "boolean_cycle_roster_profile_mismatch")
    audit = audit_boolean_procedure_cycle_roster(cohort=cohort)
    if audit["unique_task_count"] != 3 * target_count:
        raise BooleanProcedureScoreError("boolean_cycle_task_count_mismatch")
    return audit


def prepare_cycle_seed_cohort(*, seed_design_digest: str,
        target_cohort: Mapping[str, Any] | None = None,
        operator_profile_ids_by_generation: Sequence[str | None] | None = None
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
    if target_cohort is not None:
        if operator_profile_ids_by_generation is not None:
            raise BooleanProcedureScoreError(
                "boolean_cycle_seed_profile_schedule_family_conflict")
        return _prepare_sequence_cycle_seed_cohort(
            seed_design_digest=seed_design_digest,
            target_cohort=target_cohort)
    if operator_profile_ids_by_generation is not None:
        if (not isinstance(operator_profile_ids_by_generation, Sequence)
                or isinstance(operator_profile_ids_by_generation,
                    (str, bytes))
                or len(operator_profile_ids_by_generation) != _SEED_DEPTHS
                or any(profile_id is not None
                    and (not isinstance(profile_id, str)
                        or TEXT_PROFILE_DEPTHS.get(profile_id) != index + 1)
                    for index, profile_id in enumerate(
                        operator_profile_ids_by_generation))):
            raise BooleanProcedureScoreError(
                "boolean_cycle_seed_profile_schedule_invalid")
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
                    task_index=task_index,
                    operator_profile_id=(
                        operator_profile_ids_by_generation[generation_index]
                        if operator_profile_ids_by_generation is not None
                        else None)),
            })
    cohort = {
        "schema_version": (_PROFILE_SCHEDULED_SEED_ROSTER_SCHEMA
            if operator_profile_ids_by_generation is not None
            else _SEED_ROSTER_SCHEMA),
        "seed_cohort_id": "cycle-seed-" + secrets.token_hex(16),
        "seed_design_digest": seed_design_digest,
        "task_family_id": _TASK_FAMILY,
        "strategy_order": list(DEFAULT_STRATEGY_ORDER),
        "tasks": entries,
    }
    if operator_profile_ids_by_generation is not None:
        cohort["operator_profile_ids_by_generation"] = list(
            operator_profile_ids_by_generation)
    audit = audit_cycle_seed_cohort(cohort=cohort)
    return cohort, audit


def _prepare_sequence_cycle_seed_cohort(*, seed_design_digest: str,
        target_cohort: Mapping[str, Any]
        ) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build two independent seed outcomes per strategy and target profile.

    Sequence-cycle generation zero has two typed query profiles that the
    no-library seed runner can solve. Later sequence profiles may require the
    retained procedure library, so their evidence must come from completed
    target generations rather than the no-library seed phase.
    """
    generations = target_cohort.get("generations")
    if (target_cohort.get("schema_version")
            != "sentientos.boolean_procedure_cycle_roster:v2"
            or not isinstance(generations, list) or len(generations) != 3
            or target_cohort.get("cohort_id", "").startswith("cycle-")):
        raise BooleanProcedureScoreError(
            "boolean_cycle_sequence_seed_target_cohort_invalid")
    target_tasks = generations[0].get("tasks_by_condition", {}).get(
        CYCLE_CONDITIONS[0])
    if not isinstance(target_tasks, list) or not target_tasks:
        raise BooleanProcedureScoreError(
            "boolean_cycle_sequence_seed_target_profiles_invalid")
    target_profiles: dict[str, tuple[int, list[dict[str, Any]]]] = {}
    for target in target_tasks:
        if (not isinstance(target, Mapping)
                or target.get("task_family_id") != SEQUENCE_COHORT_FAMILY
                or target.get("input_type") != "sequence_text"
                or not isinstance(target.get("program"), list)):
            raise BooleanProcedureScoreError(
                "boolean_cycle_sequence_seed_target_profiles_invalid")
        profile = cycle_task_profile_digest(task=target)
        operations = target["program"]
        if (cycle_scorer._recursive_program_cost(operations) != 2
                or len(operations) != 2
                or operations[0].get("op") != "sequence_join_whitespace"
                or operations[1].get("op") not in {
                    "text_contains_literal", "text_starts_with_literal"}):
            # Bootstrap strategy evidence is intentionally bound to the two
            # depth-two query profiles. A balanced target generation also
            # contains deeper tasks, which are acquired and scored normally
            # but do not define the initial seed profiles.
            continue
        variant = (0 if operations[1]["op"] == "text_contains_literal" else 1)
        if profile in target_profiles:
            raise BooleanProcedureScoreError(
                "boolean_cycle_sequence_seed_target_profiles_duplicate")
        target_profiles[profile] = (variant, operations)
    if len(target_profiles) != 2:
        raise BooleanProcedureScoreError(
            "boolean_cycle_sequence_seed_target_profile_count_invalid")

    entries: list[dict[str, Any]] = []
    for profile_index, (profile, (variant, operations)) in enumerate(
            sorted(target_profiles.items())):
        marker_prefix = f"seed{secrets.token_hex(4)}"
        for strategy_index, strategy in enumerate(DEFAULT_STRATEGY_ORDER):
            for replicate in range(2):
                tag = secrets.token_hex(8)
                marker = (f"{marker_prefix}{profile_index}"
                    f"{strategy_index}{replicate} signal")
                program, probes = _sequence_probe_rows(generation=0,
                    variant=variant, source_map_operation=None,
                    marker=marker, tag=tag)
                program[1] = {**operations[1], "value": marker}
                task = {
                    "schema_version": "sentientos.boolean_procedure_cycle_task:v1",
                    "task_id": f"sequence-seed-{tag}",
                    "task_family_id": SEQUENCE_COHORT_FAMILY,
                    "input_type": "sequence_text",
                    "program": program,
                    "recurrence_context_id": "ctx_" + secrets.token_hex(32),
                    "recurrence_context_status": "stable",
                    "custody_nonce": secrets.token_hex(32),
                    "probe_rows": probes,
                }
                if cycle_task_profile_digest(task=task) != profile:
                    raise BooleanProcedureScoreError(
                        "boolean_cycle_sequence_seed_profile_generation_invalid")
                entries.append({"seed_task_index": len(entries),
                    "generation_index": 0,
                    "strategy_priority_id": strategy, "task": task})
    cohort = {
        "schema_version": _SEQUENCE_SEED_ROSTER_SCHEMA,
        "seed_cohort_id": "cycle-seed-" + secrets.token_hex(16),
        "seed_design_digest": seed_design_digest,
        "task_family_id": SEQUENCE_COHORT_FAMILY,
        "strategy_order": list(DEFAULT_STRATEGY_ORDER),
        "tasks": entries,
    }
    audit = audit_cycle_seed_cohort(cohort=cohort)
    if audit["profile_strategy_counts"] != {
            profile: {strategy: 2 for strategy in DEFAULT_STRATEGY_ORDER}
            for profile in target_profiles}:
        raise BooleanProcedureScoreError(
            "boolean_cycle_sequence_seed_profile_balance_invalid")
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
        "composition_depth": cycle_scorer._recursive_program_cost(program),
    }
    return _digest(semantic)


def audit_cycle_seed_cohort(*, cohort: Mapping[str, Any]
        ) -> dict[str, Any]:
    """Return only task commitments and balance checks for a private seed roster."""
    if (isinstance(cohort, Mapping)
            and cohort.get("schema_version") == _SEQUENCE_SEED_ROSTER_SCHEMA):
        return _audit_sequence_cycle_seed_cohort(cohort=cohort)
    scheduled = (isinstance(cohort, Mapping)
        and cohort.get("schema_version")
            == _PROFILE_SCHEDULED_SEED_ROSTER_SCHEMA)
    expected_fields = {"schema_version", "seed_cohort_id",
        "seed_design_digest", "task_family_id", "strategy_order", "tasks"}
    if scheduled:
        expected_fields.add("operator_profile_ids_by_generation")
    if (not isinstance(cohort, Mapping) or set(cohort) != expected_fields
            or cohort.get("schema_version") not in {
                _SEED_ROSTER_SCHEMA, _PROFILE_SCHEDULED_SEED_ROSTER_SCHEMA}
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

    profile_schedule = cohort.get("operator_profile_ids_by_generation")
    if scheduled and (not isinstance(profile_schedule, list)
            or len(profile_schedule) != _SEED_DEPTHS
            or any(profile_id is not None
                and (not isinstance(profile_id, str)
                    or TEXT_PROFILE_DEPTHS.get(profile_id) != index + 1)
                for index, profile_id in enumerate(profile_schedule))):
        raise BooleanProcedureScoreError(
            "boolean_cycle_seed_profile_schedule_invalid")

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
        profile_id = (profile_schedule[entry["generation_index"]]
            if scheduled else None)
        default_operators = {
            0: ("text_contains_literal",),
            1: ("text_replace_after_token", "text_length_parity"),
            2: ("text_replace_after_token", "text_replace_after_token",
                "text_length_parity"),
        }[entry["generation_index"]]
        expected_operators = (_TEXT_PROFILE_OPERATORS[profile_id]
            if profile_id is not None else default_operators)
        if scheduled and tuple(operation.get("op")
                for operation in task["program"]) != expected_operators:
            raise BooleanProcedureScoreError(
                "boolean_cycle_seed_profile_schedule_mismatch")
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
        "schema_version": (
            "sentientos.boolean_procedure_cycle_seed_roster_audit:v2"
            if scheduled else
            "sentientos.boolean_procedure_cycle_seed_roster_audit:v1"),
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
    if scheduled:
        semantic["operator_profile_ids_by_generation"] = profile_schedule
    return {**semantic, "audit_digest": _digest(semantic)}


def _audit_sequence_cycle_seed_cohort(*, cohort: Mapping[str, Any]
        ) -> dict[str, Any]:
    expected_fields = {"schema_version", "seed_cohort_id",
        "seed_design_digest", "task_family_id", "strategy_order", "tasks"}
    if (set(cohort) != expected_fields
            or not isinstance(cohort.get("seed_cohort_id"), str)
            or re.fullmatch(r"cycle-seed-[0-9a-f]{32}",
                cohort["seed_cohort_id"]) is None
            or not isinstance(cohort.get("seed_design_digest"), str)
            or _DIGEST.fullmatch(cohort["seed_design_digest"]) is None
            or cohort.get("task_family_id") != SEQUENCE_COHORT_FAMILY
            or cohort.get("strategy_order") != list(DEFAULT_STRATEGY_ORDER)
            or not isinstance(cohort.get("tasks"), list)
            or len(cohort["tasks"]) != 12):
        raise BooleanProcedureScoreError(
            "boolean_cycle_sequence_seed_roster_invalid")
    seen_contexts: set[str] = set()
    seen_inputs: set[str] = set()
    profile_counts: dict[str, dict[str, int]] = {}
    priority_counts = {strategy: 0 for strategy in DEFAULT_STRATEGY_ORDER}
    task_digests: list[str] = []
    for expected_index, entry in enumerate(cohort["tasks"]):
        if (not isinstance(entry, Mapping)
                or set(entry) != {"seed_task_index", "generation_index",
                    "strategy_priority_id", "task"}
                or entry.get("seed_task_index") != expected_index
                or type(entry.get("generation_index")) is not int
                or entry["generation_index"] != 0
                or entry.get("strategy_priority_id") not in DEFAULT_STRATEGY_ORDER
                or not isinstance(entry.get("task"), Mapping)):
            raise BooleanProcedureScoreError(
                "boolean_cycle_sequence_seed_task_invalid")
        task = entry["task"]
        if (task.get("task_family_id") != SEQUENCE_COHORT_FAMILY
                or task.get("input_type") != "sequence_text"
                or task.get("recurrence_context_status") != "stable"
                or not isinstance(task.get("recurrence_context_id"), str)
                or not isinstance(task.get("custody_nonce"), str)
                or not isinstance(task.get("program"), list)
                or len(task["program"]) != 2
                or task["program"][0].get("op") != "sequence_join_whitespace"
                or task["program"][1].get("op") not in {
                    "text_contains_literal", "text_starts_with_literal"}):
            raise BooleanProcedureScoreError(
                "boolean_cycle_sequence_seed_task_scope_invalid")
        digest = boolean_procedure_task_digest(task=task)
        profile = cycle_task_profile_digest(task=task)
        context = task["recurrence_context_id"]
        if (context in seen_contexts
                or not isinstance(task.get("probe_rows"), list)):
            raise BooleanProcedureScoreError(
                "boolean_cycle_sequence_seed_task_reused")
        seen_contexts.add(context)
        for row in task["probe_rows"]:
            if not isinstance(row, Mapping) or "input" not in row:
                raise BooleanProcedureScoreError(
                    "boolean_cycle_sequence_seed_probe_invalid")
            input_digest = _digest({"input_type": task["input_type"],
                "input": row["input"]})
            if input_digest in seen_inputs:
                raise BooleanProcedureScoreError(
                    "boolean_cycle_sequence_seed_cross_task_input_overlap")
            seen_inputs.add(input_digest)
        strategy = entry["strategy_priority_id"]
        profile_counts.setdefault(profile, {key: 0
            for key in DEFAULT_STRATEGY_ORDER})[strategy] += 1
        priority_counts[strategy] += 1
        task_digests.append(digest)
    if (len(profile_counts) != 2
            or any(count != 2 for counts in profile_counts.values()
                for count in counts.values())
            or any(count != 4 for count in priority_counts.values())):
        raise BooleanProcedureScoreError(
            "boolean_cycle_sequence_seed_profile_balance_invalid")
    semantic = {
        "schema_version": "sentientos.boolean_procedure_cycle_sequence_seed_roster_audit:v1",
        "seed_cohort_id": cohort["seed_cohort_id"],
        "seed_design_digest": cohort["seed_design_digest"],
        "task_family_id": SEQUENCE_COHORT_FAMILY,
        "task_count": len(cohort["tasks"]),
        "task_digests": task_digests,
        "strategy_priority_counts": priority_counts,
        "profile_strategy_counts": profile_counts,
        "unique_recurrence_context_count": len(seen_contexts),
        "cross_task_input_overlap_count": 0,
        "answer_values_recorded": False,
        "reference_answers_evaluated": False,
        "authority": False,
    }
    return {**semantic, "audit_digest": _digest(semantic)}
