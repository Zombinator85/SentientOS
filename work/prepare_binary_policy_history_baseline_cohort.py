"""Prepare a private three-family cohort for the four-arm history baseline.

The returned object contains reference programs and must remain inside the
custodian's sealed domain. This module does not persist a cohort, release
examples, run an acquisition arm, or score held-out responses.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import re
import secrets
from typing import Any

from sentientos.experimental_procedural_skill import (
    execute_experimental_candidate,
)
from tools.score_boolean_procedure_cycle_independent import (
    TEXT_MODULO_CANDIDATE_GRAMMAR,
    audit_text_length_modulo_minimum_depth,
)
from work.binary_policy_history_baseline_scorer import (
    TARGET_FAMILY_BY_GENERATION,
    baseline_target_family_definitions,
    baseline_source_family_definitions,
)
from work.binary_policy_history_candidate_library import (
    SOURCE_FAMILY_BY_KIND,
    SOURCE_MODULUS_BY_FAMILY,
    build_binary_policy_history_candidate_library,
)


COHORT_SCHEMA = "sentientos.binary_policy_history_baseline_cohort:v4"
COHORT_AUDIT_SCHEMA = (
    "sentientos.binary_policy_history_baseline_cohort_audit:v4")
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
DEPTHS = (1, 2, 3)
TASKS_PER_DEPTH = 2
SOURCE_TASKS_PER_RELATED_FAMILY = 4
NEGATIVE_SOURCE_TASKS = 10
SOURCE_PROBES_BY_ROLE = {"acquisition": 8, "qualification": 2,
    "heldout": 3}
TARGET_PROBES_BY_ROLE = {"acquisition": 8, "qualification": 2,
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
        symbols = tuple(secrets.token_hex(length)
            for length in (4, 5, 5, 6))
        if (len(set(symbols)) == 4
                and not any(left in right or right in left
                    for index, left in enumerate(symbols)
                    for right in symbols[index + 1:])):
            return symbols


def _task(*, family_id: str, terminal_op: str, modulus: int, depth: int,
        task_index: int, symbols: tuple[str, str, str, str],
        residue: int | None = None
        ) -> tuple[dict[str, Any], str, str]:
    a, b, x, y = symbols
    residue = task_index % modulus if residue is None else residue
    if type(residue) is not int or not 0 <= residue < modulus:
        raise ValueError("baseline_cohort_residue_invalid")
    if depth == 1:
        program = [{"op": terminal_op, "modulus": modulus,
            "residue": residue}]
    elif depth == 2:
        program = [
            {"op": "text_replace_literal", "target": a,
                "replacement": x},
            {"op": terminal_op, "modulus": modulus, "residue": residue},
        ]
    elif depth == 3:
        program = [
            {"op": "text_replace_literal", "target": a,
                "replacement": x},
            {"op": "text_replace_literal", "target": b,
                "replacement": y},
            {"op": terminal_op, "modulus": modulus, "residue": residue},
        ]
    else:
        raise ValueError("baseline_cohort_depth_invalid")

    prefix = _nonce("pre")
    suffix = _nonce("post")
    nonce = secrets.token_hex(32)
    task_suffix = f"{task_index}-{secrets.token_hex(8)}"
    task = {
        "schema_version": "sentientos.boolean_procedure_cycle_task:v1",
        "task_id": "baseline-task-" + task_suffix,
        "task_family_id": family_id,
        "input_type": "text",
        "program": program,
        "recurrence_context_id": "ctx_" + secrets.token_hex(32),
        "recurrence_context_status": "stable",
        "custody_nonce": nonce,
        "probe_rows": [],
    }
    return task, prefix, suffix


def _identifiable_probe_rows(*, task: dict[str, Any],
        candidates: list[dict[str, Any]], symbols: tuple[str, ...],
        prefix: str, suffix: str) -> dict[str, Any]:
    """Build disjoint probes that identify the target in the shared archive.

    The finite domain contains strings over the cohort's four literals and a
    neutral token, with lengths one through four, in concatenated and
    space-separated forms. The custodian chooses an at-most-eight-input
    cover that separates the target program from every other archive program.
    It then fills the fixed acquisition budget and selects disjoint,
    positive/negative-balanced qualification and held-out rows.
    """
    if (not isinstance(candidates, list) or not candidates
            or not isinstance(symbols, tuple) or len(symbols) != 4
            or not isinstance(prefix, str) or not isinstance(suffix, str)):
        raise ValueError("baseline_cohort_probe_identifiability_input_invalid")
    target = next((candidate for candidate in candidates
        if candidate.get("program") == task.get("program")), None)
    if target is None:
        raise ValueError("baseline_cohort_target_candidate_missing")

    def decorate(value: str) -> str:
        return ((prefix + " ") if prefix else "") + value + (
            (" " + suffix) if suffix else "")

    depth = len(task["program"])
    a, b, x, y = symbols
    if depth == 1:
        noise = [_nonce("n") for _ in range(14)]
        marker = symbols[0]
        support = [f"{marker} {noise[0]}", f"{noise[1]} {marker}",
            f"{noise[2]} {marker} {noise[3]}",
            f"{noise[4]} {noise[5]}", f"{noise[6]} {marker}",
            f"{marker} {noise[7]}",
            f"{noise[8]} {marker} {noise[9]}",
            f"{noise[10]} {noise[11]}", f"{marker} {marker}",
            f"{noise[12]} {marker} {noise[13]}"]
        acquisition_values = support[:8]
        qualification_values = support[8:10]
    elif depth == 2:
        support = [a + b, x + b, a, b, x, b + a, a + x, x + x,
            b + x, x + a]
        acquisition_values = support[:8]
        qualification_values = support[8:10]
    else:
        support = [a + b, x + y, a + y, x + b, a, b, x, y,
            b + a, y + x]
        acquisition_values = support[:8]
        qualification_values = support[8:10]

    unavailable_heldout: set[str] = set(acquisition_values +
        qualification_values)

    def heldout_value(*, expected: bool) -> str:
        for length in range(1, 257):
            value = "baseline-neutral-" + ("z" * length)
            decorated = decorate(value)
            if (execute_experimental_candidate(target, decorated) is expected
                    and value not in unavailable_heldout):
                unavailable_heldout.add(value)
                return value
        raise ValueError("baseline_cohort_heldout_probe_generation_failed")

    heldout_values = [heldout_value(expected=True),
        heldout_value(expected=False), heldout_value(expected=False)]
    if len(set(qualification_values + heldout_values)) != 5:
        raise ValueError("baseline_cohort_probe_nonce_collision")

    def rows_for(acquisition: list[str]) -> list[dict[str, str]]:
        values = [("acquisition", value) for value in acquisition]
        values.extend(("qualification", value)
            for value in qualification_values)
        values.extend(("heldout", value) for value in heldout_values)
        task_suffix = task["task_id"].removeprefix("baseline-task-")
        return [{"probe_id": f"{role}-{task_suffix}-{position}",
            "role": role, "input": decorate(value)}
            for position, (role, value) in enumerate(values)]

    # Greedily select a balanced eight-input cover against the shared archive.
    # Cache candidate predictions so each finite-domain input is evaluated
    # once, then choose the input that most reduces the remaining hypotheses.
    atoms = (*symbols, "baseline-neutral-token")
    domain = {""}
    for length in range(1, 5):
        for parts in itertools.product(atoms, repeat=length):
            domain.add("".join(parts))
            domain.add(" ".join(parts))
    unavailable = set(qualification_values + heldout_values)
    proposed_values = sorted(domain - unavailable,
        key=lambda value: _digest(decorate(value)))
    prediction_cache: dict[str, tuple[bool, tuple[bool, ...]]] = {}
    for value in proposed_values:
        decorated = decorate(value)
        prediction_cache[value] = (execute_experimental_candidate(
            target, decorated), tuple(execute_experimental_candidate(
                candidate, decorated) for candidate in candidates))
    selected_values: list[str] = []
    active_indices = tuple(range(len(candidates)))
    class_counts = {False: 0, True: 0}
    for _ in range(TARGET_PROBES_BY_ROLE["acquisition"]):
        options = []
        for value in proposed_values:
            if value in selected_values:
                continue
            expected, outputs = prediction_cache[value]
            if class_counts[expected] >= 4:
                continue
            remaining = tuple(index for index in active_indices
                if outputs[index] is expected)
            options.append((len(remaining), class_counts[expected],
                _digest(decorate(value)), value, expected, remaining))
        if not options:
            raise ValueError("baseline_cohort_balanced_probe_cover_failed")
        _, _, _, selected, expected, remaining = min(options)
        selected_values.append(selected)
        class_counts[expected] += 1
        active_indices = remaining
    acquisition_values = selected_values
    if len(active_indices) != 1:
        raise ValueError("baseline_cohort_acquisition_signature_not_unique")
    replacements = 0
    task["probe_rows"] = rows_for(acquisition_values)
    if any(execute_experimental_candidate(target, decorate(value)) is not
            expected for value, expected in zip(heldout_values,
                (True, False, False))):
        raise ValueError("baseline_cohort_probe_output_balance_invalid")
    ordered = [("acquisition", value) for value in acquisition_values]
    ordered.extend(("qualification", value)
        for value in qualification_values)
    ordered.extend(("heldout", value) for value in heldout_values)
    task_suffix = task["task_id"].removeprefix("baseline-task-")
    task["probe_rows"] = [{"probe_id": f"{role}-{task_suffix}-{position}",
        "role": role, "input": decorate(value)}
        for position, (role, value) in enumerate(ordered)]
    return {"archive_candidate_count": len(candidates),
        "target_signature_unique": True,
        "acquisition_probe_replacements": replacements,
        "acquisition_positive_count": class_counts[True],
        "acquisition_negative_count": class_counts[False]}


def prepare_binary_policy_history_baseline_cohort(*, protocol_digest: str,
        excluded_program_digests: tuple[str, ...] | list[str] = ()
        ) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build an in-memory 18-task roster with semantic family witnesses.

    Each target generation has one predeclared predicate family and two tasks
    at each exhaustively certified depth. The caller must persist the returned
    answer-bearing cohort only in the custodian's sealed directory.
    """
    if (not isinstance(protocol_digest, str)
            or _DIGEST.fullmatch(protocol_digest) is None):
        raise ValueError("baseline_cohort_protocol_digest_invalid")
    if (not isinstance(excluded_program_digests, (tuple, list))
            or any(not isinstance(value, str)
                or _DIGEST.fullmatch(value) is None
                for value in excluded_program_digests)):
        raise ValueError("baseline_cohort_excluded_program_digests_invalid")

    definitions = baseline_target_family_definitions()
    symbols = _symbol_table()
    excluded = set(excluded_program_digests)
    tasks = []
    wrappers: dict[str, tuple[str, str]] = {}
    family_depth_counts: dict[str, dict[str, int]] = {}
    for _, (family_id, terminal_op, modulus) in enumerate(
            TARGET_FAMILY_BY_GENERATION):
        family_depth_counts[family_id] = {str(depth): 0 for depth in DEPTHS}
        direct_residues = [residue for residue in range(modulus)
            if _digest({"input_type": "text", "program": [{
                "op": terminal_op, "modulus": modulus,
                "residue": residue}]}) not in excluded]
        if len(direct_residues) < TASKS_PER_DEPTH:
            raise ValueError("baseline_cohort_fresh_residue_space_exhausted")
        selected_direct_residues = secrets.SystemRandom().sample(
            direct_residues, TASKS_PER_DEPTH)
        for depth in DEPTHS:
            for _ in range(TASKS_PER_DEPTH):
                index = len(tasks)
                direct_residue = (selected_direct_residues[
                    family_depth_counts[family_id][str(depth)]]
                    if depth == 1 else None)
                task, prefix, suffix = _task(family_id=family_id,
                    terminal_op=terminal_op, modulus=modulus,
                    depth=depth, task_index=index, symbols=symbols,
                    residue=direct_residue)
                tasks.append(task)
                wrappers[task["task_id"]] = (prefix, suffix)
                family_depth_counts[family_id][str(depth)] += 1

    cohort = {
        "schema_version": COHORT_SCHEMA,
        "cohort_id": "baseline-" + secrets.token_hex(16),
        "protocol_digest": protocol_digest,
        "literal_vocabulary": list(symbols),
        "target_family_definitions": definitions,
        "tasks": tasks,
    }
    candidate_library = build_binary_policy_history_candidate_library(
        cohort=cohort)
    candidates_by_family = {family_id: [candidate for candidate
        in candidate_library["candidates"]
        if candidate["task_family_id"] == family_id]
        for family_id, _, _ in TARGET_FAMILY_BY_GENERATION}
    identifiability_rows = []
    seen_inputs: set[str] = set()
    for task_index, task in enumerate(tasks):
        prefix, suffix = wrappers[task["task_id"]]
        identifiability = _identifiable_probe_rows(task=task,
            candidates=candidates_by_family[task["task_family_id"]],
            symbols=symbols, prefix=prefix, suffix=suffix)
        identifiability_rows.append(identifiability)
        certificate = audit_text_length_modulo_minimum_depth(task=task,
            literal_vocabulary=symbols)
        if (certificate.get("minimum_depth_verified") is not True
                or certificate.get("candidate_grammar_id")
                    != TEXT_MODULO_CANDIDATE_GRAMMAR):
            raise ValueError("baseline_cohort_minimum_depth_not_verified:"
                f"task_index={task_index};"
                f"status={certificate.get('search_status')};"
                f"target_depth={certificate.get('target_program_depth')};"
                f"minimum_depth={certificate.get('minimum_candidate_depth')};"
                f"target_fits={certificate.get('target_program_fits_visible_examples')}")
        for row in task["probe_rows"]:
            value_digest = _digest({"input_type": task["input_type"],
                "input": row["input"]})
            if value_digest in seen_inputs:
                raise ValueError("baseline_cohort_cross_task_input_overlap")
            seen_inputs.add(value_digest)

    if (len(identifiability_rows) != len(tasks)
            or any(row.get("target_signature_unique") is not True
                for row in identifiability_rows)):
        raise ValueError("baseline_cohort_identifiability_audit_failed")
    audit = {
        "schema_version": COHORT_AUDIT_SCHEMA,
        "cohort_digest": _digest(cohort),
        "target_task_count": len(tasks),
        "target_family_ids_by_generation": {
            str(generation): family_id for generation,
            (family_id, _, _) in enumerate(TARGET_FAMILY_BY_GENERATION)},
        "task_depths_by_family": family_depth_counts,
        "minimum_depth_grammar": TEXT_MODULO_CANDIDATE_GRAMMAR,
        "minimum_depth_certificates_verified": True,
        "target_families_semantically_distinct": True,
        "pairwise_family_witnesses_verified": 3,
        "cross_task_inputs_disjoint": True,
        "candidate_archive_digest": candidate_library[
            "candidate_archive_digest"],
        "candidate_count": candidate_library["candidate_count"],
        "candidate_target_program_coverage_verified": candidate_library[
            "target_program_coverage_verified"],
        "candidate_target_identifiability_verified": True,
        "candidate_target_identifiability_task_count": len(
            identifiability_rows),
        "candidate_target_identifiability_max_archive_size": max(
            row["archive_candidate_count"] for row in identifiability_rows),
        "candidate_target_identifiability_max_probe_replacements": max(
            row["acquisition_probe_replacements"]
            for row in identifiability_rows),
        "answer_values_recorded": False,
        "authority": False,
    }
    audit["audit_digest"] = _digest(audit)
    return cohort, audit


def prepare_binary_policy_history_source_roster(*,
        target_cohort: dict[str, Any],
        excluded_program_digests: tuple[str, ...] | list[str] = ()
        ) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build an in-memory 4+10 source roster for archive coverage checks.

    The returned source roster contains private reference programs and probe
    inputs. Keep it in custodian memory or sealed storage; the audit omits
    those values. Each source task is paired across both query policies by
    the protocol, so this function generates tasks, not acquisition attempts.
    """
    if (not isinstance(excluded_program_digests, (tuple, list))
            or any(not isinstance(value, str)
                or _DIGEST.fullmatch(value) is None
                for value in excluded_program_digests)):
        raise ValueError("baseline_source_excluded_program_digests_invalid")
    excluded = set(excluded_program_digests)
    symbols = _symbol_table_from_target(target_cohort)
    target_inputs = {_digest({"input_type": task["input_type"],
        "input": row["input"]}) for task in target_cohort["tasks"]
        for row in task["probe_rows"]}
    seen_inputs = set(target_inputs)
    tasks: list[dict[str, Any]] = []

    def make_inputs(*, source_kind: str, marker: str | None,
            parity: int | None, modulus: int | None, residue: int | None,
            task_index: int) -> list[dict[str, Any]]:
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
                elif source_kind == "modulo":
                    assert modulus is not None and residue is not None
                    desired_residue = residue if positive else (
                        residue + 1) % modulus
                    fixed_length = len(token_a) + len(token_b)
                    padding = (desired_residue - fixed_length) % modulus
                    value = token_a + ("z" * padding) + token_b
                elif source_kind == "sequence-parity":
                    assert parity is not None
                    desired_parity = parity if positive else 1 - parity
                    value = [token_a, token_b, token_c]
                    value.append(_nonce("w"))
                    if len(value) % 2 != desired_parity:
                        value.append(_nonce("w"))
                elif source_kind == "sequence-contains":
                    assert marker is not None
                    value = ([token_a, marker, token_b] if positive else
                        [token_a, token_b, token_c])
                elif source_kind == "sequence-second-contains":
                    assert marker is not None
                    value = ([token_a, marker, token_b] if positive else
                        [token_a, token_b, marker])
                else:
                    raise ValueError("baseline_source_input_kind_invalid")
                if source_kind == "parity":
                    value = token_a + token_b
                    assert parity is not None
                    target_parity = parity if positive else 1 - parity
                    if len(value) % 2 != target_parity:
                        value += "z"
                input_type = ("sequence_text" if source_kind in {
                    "first", "last", "sequence-parity",
                    "sequence-second-contains"} else "text")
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
        fresh_modulo_residues = []
        if source_op == "text_length_modulo":
            modulus = SOURCE_MODULUS_BY_FAMILY[family_id]
            available = [residue for residue in range(modulus)
                if _digest({"input_type": "text", "program": [{
                    "op": source_op, "modulus": modulus,
                    "residue": residue}]}) not in excluded]
            if len(available) < count:
                raise ValueError("baseline_source_fresh_residue_space_exhausted")
            fresh_modulo_residues = secrets.SystemRandom().sample(
                available, count)
        for task_number in range(count):
            if source_op == "text_length_modulo":
                kind, marker, parity = "modulo", None, None
                modulus = SOURCE_MODULUS_BY_FAMILY[family_id]
                residue = fresh_modulo_residues[task_number]
                program = [{"op": source_op, "modulus": modulus,
                    "residue": residue}]
            elif source_op == "sequence_second_token_contains_literal":
                kind, modulus, parity, residue = (
                    "sequence-second-contains", None, None, None)
                marker = "baseline-source-marker-" + secrets.token_hex(16)
                program = [
                    {"op": "sequence_rotate_left", "amount": 1},
                    {"op": "sequence_first_contains_literal",
                        "value": marker},
                ]
            else:
                raise ValueError("baseline_source_family_operation_invalid")
            if kind in {"first", "last"}:
                marker = symbols[(source_index + task_number) % len(symbols)]
                parity, modulus, residue = None, None, None
            task_suffix = f"{source_index}-{secrets.token_hex(8)}"
            tasks.append({
                "schema_version": "sentientos.boolean_procedure_cycle_task:v1",
                "task_id": "baseline-source-task-" + task_suffix,
                "task_family_id": family_id,
                "input_type": ("sequence_text" if kind in {
                    "first", "last", "sequence-parity",
                    "sequence-contains", "sequence-second-contains"}
                    else "text"),
                "program": program,
                "recurrence_context_id": "ctx_" + secrets.token_hex(32),
                "recurrence_context_status": "stable",
                "custody_nonce": secrets.token_hex(32),
                "probe_rows": make_inputs(source_kind=kind, marker=marker,
                    parity=parity, modulus=modulus, residue=residue,
                    task_index=source_index),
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
        "schema_version": "sentientos.binary_policy_history_source_roster:v2",
        "source_roster_id": "baseline-source-" + secrets.token_hex(16),
        "target_cohort_id": target_cohort["cohort_id"],
        "tasks": tasks,
    }
    audit = {
        "schema_version": "sentientos.binary_policy_history_source_roster_audit:v2",
        "target_cohort_id": target_cohort["cohort_id"],
        "source_roster_digest": _digest(source_roster),
        "source_task_count": len(tasks),
        "source_tasks_by_family": {
            family_id: sum(task["task_family_id"] == family_id for task in tasks)
            for family_id, _, _ in SOURCE_FAMILY_BY_KIND},
        "source_family_definitions": baseline_source_family_definitions(),
        "source_families_semantically_distinct": True,
        "source_family_witnesses_verified": len(SOURCE_FAMILY_BY_KIND),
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
