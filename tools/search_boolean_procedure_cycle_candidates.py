"""Bounded model-free proposal search over released acquisition examples.

This runner-facing module accepts the custodian's acquisition release only.
It has no task plan, reference program, qualification answer, or held-out
answer. Qualification is performed by the separate oracle API.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any


ACQUISITION_SCHEMA = "sentientos.boolean_procedure_acquisition_examples:v1"
PROGRAM_RESPONSE_SCHEMA = (
    "sentientos.boolean_procedure_cycle_program_response:v1")
SEARCH_SCHEMA = "sentientos.boolean_procedure_candidate_search:v1"
SEARCH_SCHEMA_FAIL_FAST = "sentientos.boolean_procedure_candidate_search:v2"
SEARCH_SCHEMA_SHARED_PREFIX = "sentientos.boolean_procedure_candidate_search:v3"
SEARCH_GRAMMAR = "sentientos.boolean_procedure_candidate_search:after-token-modulo-v2"
SEQUENCE_SEARCH_GRAMMAR = (
    "sentientos.boolean_procedure_candidate_search:typed-sequence-v1")
TEXT_RETAINED_SEARCH_GRAMMAR = (
    "sentientos.boolean_procedure_candidate_search:text-retained-v1")
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")
DEFAULT_STRATEGY_ORDER = (
    "text_literal_predicate",
    "single_conditional_rewrite",
    "double_conditional_rewrite",
)
_MAX_CANDIDATE_EVALUATIONS = 5_000_000
_MAX_FAILURE_CONFLICT_PARTIAL_OPERATOR_APPLICATIONS = 1_000_000
_MAX_FAILURE_CONFLICT_NOOP_CACHE_ENTRIES = 65_536
_MAX_SHARED_PREFIX_CACHE_ENTRIES = 8_192
_MAX_EXAMPLES = 16
_MAX_VOCABULARY = 32
_SEARCH_TRACE_SCHEMA_V1 = "sentientos.boolean_procedure_cycle_search_trace:v1"
_SEARCH_TRACE_SCHEMA = "sentientos.boolean_procedure_cycle_search_trace:v2"


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _valid_digest(value: Any) -> bool:
    return isinstance(value, str) and _DIGEST.fullmatch(value) is not None


class SharedPrefixExecutionCache:
    """Reuse exact deterministic program-prefix states within one search."""

    def __init__(self, *, capacity: int = _MAX_SHARED_PREFIX_CACHE_ENTRIES
            ) -> None:
        if type(capacity) is not int or not 1 <= capacity <= 1_000_000:
            raise ValueError("cycle_candidate_prefix_cache_capacity_invalid")
        self._capacity = capacity
        self._states: dict[tuple[str, tuple[str, ...]], Any] = {}
        self._hits = 0
        self._misses = 0
        self._operator_applications = 0
        self._operator_applications_avoided = 0
        self._capacity_bypasses = 0

    def apply(self, input_value: Any,
            program: Sequence[Mapping[str, Any]]) -> Any:
        """Apply a program, reusing its longest cached exact prefix."""
        input_digest = _digest(input_value)
        operation_digests = tuple(_digest(operation) for operation in program)
        return self.apply_with_digests(input_value, program,
            input_digest=input_digest, operation_digests=operation_digests)

    def apply_with_digests(self, input_value: Any,
            program: Sequence[Mapping[str, Any]], *, input_digest: str,
            operation_digests: Sequence[str]) -> Any:
        """Apply using caller-cached digests for repeated exact programs."""
        if (not _valid_digest(input_digest)
                or not isinstance(operation_digests, (tuple, list))
                or len(operation_digests) != len(program)
                or any(not _valid_digest(digest)
                    for digest in operation_digests)):
            raise ValueError("cycle_candidate_prefix_cache_digest_invalid")
        operation_digests = tuple(operation_digests)
        prefix_length = 0
        value = input_value
        for length in range(len(operation_digests), 0, -1):
            key = (input_digest, operation_digests[:length])
            if key in self._states:
                value = self._states[key]
                prefix_length = length
                self._hits += 1
                self._operator_applications_avoided += length
                break
        else:
            self._misses += 1
        for index in range(prefix_length, len(program)):
            value = _apply(value, program[index])
            self._operator_applications += 1
            key = (input_digest, operation_digests[:index + 1])
            if key not in self._states:
                if len(self._states) < self._capacity:
                    self._states[key] = value
                else:
                    self._capacity_bypasses += 1
        return value

    def counters(self) -> dict[str, int]:
        baseline_operator_applications = (self._operator_applications
            + self._operator_applications_avoided)
        return {"prefix_cache_capacity": self._capacity,
            "prefix_cache_entries": len(self._states),
            "prefix_cache_hits": self._hits,
            "prefix_cache_misses": self._misses,
            "prefix_cache_capacity_bypasses": self._capacity_bypasses,
            "prefix_operator_applications": self._operator_applications,
            "prefix_operator_applications_avoided": (
                self._operator_applications_avoided),
            "prefix_operator_applications_without_cache":
                baseline_operator_applications}


class CycleSearchEventCapture:
    """Stream a compact commitment to every candidate/example evaluation."""

    def __init__(self, *, task_digest: str,
            acquisition_release_digest: str,
            strategy_policy_digest: str, support_example_count: int) -> None:
        if (any(not _valid_digest(value) for value in (task_digest,
                acquisition_release_digest, strategy_policy_digest))
                or type(support_example_count) is not int
                or not 1 <= support_example_count <= _MAX_EXAMPLES):
            raise ValueError("cycle_search_trace_binding_invalid")
        self._task_digest = task_digest
        self._release_digest = acquisition_release_digest
        self._policy_digest = strategy_policy_digest
        self._support_example_count = support_example_count
        self._event_count = 0
        self._candidate_count = 0
        self._current_candidate_digest: str | None = None
        self._next_feedback_index = 0
        self._last_candidate_digest: str | None = None
        header = {"schema_version": _SEARCH_TRACE_SCHEMA,
            "task_digest": task_digest,
            "acquisition_release_digest": acquisition_release_digest,
            "strategy_policy_digest": strategy_policy_digest,
            "support_example_count": support_example_count}
        self._stream = hashlib.sha256(_canonical(header))

    def __call__(self, event_kind: str,
            details: Mapping[str, Any]) -> None:
        if (event_kind != "candidate_example_evaluation"
                or not isinstance(details, Mapping)
                or set(details) != {"candidate_digest", "feedback_index"}
                or not _valid_digest(details.get("candidate_digest"))
                or type(details.get("feedback_index")) is not int):
            raise ValueError("cycle_search_trace_event_invalid")
        candidate_digest = details["candidate_digest"]
        feedback_index = details["feedback_index"]
        if feedback_index == 0:
            self._candidate_count += 1
            self._current_candidate_digest = candidate_digest
            self._last_candidate_digest = candidate_digest
            self._next_feedback_index = 1
        elif (candidate_digest != self._current_candidate_digest
                or feedback_index != self._next_feedback_index
                or feedback_index >= self._support_example_count):
            raise ValueError("cycle_search_trace_event_order_invalid")
        else:
            self._next_feedback_index += 1
        event = {"event_index": self._event_count,
            "event_kind": event_kind, "details": dict(details)}
        encoded = _canonical(event)
        self._stream.update(len(encoded).to_bytes(8, "big"))
        self._stream.update(encoded)
        self._event_count += 1

    def evidence_payload(self) -> dict[str, Any]:
        semantic = {"schema_version": _SEARCH_TRACE_SCHEMA,
            "task_digest": self._task_digest,
            "acquisition_release_digest": self._release_digest,
            "strategy_policy_digest": self._policy_digest,
            "support_example_count": self._support_example_count,
            "candidate_evaluations": self._candidate_count,
            "candidate_example_evaluations": self._event_count,
            "last_candidate_digest": self._last_candidate_digest,
            "event_stream_digest": "sha256:" + self._stream.hexdigest(),
            "answer_values_recorded": False,
            "heldout_answers_accessed": False,
            "authority": False}
        return {**semantic, "payload_digest": _digest(semantic)}


def verify_cycle_search_event_payload(*, payload: Mapping[str, Any],
        task_digest: str, acquisition_release_digest: str,
        strategy_policy_digest: str, support_example_count: int
        ) -> dict[str, Any]:
    """Check trace commitment, scope, and exact event counts without replay."""
    fields = {"schema_version", "task_digest", "acquisition_release_digest",
        "strategy_policy_digest", "support_example_count",
        "candidate_evaluations", "candidate_example_evaluations",
        "last_candidate_digest", "event_stream_digest",
        "answer_values_recorded", "heldout_answers_accessed", "authority",
        "payload_digest"}
    if (not isinstance(payload, Mapping) or set(payload) != fields
            or payload.get("schema_version") not in {
                _SEARCH_TRACE_SCHEMA_V1, _SEARCH_TRACE_SCHEMA}
            or payload.get("task_digest") != task_digest
            or payload.get("acquisition_release_digest")
                != acquisition_release_digest
            or payload.get("strategy_policy_digest") != strategy_policy_digest
            or payload.get("support_example_count") != support_example_count
            or type(payload.get("candidate_evaluations")) is not int
            or payload["candidate_evaluations"] < 0
            or type(payload.get("candidate_example_evaluations")) is not int
            or (payload.get("schema_version") == _SEARCH_TRACE_SCHEMA_V1
                and payload["candidate_example_evaluations"] !=
                    payload["candidate_evaluations"] * support_example_count)
            or (payload.get("schema_version") == _SEARCH_TRACE_SCHEMA
                and not payload["candidate_evaluations"] <=
                    payload["candidate_example_evaluations"] <=
                    payload["candidate_evaluations"] * support_example_count)
            or payload.get("answer_values_recorded") is not False
            or payload.get("heldout_answers_accessed") is not False
            or payload.get("authority") is not False
            or not _valid_digest(payload.get("event_stream_digest"))
            or not _valid_digest(payload.get("payload_digest"))):
        raise ValueError("cycle_search_trace_payload_invalid")
    last_digest = payload.get("last_candidate_digest")
    if (payload["candidate_evaluations"] == 0 and last_digest is not None
            or payload["candidate_evaluations"] > 0
                and not _valid_digest(last_digest)):
        raise ValueError("cycle_search_trace_payload_invalid")
    semantic = {key: payload[key] for key in fields
        if key != "payload_digest"}
    if payload["payload_digest"] != _digest(semantic):
        raise ValueError("cycle_search_trace_payload_digest_mismatch")
    return dict(payload)


def _validate_acquisition_release(release: Mapping[str, Any]
        ) -> tuple[str, str, list[dict[str, Any]], tuple[str, ...], str]:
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
    input_type: str | None = None
    for row in release["examples"]:
        if (not isinstance(row, Mapping)
                or set(row) != {"probe_id", "input", "expected_output"}
                or not isinstance(row.get("probe_id"), str)
                or not row["probe_id"] or row["probe_id"] in seen_ids
                or type(row.get("expected_output")) is not bool
                ):
            raise ValueError("cycle_candidate_acquisition_example_invalid")
        input_value = row["input"]
        row_type = "text" if isinstance(input_value, str) else (
            "sequence_text" if isinstance(input_value, list) else None)
        if (row_type is None or input_type not in {None, row_type}
                or (row_type == "text" and len(input_value) > 4096)
                or (row_type == "sequence_text" and (len(input_value) > 256
                    or any(not isinstance(item, str) or len(item) > 4096
                        for item in input_value)))):
            raise ValueError("cycle_candidate_acquisition_example_invalid")
        input_type = row_type
        seen_ids.add(row["probe_id"])
        input_digest = _digest(input_value)
        if input_digest in seen_inputs:
            raise ValueError("cycle_candidate_acquisition_example_invalid")
        seen_inputs.add(input_digest)
        source_text = input_value if row_type == "text" else " ".join(input_value)
        row_words = source_text.split()
        if any(len(word) > 256 for word in row_words):
            raise ValueError("cycle_candidate_token_too_long")
        words.update(row_words)
        examples.append(dict(row))
    if not words and input_type == "text":
        raise ValueError("cycle_candidate_vocabulary_empty")
    if len(words) > _MAX_VOCABULARY:
        raise ValueError("cycle_candidate_vocabulary_too_large")
    return (release["task_digest"], release["release_digest"], examples,
        tuple(sorted(words)), input_type or "text")


def _predicates(words: Sequence[str]) -> Iterable[dict[str, Any]]:
    for parity in (0, 1):
        yield {"op": "text_length_parity", "parity": parity}
    for word in words:
        yield {"op": "text_contains_literal", "value": word}
        yield {"op": "text_starts_with_literal", "value": word}
        yield {"op": "text_ends_with_literal", "value": word}
    for modulus in range(2, 17):
        for residue in range(modulus):
            yield {"op": "text_length_modulo", "modulus": modulus,
                "residue": residue}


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
    length_predicates = tuple(predicate for predicate in predicates
        if predicate["op"] == "text_length_parity"
            or (predicate["op"] == "text_length_modulo"
                and predicate["modulus"] == 3))
    rewrites = tuple(_conditional_rewrites(words))
    for strategy_id in strategy_order:
        if strategy_id == "text_literal_predicate":
            for predicate in predicates:
                yield strategy_id, [predicate]
        elif strategy_id == "single_conditional_rewrite":
            for rewrite in rewrites:
                for predicate in length_predicates:
                    yield strategy_id, [rewrite, predicate]
        elif strategy_id == "double_conditional_rewrite":
            for first in rewrites:
                for second in rewrites:
                    for predicate in length_predicates:
                        yield strategy_id, [first, second, predicate]


def _sequence_predicates(words: Sequence[str]) -> tuple[dict[str, Any], ...]:
    predicates: list[dict[str, Any]] = []
    for word in words:
        predicates.extend([
            {"op": "sequence_contains_literal", "value": word},
            {"op": "sequence_first_contains_literal", "value": word},
            {"op": "sequence_last_contains_literal", "value": word},
        ])
    predicates.extend({"op": "sequence_length_parity", "parity": parity}
        for parity in (0, 1))
    return tuple(predicates)


def _sequence_text_predicates(words: Sequence[str]
        ) -> tuple[dict[str, Any], ...]:
    predicates: list[dict[str, Any]] = []
    for word in words:
        predicates.extend([
            {"op": "text_contains_literal", "value": word},
            {"op": "text_starts_with_literal", "value": word},
            {"op": "text_ends_with_literal", "value": word},
        ])
    predicates.extend({"op": "text_length_parity", "parity": parity}
        for parity in (0, 1))
    return tuple(predicates)


def _sequence_candidate_programs(*, words: Sequence[str],
        examples: Sequence[Mapping[str, Any]], strategy_order: Sequence[str],
        library_candidates: Sequence[Mapping[str, Any]]
        ) -> Iterable[tuple[str, list[dict[str, Any]]]]:
    sequence_words = set(words)
    for example in examples:
        sequence_words.update(" ".join(example["input"]).split())
    for candidate in library_candidates:
        source_program = candidate.get("candidate_program", [])
        for operation in source_program:
            for field in ("value", "target", "replacement", "target_token",
                    "preceding_token"):
                value = operation.get(field)
                if isinstance(value, str) and value:
                    sequence_words.update(value.split())
        if (len(source_program) == 2
                and source_program[0].get("op") == "text_replace_after_token"
                and source_program[1].get("op") == "text_suffix"):
            replacement = source_program[0].get("replacement")
            suffix = source_program[1].get("value")
            if isinstance(replacement, str) and isinstance(suffix, str):
                sequence_words.update((replacement + suffix).split())
    sequence_predicates = _sequence_predicates(tuple(sorted(sequence_words)))
    text_words = set(sequence_words)
    for example in examples:
        joined = " ".join(example["input"])
        text_words.add(joined)
        tokens = joined.split()
        text_words.update(" ".join(tokens[index:index + 2])
            for index in range(max(0, len(tokens) - 1)))
    text_predicates = _sequence_text_predicates(tuple(sorted(text_words)))
    for strategy_id in strategy_order:
        if strategy_id == "text_literal_predicate":
            for predicate in sequence_predicates:
                yield strategy_id, [predicate]
            for predicate in text_predicates:
                yield strategy_id, [{"op": "sequence_join_whitespace"}, predicate]
            for operation in ([{"op": "sequence_reverse"}],
                    [{"op": "sequence_rotate_left", "amount": -1}],
                    [{"op": "sequence_rotate_left", "amount": 1}]):
                for predicate in sequence_predicates:
                    yield strategy_id, [*operation, predicate]
        elif strategy_id in {"single_conditional_rewrite",
                "double_conditional_rewrite"}:
            for candidate in library_candidates:
                program = candidate.get("candidate_program")
                if not isinstance(program, list) or not program:
                    continue
                inner_count = len(program)
                if (inner_count == 1
                        and strategy_id == "single_conditional_rewrite"
                        and program[0].get("op")
                            != "text_replace_after_token"):
                    continue
                if (inner_count == 2
                        and strategy_id == "double_conditional_rewrite"
                        and (program[0].get("op")
                            != "text_replace_after_token"
                            or program[1].get("op") not in {
                                "text_suffix", "text_replace_after_token"})):
                    continue
                if ((strategy_id == "single_conditional_rewrite"
                        and inner_count != 1)
                        or (strategy_id == "double_conditional_rewrite"
                            and inner_count != 2)):
                    continue
                mapped = {"op": "sequence_map_text",
                    "source_skill_id": candidate["source_skill_id"],
                    "source_skill_digest": candidate["source_skill_digest"],
                    "source_program_digest": candidate[
                        "candidate_program_digest"],
                    "program": program}
                for predicate in sequence_predicates:
                    yield strategy_id, [mapped, predicate]


def _apply_text(value: str, operation: Mapping[str, Any]) -> Any:
    return _apply(value, operation)


def _apply(value: Any, operation: Mapping[str, Any]) -> Any:
    name = operation["op"]
    if name == "text_prefix":
        return operation["value"] + value
    if name == "text_suffix":
        return value + operation["value"]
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
    if name == "text_length_modulo":
        return len(value) % operation["modulus"] == operation["residue"]
    if name == "text_contains_literal":
        return operation["value"] in value
    if name == "text_starts_with_literal":
        return value.startswith(operation["value"])
    if name == "text_ends_with_literal":
        return value.endswith(operation["value"])
    if name == "sequence_contains_literal":
        return any(operation["value"] in item for item in value)
    if name == "sequence_first_contains_literal":
        return bool(value) and operation["value"] in value[0]
    if name == "sequence_last_contains_literal":
        return bool(value) and operation["value"] in value[-1]
    if name == "sequence_length_parity":
        return len(value) % 2 == operation["parity"]
    if name == "sequence_join_whitespace":
        return " ".join(value)
    if name == "sequence_reverse":
        return list(reversed(value))
    if name == "sequence_rotate_left":
        if not value:
            return []
        amount = operation["amount"] % len(value)
        return value[amount:] + value[:amount]
    if name in {"sequence_map_text", "sequence_map_text_template"}:
        result = []
        for item in value:
            mapped = item
            for inner in operation["program"]:
                mapped = _apply_text(mapped, inner)
            if not isinstance(mapped, str):
                raise ValueError("cycle_candidate_operation_invalid")
            result.append(mapped)
        return result
    raise ValueError("cycle_candidate_operation_invalid")


def _fits(program: Sequence[Mapping[str, Any]],
        examples: Sequence[Mapping[str, Any]], *, candidate_digest: str,
        event_observer: Callable[[str, Mapping[str, Any]], None] | None = None,
        fail_fast: bool = False,
        evaluation_counter: list[int] | None = None,
        prefix_cache: SharedPrefixExecutionCache | None = None,
        ) -> bool:
    fits = True
    for feedback_index, example in enumerate(examples):
        if evaluation_counter is not None:
            evaluation_counter[0] += 1
        if event_observer is not None:
            event_observer("candidate_example_evaluation", {
                "candidate_digest": candidate_digest,
                "feedback_index": feedback_index})
        if prefix_cache is not None:
            value = prefix_cache.apply(example["input"], program)
        else:
            value: Any = example["input"]
            for operation in program:
                value = _apply(value, operation)
        if type(value) is not bool or value != example["expected_output"]:
            fits = False
            if fail_fast:
                return False
    return fits


def _fits_with_prefix_failure_witnesses(program: Sequence[Mapping[str, Any]],
        examples: Sequence[Mapping[str, Any]], *, candidate_digest: str,
        event_observer: Callable[[str, Mapping[str, Any]], None] | None = None,
        fail_fast: bool = False,
        evaluation_counter: list[int] | None = None,
        ) -> tuple[bool, list[tuple[Any, Any]]]:
    """Evaluate a candidate and retain safe prefix conflict witnesses.

    A witness records the state after the first rewrite and the released
    expected Boolean for a support row where the full candidate failed. The
    opt-in search path still verifies each later suffix against this state
    before pruning that distinct composition.
    """
    fits = True
    witnesses: list[tuple[Any, Any]] = []
    for feedback_index, example in enumerate(examples):
        if evaluation_counter is not None:
            evaluation_counter[0] += 1
        if event_observer is not None:
            event_observer("candidate_example_evaluation", {
                "candidate_digest": candidate_digest,
                "feedback_index": feedback_index})
        value: Any = example["input"]
        after_prefix: Any = None
        for operation_index, operation in enumerate(program):
            value = _apply(value, operation)
            if operation_index == 0:
                after_prefix = value
        if type(value) is not bool or value != example["expected_output"]:
            fits = False
            if (len(program) == 3
                    and program[0].get("op") == "text_replace_after_token"
                    and program[1].get("op") == "text_replace_after_token"
                    and (program[2].get("op") == "text_length_parity"
                        or program[2].get("op") == "text_length_modulo")):
                witnesses.append((after_prefix, example["expected_output"]))
            if fail_fast:
                return False, witnesses
    return fits, witnesses


def _text_operation_is_noop(value: Any,
        operation: Mapping[str, Any]) -> bool:
    """Check common text rewrites for identity without building a result.

    Failure-conflict pruning needs only to know whether a suffix preserves the
    witnessed state. Keep the interpreter as the fallback for other operation
    kinds or malformed inputs so this shortcut cannot broaden exclusions.
    """
    if isinstance(value, str):
        name = operation.get("op")
        if (name == "text_suffix"
                and isinstance(operation.get("value"), str)):
            return operation["value"] == ""
        if (name == "text_replace_after_token"
                and all(isinstance(operation.get(key), str) for key in (
                    "preceding_token", "target_token", "replacement"))):
            previous_token: str | None = None
            for match in re.finditer(r"\S+", value):
                token = match.group(0)
                if (previous_token == operation["preceding_token"]
                        and token == operation["target_token"]
                        and operation["replacement"] != token):
                    return False
                previous_token = token
            return True
    return _apply(value, operation) == value


def _derive_noop_suffix_conflicts(*, intermediate: Any,
        predicate: Mapping[str, Any], expected_output: bool,
        later_suffixes: Sequence[Mapping[str, Any]],
        later_suffix_digests: tuple[str, ...] | None = None,
        no_op_cache: dict[tuple[str, str], bool] | None = None,
        cache_stats: dict[str, int] | None = None,
        ) -> tuple[list[Mapping[str, Any]], int, int]:
    """Return later suffixes proven to preserve one released failure.

    The final predicate must already disagree with the released support label
    on the prefix state. A suffix is included only after the native interpreter
    confirms that it leaves that exact state unchanged.
    """
    observed = _apply(intermediate, predicate)
    if type(observed) is not bool or observed == expected_output:
        return [], 0, 1
    if (later_suffix_digests is not None
            and len(later_suffix_digests) != len(later_suffixes)):
        raise ValueError("cycle_candidate_failure_control_suffix_digests_invalid")
    conflicts = []
    for suffix_index, suffix in enumerate(later_suffixes):
        if no_op_cache is None or not isinstance(intermediate, str):
            is_noop = _text_operation_is_noop(intermediate, suffix)
        else:
            suffix_digest = (later_suffix_digests[suffix_index]
                if later_suffix_digests is not None else _digest(suffix))
            cache_key = (intermediate, suffix_digest)
            if cache_key in no_op_cache:
                is_noop = no_op_cache[cache_key]
                if cache_stats is not None:
                    cache_stats["hits"] += 1
            else:
                is_noop = _text_operation_is_noop(intermediate, suffix)
                if cache_stats is not None:
                    cache_stats["misses"] += 1
                if len(no_op_cache) < _MAX_FAILURE_CONFLICT_NOOP_CACHE_ENTRIES:
                    no_op_cache[cache_key] = is_noop
                elif cache_stats is not None:
                    cache_stats["capacity_bypasses"] += 1
        if is_noop:
            conflicts.append(suffix)
    return conflicts, len(later_suffixes), 1 + len(later_suffixes)


def propose_next_cycle_candidate(*, acquisition_release: Mapping[str, Any],
        excluded_candidate_digests: Sequence[str] = (),
        strategy_order: Sequence[str] = DEFAULT_STRATEGY_ORDER,
        max_candidate_evaluations: int = _MAX_CANDIDATE_EVALUATIONS,
        library_candidates: Sequence[Mapping[str, Any]] = (),
        enable_failure_conflict_pruning: bool = False,
        enable_failure_conflict_noop_cache: bool = True,
        enable_fail_fast_support_evaluation: bool = False,
        enable_shared_prefix_execution: bool = False,
        max_failure_conflict_partial_operator_applications: int = (
            _MAX_FAILURE_CONFLICT_PARTIAL_OPERATOR_APPLICATIONS),
        event_observer: Callable[[str, Mapping[str, Any]], None] | None = None,
        ) -> dict[str, Any]:
    """Return the first support-fitting program and search cost, if found.

    Callers may provide only a verified ordered subset/permutation of the
    three strategies. Failed qualification candidates can be excluded on the
    next invocation; all work is then charged again because this stateless
    function restarts its deterministic enumeration. The opt-in failure
    conflict control applies only to text double-rewrite compositions and
    includes its extra predicate and suffix checks in dedicated counters.
    """
    task_digest, release_digest, examples, words, input_type = _validate_acquisition_release(
        acquisition_release)
    search_schema = (SEARCH_SCHEMA_SHARED_PREFIX
        if enable_shared_prefix_execution else SEARCH_SCHEMA_FAIL_FAST
        if enable_fail_fast_support_evaluation else SEARCH_SCHEMA)
    evaluation_mode_fields = ({} if not enable_fail_fast_support_evaluation
        else {"support_evaluation_mode": "fail_fast"})
    prefix_cache = (SharedPrefixExecutionCache()
        if enable_shared_prefix_execution else None)
    prefix_execution_mode_fields = ({} if not enable_shared_prefix_execution
        else {"prefix_execution_mode": "shared_exact_prefix"})
    def prefix_execution_fields() -> dict[str, int]:
        return {} if prefix_cache is None else prefix_cache.counters()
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
    if (type(enable_failure_conflict_pruning) is not bool
            or type(enable_failure_conflict_noop_cache) is not bool):
        raise ValueError("cycle_candidate_failure_control_invalid")
    if type(enable_fail_fast_support_evaluation) is not bool:
        raise ValueError("cycle_candidate_fail_fast_control_invalid")
    if type(enable_shared_prefix_execution) is not bool:
        raise ValueError("cycle_candidate_shared_prefix_control_invalid")
    if (enable_shared_prefix_execution
            and (not enable_fail_fast_support_evaluation
                or enable_failure_conflict_pruning)):
        raise ValueError("cycle_candidate_shared_prefix_control_invalid")
    if (type(max_failure_conflict_partial_operator_applications) is not int
            or not 0 <= max_failure_conflict_partial_operator_applications
                <= _MAX_FAILURE_CONFLICT_PARTIAL_OPERATOR_APPLICATIONS):
        raise ValueError("cycle_candidate_failure_control_budget_invalid")
    if enable_failure_conflict_pruning and input_type != "text":
        raise ValueError("cycle_candidate_failure_control_input_type_invalid")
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
    example_evaluations = 0
    conflict_explanations = 0
    conflict_checks = 0
    conflict_pruned = 0
    conflict_partial_operator_applications = 0
    conflict_budget_exhausted = False
    conflict_skip: set[tuple[str, str, str]] = set()
    conflict_noop_cache: dict[tuple[str, str], bool] | None = (
        {} if enable_failure_conflict_noop_cache else None)
    conflict_noop_cache_stats = {"hits": 0, "misses": 0,
        "capacity_bypasses": 0}
    ordered_rewrites: tuple[dict[str, Any], ...] = ()
    ordered_rewrite_digests: tuple[str, ...] = ()
    rewrite_indexes: dict[str, int] = {}
    if enable_failure_conflict_pruning and input_type == "text":
        ordered_rewrites = tuple(_conditional_rewrites(words))
        ordered_rewrite_digests = tuple(_digest(rewrite)
            for rewrite in ordered_rewrites)
        rewrite_indexes = {digest: index for index, digest in
            enumerate(ordered_rewrite_digests)}

    def failure_control_fields() -> dict[str, Any]:
        if not enable_failure_conflict_pruning:
            return {}
        return {"failure_conflict_pruning_enabled": True,
            "failure_conflict_explanations_derived": conflict_explanations,
            "failure_conflict_applicability_checks": conflict_checks,
            "failure_conflict_candidate_programs_pruned": conflict_pruned,
            "failure_conflict_budget_exhausted": conflict_budget_exhausted,
            "failure_conflict_partial_operator_application_budget": (
                max_failure_conflict_partial_operator_applications),
            "failure_conflict_partial_operator_applications": (
                conflict_partial_operator_applications),
            "failure_conflict_noop_cache_enabled":
                enable_failure_conflict_noop_cache,
            "failure_conflict_noop_cache_entries":
                len(conflict_noop_cache or {}),
            "failure_conflict_noop_cache_hits": (
                conflict_noop_cache_stats["hits"]),
            "failure_conflict_noop_cache_misses": (
                conflict_noop_cache_stats["misses"]),
            "failure_conflict_noop_cache_capacity_bypasses": (
                conflict_noop_cache_stats["capacity_bypasses"]),
            "failure_conflict_noop_cache_capacity": (
                _MAX_FAILURE_CONFLICT_NOOP_CACHE_ENTRIES
                if enable_failure_conflict_noop_cache else 0)}
    if (not isinstance(library_candidates, Sequence)
            or isinstance(library_candidates, (str, bytes, bytearray))):
        raise ValueError("cycle_candidate_library_invalid")
    for candidate in library_candidates:
        if (not isinstance(candidate, Mapping)
                or set(candidate) != {"source_skill_id", "source_skill_digest",
                    "source_task_family_id", "source_context_id",
                    "candidate_program", "candidate_program_digest",
                    "source_qualification_status",
                    "target_applicability_established"}
                or not isinstance(candidate.get("source_skill_id"), str)
                or _ID.fullmatch(candidate["source_skill_id"]) is None
                or not _valid_digest(candidate.get("source_skill_digest"))
                or not isinstance(candidate.get("candidate_program"), list)
                or not candidate["candidate_program"]
                or any(not isinstance(operation, Mapping)
                    for operation in candidate["candidate_program"])
                or not _valid_digest(candidate.get("candidate_program_digest"))
                or candidate["candidate_program_digest"]
                    != _digest(candidate["candidate_program"])
                or candidate.get("source_qualification_status")
                    != "target_validated"
                or candidate.get("target_applicability_established") is not False):
            raise ValueError("cycle_candidate_library_invalid")
    if input_type == "text":
        retained_candidates = (("retained_procedure",
            candidate["candidate_program"]) for candidate in library_candidates)
        candidates = itertools.chain(retained_candidates,
            _candidate_programs(words, strategy_order))
    else:
        candidates = _sequence_candidate_programs(
            words=words, examples=examples, strategy_order=strategy_order,
            library_candidates=library_candidates)
    grammar_id = (TEXT_RETAINED_SEARCH_GRAMMAR
        if input_type == "text" and library_candidates else
        SEARCH_GRAMMAR if input_type == "text" else SEQUENCE_SEARCH_GRAMMAR)
    for strategy_id, program in candidates:
        enumerated += 1
        if (enable_failure_conflict_pruning
                and strategy_id == "double_conditional_rewrite"
                and len(program) == 3):
            conflict_key = (_digest(program[0]), _digest(program[1]),
                _digest(program[2]))
            if (conflict_key in conflict_skip
                    and _digest(program) not in excluded):
                conflict_pruned += 1
                continue
        if evaluated >= max_candidate_evaluations:
            semantic = {
                "schema_version": search_schema,
                "grammar_id": grammar_id,
                "task_digest": task_digest,
                "acquisition_release_digest": release_digest,
                "status": "search_budget_exceeded",
                "candidate_program": None,
                "candidate_program_digest": None,
                "strategy_id": None,
                "candidate_programs_enumerated": enumerated,
                "candidate_evaluations": evaluated,
                "candidate_example_evaluations": example_evaluations,
                "support_label_count": len(examples),
                "answer_values_recorded": False,
                "qualification_answers_accessed": False,
                "heldout_answers_accessed": False,
                "authority": False,
                **evaluation_mode_fields,
                **prefix_execution_mode_fields,
                **prefix_execution_fields(),
                **failure_control_fields(),
            }
            return {**semantic, "search_digest": _digest(semantic)}
        candidate_digest = _digest(program)
        if candidate_digest in excluded:
            continue
        evaluated += 1
        candidate_example_evaluation_count = [0]
        if (enable_failure_conflict_pruning
                and strategy_id == "double_conditional_rewrite"
                and len(program) == 3):
            fits, failure_witnesses = _fits_with_prefix_failure_witnesses(
                program, examples, candidate_digest=candidate_digest,
                event_observer=event_observer,
                fail_fast=enable_fail_fast_support_evaluation,
                evaluation_counter=candidate_example_evaluation_count)
        else:
            fits = _fits(program, examples, candidate_digest=candidate_digest,
                event_observer=event_observer,
                fail_fast=enable_fail_fast_support_evaluation,
                evaluation_counter=candidate_example_evaluation_count,
                prefix_cache=prefix_cache)
            failure_witnesses = []
        example_evaluations += candidate_example_evaluation_count[0]
        if fits:
            semantic = {
                "schema_version": search_schema,
                "grammar_id": grammar_id,
                "task_digest": task_digest,
                "acquisition_release_digest": release_digest,
                "status": "candidate_found",
                "candidate_program": program,
                "candidate_program_digest": candidate_digest,
                "strategy_id": strategy_id,
                "candidate_programs_enumerated": enumerated,
                "candidate_evaluations": evaluated,
                "candidate_example_evaluations": example_evaluations,
                "support_label_count": len(examples),
                "answer_values_recorded": False,
                "qualification_answers_accessed": False,
                "heldout_answers_accessed": False,
                "authority": False,
                **evaluation_mode_fields,
                **prefix_execution_mode_fields,
                **prefix_execution_fields(),
                **failure_control_fields(),
            }
            return {**semantic, "search_digest": _digest(semantic)}

        if (enable_failure_conflict_pruning and not conflict_budget_exhausted
                and input_type == "text"
                and strategy_id == "double_conditional_rewrite"
                and len(program) == 3):
            suffix_index = rewrite_indexes.get(_digest(program[1]))
            if suffix_index is not None:
                future_rewrites = ordered_rewrites[suffix_index + 1:]
                future_rewrite_digests = ordered_rewrite_digests[
                    suffix_index + 1:]
                for intermediate, expected in failure_witnesses:
                    needed_applications = 1 + len(future_rewrites)
                    if (conflict_partial_operator_applications
                            + needed_applications
                            > max_failure_conflict_partial_operator_applications):
                        conflict_budget_exhausted = True
                        break
                    scoped_rewrites, applicability_checks, partial_apps = (
                        _derive_noop_suffix_conflicts(
                            intermediate=intermediate,
                            predicate=program[2],
                            expected_output=expected,
                            later_suffixes=future_rewrites,
                            later_suffix_digests=future_rewrite_digests,
                            no_op_cache=conflict_noop_cache,
                            cache_stats=conflict_noop_cache_stats))
                    conflict_partial_operator_applications += partial_apps
                    conflict_checks += applicability_checks
                    newly_scoped = [(_digest(program[0]),
                        _digest(later_rewrite), _digest(program[2]))
                        for later_rewrite in scoped_rewrites]
                    if newly_scoped:
                        conflict_explanations += 1
                        conflict_skip.update(newly_scoped)
                        break

    semantic = {
        "schema_version": search_schema,
        "grammar_id": grammar_id,
        "task_digest": task_digest,
        "acquisition_release_digest": release_digest,
        "status": "search_exhausted",
        "candidate_program": None,
        "candidate_program_digest": None,
        "strategy_id": None,
        "candidate_programs_enumerated": enumerated,
        "candidate_evaluations": evaluated,
        "candidate_example_evaluations": example_evaluations,
        "support_label_count": len(examples),
        "answer_values_recorded": False,
        "qualification_answers_accessed": False,
        "heldout_answers_accessed": False,
        "authority": False,
        **evaluation_mode_fields,
        **prefix_execution_mode_fields,
        **prefix_execution_fields(),
        **failure_control_fields(),
    }
    return {**semantic, "search_digest": _digest(semantic)}


def propose_cycle_candidate_pool(*, acquisition_release: Mapping[str, Any],
        maximum_support_fit_candidates: int,
        excluded_candidate_digests: Sequence[str] = (),
        strategy_order: Sequence[str] = DEFAULT_STRATEGY_ORDER,
        max_candidate_evaluations: int = _MAX_CANDIDATE_EVALUATIONS,
        enable_fail_fast_support_evaluation: bool = False,
        library_candidates: Sequence[Mapping[str, Any]] = (),
        event_observer: Callable[[str, Mapping[str, Any]], None] | None = None,
        ) -> dict[str, Any]:
    """Collect a bounded ordered pool of distinct support-fitting programs.

    Unlike repeated calls to :func:`propose_next_cycle_candidate`, this scans
    the candidate grammar once. A pool-limit result is explicitly incomplete;
    a budget-exceeded result discards partial fits so callers cannot mistake a
    budget-truncated prefix for a complete pool. The function sees only the
    released acquisition examples and carries no qualification authority.
    """
    task_digest, release_digest, examples, words, input_type = (
        _validate_acquisition_release(acquisition_release))
    search_schema = (SEARCH_SCHEMA_FAIL_FAST
        if enable_fail_fast_support_evaluation else SEARCH_SCHEMA)
    evaluation_mode_fields = ({} if not enable_fail_fast_support_evaluation
        else {"support_evaluation_mode": "fail_fast"})
    if type(enable_fail_fast_support_evaluation) is not bool:
        raise ValueError("cycle_candidate_fail_fast_control_invalid")
    if (type(maximum_support_fit_candidates) is not int
            or not 1 <= maximum_support_fit_candidates <= 4096
            or not isinstance(strategy_order, Sequence)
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
    if (not isinstance(library_candidates, Sequence)
            or isinstance(library_candidates, (str, bytes, bytearray))):
        raise ValueError("cycle_candidate_library_invalid")
    for candidate in library_candidates:
        if (not isinstance(candidate, Mapping)
                or set(candidate) != {"source_skill_id", "source_skill_digest",
                    "source_task_family_id", "source_context_id",
                    "candidate_program", "candidate_program_digest",
                    "source_qualification_status",
                    "target_applicability_established"}
                or not isinstance(candidate.get("source_skill_id"), str)
                or _ID.fullmatch(candidate["source_skill_id"]) is None
                or not _valid_digest(candidate.get("source_skill_digest"))
                or not isinstance(candidate.get("candidate_program"), list)
                or not candidate["candidate_program"]
                or any(not isinstance(operation, Mapping)
                    for operation in candidate["candidate_program"])
                or not _valid_digest(candidate.get("candidate_program_digest"))
                or candidate["candidate_program_digest"]
                    != _digest(candidate["candidate_program"])
                or candidate.get("source_qualification_status")
                    != "target_validated"
                or candidate.get("target_applicability_established") is not False):
            raise ValueError("cycle_candidate_library_invalid")

    if input_type == "text":
        retained_candidates = (("retained_procedure",
            candidate["candidate_program"]) for candidate in library_candidates)
        candidates = itertools.chain(retained_candidates,
            _candidate_programs(words, strategy_order))
    else:
        candidates = _sequence_candidate_programs(
            words=words, examples=examples, strategy_order=strategy_order,
            library_candidates=library_candidates)
    grammar_id = (TEXT_RETAINED_SEARCH_GRAMMAR
        if input_type == "text" and library_candidates else
        SEARCH_GRAMMAR if input_type == "text" else SEQUENCE_SEARCH_GRAMMAR)

    pool: list[dict[str, Any]] = []
    seen_candidate_digests: set[str] = set()
    enumerated = evaluated = excluded_count = duplicate_count = 0
    example_evaluations = 0
    for strategy_id, program in candidates:
        enumerated += 1
        candidate_digest = _digest(program)
        if candidate_digest in excluded:
            excluded_count += 1
            continue
        if candidate_digest in seen_candidate_digests:
            duplicate_count += 1
            continue
        seen_candidate_digests.add(candidate_digest)
        if evaluated >= max_candidate_evaluations:
            semantic = {
                "schema_version": search_schema,
                "grammar_id": grammar_id,
                "task_digest": task_digest,
                "acquisition_release_digest": release_digest,
                "status": "search_budget_exceeded",
                "maximum_support_fit_candidates":
                    maximum_support_fit_candidates,
                "candidate_pool": [],
                "candidate_pool_complete": False,
                "candidate_programs_enumerated": enumerated,
                "candidate_evaluations": evaluated,
                "candidate_example_evaluations": example_evaluations,
                "excluded_candidate_count": excluded_count,
                "duplicate_candidate_count": duplicate_count,
                "support_label_count": len(examples),
                "answer_values_recorded": False,
                "qualification_answers_accessed": False,
                "heldout_answers_accessed": False,
                "authority": False,
                **evaluation_mode_fields,
            }
            return {**semantic, "search_digest": _digest(semantic)}
        evaluated += 1
        candidate_example_evaluation_count = [0]
        if not _fits(program, examples, candidate_digest=candidate_digest,
                event_observer=event_observer,
                fail_fast=enable_fail_fast_support_evaluation,
                evaluation_counter=candidate_example_evaluation_count):
            example_evaluations += candidate_example_evaluation_count[0]
            continue
        example_evaluations += candidate_example_evaluation_count[0]
        pool.append({"strategy_id": strategy_id,
            "candidate_program": program,
            "candidate_program_digest": candidate_digest})
        if len(pool) == maximum_support_fit_candidates:
            semantic = {
                "schema_version": search_schema,
                "grammar_id": grammar_id,
                "task_digest": task_digest,
                "acquisition_release_digest": release_digest,
                "status": "support_fit_pool_limit_reached",
                "maximum_support_fit_candidates":
                    maximum_support_fit_candidates,
                "candidate_pool": pool,
                "candidate_pool_complete": False,
                "candidate_programs_enumerated": enumerated,
                "candidate_evaluations": evaluated,
                "candidate_example_evaluations": example_evaluations,
                "excluded_candidate_count": excluded_count,
                "duplicate_candidate_count": duplicate_count,
                "support_label_count": len(examples),
                "answer_values_recorded": False,
                "qualification_answers_accessed": False,
                "heldout_answers_accessed": False,
                "authority": False,
                **evaluation_mode_fields,
            }
            return {**semantic, "search_digest": _digest(semantic)}

    semantic = {
        "schema_version": search_schema,
        "grammar_id": grammar_id,
        "task_digest": task_digest,
        "acquisition_release_digest": release_digest,
        "status": "search_exhausted",
        "maximum_support_fit_candidates": maximum_support_fit_candidates,
        "candidate_pool": pool,
        "candidate_pool_complete": True,
        "candidate_programs_enumerated": enumerated,
        "candidate_evaluations": evaluated,
        "candidate_example_evaluations": example_evaluations,
        "excluded_candidate_count": excluded_count,
        "duplicate_candidate_count": duplicate_count,
        "support_label_count": len(examples),
        "answer_values_recorded": False,
        "qualification_answers_accessed": False,
        "heldout_answers_accessed": False,
        "authority": False,
        **evaluation_mode_fields,
    }
    return {**semantic, "search_digest": _digest(semantic)}


def as_program_response(*, search_result: Mapping[str, Any]
        ) -> dict[str, Any]:
    """Convert a proposal to the scorer's candidate-response packet."""
    result_schema = (search_result.get("schema_version")
        if isinstance(search_result, Mapping) else None)
    if (not isinstance(search_result, Mapping)
            or result_schema not in {SEARCH_SCHEMA, SEARCH_SCHEMA_FAIL_FAST,
                SEARCH_SCHEMA_SHARED_PREFIX}
            or (result_schema == SEARCH_SCHEMA_FAIL_FAST
                and search_result.get("support_evaluation_mode") != "fail_fast")
            or (result_schema == SEARCH_SCHEMA_SHARED_PREFIX
                and (search_result.get("support_evaluation_mode")
                        != "fail_fast"
                    or search_result.get("prefix_execution_mode")
                        != "shared_exact_prefix"))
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
