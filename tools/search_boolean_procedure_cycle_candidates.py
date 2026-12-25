"""Bounded model-free proposal search over released acquisition examples.

This runner-facing module accepts the custodian's acquisition release only.
It has no task plan, reference program, qualification answer, or held-out
answer. Qualification is performed by the separate oracle API.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Any


ACQUISITION_SCHEMA = "sentientos.boolean_procedure_acquisition_examples:v1"
PROGRAM_RESPONSE_SCHEMA = (
    "sentientos.boolean_procedure_cycle_program_response:v1")
SEARCH_SCHEMA = "sentientos.boolean_procedure_candidate_search:v1"
SEARCH_GRAMMAR = "sentientos.boolean_procedure_candidate_search:after-token-parity-v1"
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
DEFAULT_STRATEGY_ORDER = (
    "text_literal_predicate",
    "single_conditional_rewrite",
    "double_conditional_rewrite",
)
_MAX_CANDIDATE_EVALUATIONS = 5_000_000
_MAX_EXAMPLES = 16
_MAX_VOCABULARY = 32


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _validate_acquisition_release(release: Mapping[str, Any]
        ) -> tuple[str, str, list[dict[str, Any]], tuple[str, ...]]:
    expected_fields = {"schema_version", "task_digest", "examples",
        "qualification_answers_released", "heldout_answers_released",
        "authority", "release_digest"}
    if (not isinstance(release, Mapping)
            or set(release) != expected_fields
            or release.get("schema_version") != ACQUISITION_SCHEMA
            or not isinstance(release.get("task_digest"), str)
            or _DIGEST.fullmatch(release["task_digest"]) is None
            or not isinstance(release.get("examples"), list)
            or not release["examples"]
            or len(release["examples"]) > _MAX_EXAMPLES
            or release.get("qualification_answers_released") is not False
            or release.get("heldout_answers_released") is not False
            or release.get("authority") is not False):
        raise ValueError("cycle_candidate_acquisition_release_invalid")
    semantic = {key: value for key, value in release.items()
        if key != "release_digest"}
    if release.get("release_digest") != _digest(semantic):
        raise ValueError("cycle_candidate_acquisition_release_digest_mismatch")
    seen_ids: set[str] = set()
    seen_inputs: set[str] = set()
    examples: list[dict[str, Any]] = []
    words: set[str] = set()
    for row in release["examples"]:
        if (not isinstance(row, Mapping)
                or set(row) != {"probe_id", "input", "expected_output"}
                or not isinstance(row.get("probe_id"), str)
                or not row["probe_id"] or row["probe_id"] in seen_ids
                or not isinstance(row.get("input"), str)
                or len(row["input"]) > 4096
                or type(row.get("expected_output")) is not bool
                or row["input"] in seen_inputs):
            raise ValueError("cycle_candidate_acquisition_example_invalid")
        seen_ids.add(row["probe_id"])
        seen_inputs.add(row["input"])
        row_words = row["input"].split()
        if any(len(word) > 256 for word in row_words):
            raise ValueError("cycle_candidate_token_too_long")
        words.update(row_words)
        examples.append(dict(row))
    if not words:
        raise ValueError("cycle_candidate_vocabulary_empty")
    if len(words) > _MAX_VOCABULARY:
        raise ValueError("cycle_candidate_vocabulary_too_large")
    return (release["task_digest"], release["release_digest"], examples,
        tuple(sorted(words)))


def _predicates(words: Sequence[str]) -> Iterable[dict[str, Any]]:
    for parity in (0, 1):
        yield {"op": "text_length_parity", "parity": parity}
    for word in words:
        yield {"op": "text_contains_literal", "value": word}
        yield {"op": "text_starts_with_literal", "value": word}
        yield {"op": "text_ends_with_literal", "value": word}


def _conditional_rewrites(words: Sequence[str]
        ) -> Iterable[dict[str, Any]]:
    replacements: list[str] = [""]
    odd_word = next((word for word in words if len(word) % 2 == 1), None)
    if odd_word is not None:
        replacements.append(odd_word)
    for preceding in words:
        for target in words:
            for replacement in replacements:
                yield {"op": "text_replace_after_token",
                    "preceding_token": preceding,
                    "target_token": target,
                    "replacement": replacement}


def _candidate_programs(words: Sequence[str],
        strategy_order: Sequence[str]) -> Iterable[tuple[str, list[dict[str, Any]]]]:
    predicates = tuple(_predicates(words))
    parity_predicates = tuple(predicate for predicate in predicates
        if predicate["op"] == "text_length_parity")
    rewrites = tuple(_conditional_rewrites(words))
    for strategy_id in strategy_order:
        if strategy_id == "text_literal_predicate":
            for predicate in predicates:
                yield strategy_id, [predicate]
        elif strategy_id == "single_conditional_rewrite":
            for rewrite in rewrites:
                for predicate in parity_predicates:
                    yield strategy_id, [rewrite, predicate]
        elif strategy_id == "double_conditional_rewrite":
            for first in rewrites:
                for second in rewrites:
                    for predicate in parity_predicates:
                        yield strategy_id, [first, second, predicate]


def _apply(value: str, operation: Mapping[str, Any]) -> Any:
    name = operation["op"]
    if name == "text_replace_after_token":
        parts: list[str] = []
        cursor = 0
        previous_token: str | None = None
        for match in re.finditer(r"\S+", value):
            token = match.group(0)
            parts.append(value[cursor:match.start()])
            parts.append(operation["replacement"]
                if previous_token == operation["preceding_token"]
                and token == operation["target_token"] else token)
            previous_token = token
            cursor = match.end()
        parts.append(value[cursor:])
        return "".join(parts)
    if name == "text_length_parity":
        return len(value) % 2 == operation["parity"]
    if name == "text_contains_literal":
        return operation["value"] in value
    if name == "text_starts_with_literal":
        return value.startswith(operation["value"])
    if name == "text_ends_with_literal":
        return value.endswith(operation["value"])
    raise ValueError("cycle_candidate_operation_invalid")


def _fits(program: Sequence[Mapping[str, Any]],
        examples: Sequence[Mapping[str, Any]]) -> bool:
    fits = True
    for example in examples:
        value: Any = example["input"]
        for operation in program:
            value = _apply(value, operation)
        if type(value) is not bool or value != example["expected_output"]:
            fits = False
    return fits


def propose_next_cycle_candidate(*, acquisition_release: Mapping[str, Any],
        excluded_candidate_digests: Sequence[str] = (),
        strategy_order: Sequence[str] = DEFAULT_STRATEGY_ORDER,
        max_candidate_evaluations: int = _MAX_CANDIDATE_EVALUATIONS,
        ) -> dict[str, Any]:
    """Return the first support-fitting program and search cost, if found.

    Callers may provide only a verified ordered subset/permutation of the
    three strategies. Failed qualification candidates can be excluded on the
    next invocation; all work is then charged again because this stateless
    function restarts its deterministic enumeration.
    """
    task_digest, release_digest, examples, words = _validate_acquisition_release(
        acquisition_release)
    if (not isinstance(strategy_order, Sequence)
            or isinstance(strategy_order, (str, bytes, bytearray))
            or not strategy_order
            or any(not isinstance(item, str) for item in strategy_order)
            or set(strategy_order) != set(DEFAULT_STRATEGY_ORDER)
            or len(strategy_order) != len(DEFAULT_STRATEGY_ORDER)
            or len(set(strategy_order)) != len(strategy_order)
            or type(max_candidate_evaluations) is not int
            or not 1 <= max_candidate_evaluations
                <= _MAX_CANDIDATE_EVALUATIONS):
        raise ValueError("cycle_candidate_search_policy_invalid")
    if (not isinstance(excluded_candidate_digests, Sequence)
            or isinstance(excluded_candidate_digests,
                (str, bytes, bytearray))):
        raise ValueError("cycle_candidate_exclusion_invalid")
    excluded = set(excluded_candidate_digests)
    if any(not isinstance(item, str) or _DIGEST.fullmatch(item) is None
            for item in excluded):
        raise ValueError("cycle_candidate_exclusion_invalid")

    enumerated = 0
    evaluated = 0
    for strategy_id, program in _candidate_programs(words, strategy_order):
        enumerated += 1
        if evaluated >= max_candidate_evaluations:
            semantic = {
                "schema_version": SEARCH_SCHEMA,
                "grammar_id": SEARCH_GRAMMAR,
                "task_digest": task_digest,
                "acquisition_release_digest": release_digest,
                "status": "search_budget_exceeded",
                "candidate_program": None,
                "candidate_program_digest": None,
                "strategy_id": None,
                "candidate_programs_enumerated": enumerated,
                "candidate_evaluations": evaluated,
                "candidate_example_evaluations": evaluated * len(examples),
                "support_label_count": len(examples),
                "answer_values_recorded": False,
                "qualification_answers_accessed": False,
                "heldout_answers_accessed": False,
                "authority": False,
            }
            return {**semantic, "search_digest": _digest(semantic)}
        candidate_digest = _digest(program)
        if candidate_digest in excluded:
            continue
        evaluated += 1
        if _fits(program, examples):
            semantic = {
                "schema_version": SEARCH_SCHEMA,
                "grammar_id": SEARCH_GRAMMAR,
                "task_digest": task_digest,
                "acquisition_release_digest": release_digest,
                "status": "candidate_found",
                "candidate_program": program,
                "candidate_program_digest": candidate_digest,
                "strategy_id": strategy_id,
                "candidate_programs_enumerated": enumerated,
                "candidate_evaluations": evaluated,
                "candidate_example_evaluations": evaluated * len(examples),
                "support_label_count": len(examples),
                "answer_values_recorded": False,
                "qualification_answers_accessed": False,
                "heldout_answers_accessed": False,
                "authority": False,
            }
            return {**semantic, "search_digest": _digest(semantic)}

    semantic = {
        "schema_version": SEARCH_SCHEMA,
        "grammar_id": SEARCH_GRAMMAR,
        "task_digest": task_digest,
        "acquisition_release_digest": release_digest,
        "status": "search_exhausted",
        "candidate_program": None,
        "candidate_program_digest": None,
        "strategy_id": None,
        "candidate_programs_enumerated": enumerated,
        "candidate_evaluations": evaluated,
        "candidate_example_evaluations": evaluated * len(examples),
        "support_label_count": len(examples),
        "answer_values_recorded": False,
        "qualification_answers_accessed": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    return {**semantic, "search_digest": _digest(semantic)}


def as_program_response(*, search_result: Mapping[str, Any]
        ) -> dict[str, Any]:
    """Convert a proposal to the scorer's candidate-response packet."""
    if (not isinstance(search_result, Mapping)
            or search_result.get("schema_version") != SEARCH_SCHEMA
            or search_result.get("status") != "candidate_found"
            or search_result.get("search_digest") != _digest({
                key: value for key, value in search_result.items()
                if key != "search_digest"})
            or not isinstance(search_result.get("task_digest"), str)
            or not isinstance(search_result.get("candidate_program"), list)
            or search_result.get("candidate_program_digest")
                != _digest(search_result["candidate_program"])):
        raise ValueError("cycle_candidate_search_result_invalid")
    return {"schema_version": PROGRAM_RESPONSE_SCHEMA,
        "task_digest": search_result["task_digest"],
        "status": "candidate",
        "candidate_program": search_result["candidate_program"]}
