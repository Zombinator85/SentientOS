"""Durable, model-independent epistemic positions over explicit propositions.

Evidence is not belief, belief is not truth, and belief is not authority.  This
module owns records; a cognitive worker may only submit a candidate.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
from datetime import datetime, timezone
from contextlib import contextmanager
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any, Iterator, Mapping, Sequence
from .cognition_retrieval import (
    COGNITION_SEMANTIC_QUERY_VIEW_CHARS,
    COGNITION_SEMANTIC_QUERY_VIEW_OVERLAP_CHARS,
    cognition_query_terms,
    query_anchor_text_view,
)
from .platform_fcntl import fcntl, require_flock
from .private_file_custody import (
    PrivateFileCustodyError, list_bounded_json_names_at, open_private_directory,
    publish_immutable_bytes, read_private_file_at,
)
from .windows_handle_custody import (
    WindowsHandleCustodyError, ensure_private_child_directory,
    observe_private_directory_identity,
    read_regular_files,
)
from .windows_peer_replay_custody import (
    WindowsReplayCustodyError, publish_immutable_replay_bytes,
)

PROPOSITION_SCHEMA = "sentientos.epistemic_proposition:v1"
BINDING_SCHEMA = "sentientos.epistemic_evidence_binding:v1"
BINDING_SCHEMA_V2 = "sentientos.epistemic_evidence_binding:v2"
STATE_SCHEMA_V1 = "sentientos.epistemic_state:v1"
STATE_SCHEMA_V2 = "sentientos.epistemic_state:v2"
STATE_SCHEMA = "sentientos.epistemic_state:v3"
UPDATE_SCHEMA = "sentientos.epistemic_update_event:v1"
CANDIDATE_SCHEMA = "sentientos.epistemic_update_candidate:v2"
LEGACY_CANDIDATE_SCHEMA = "sentientos.epistemic_update_candidate:v1"
CALIBRATION_SCHEMA = "sentientos.epistemic_calibration_event:v1"
COGNITIVE_PROJECTION_SCHEMA_V2 = "sentientos.epistemic_cognitive_projection:v2"
COGNITIVE_PROJECTION_SCHEMA_V3 = "sentientos.epistemic_cognitive_projection:v3"
COGNITIVE_PROJECTION_SCHEMA_V4 = "sentientos.epistemic_cognitive_projection:v4"
COGNITIVE_PROJECTION_SCHEMA_V5 = "sentientos.epistemic_cognitive_projection:v5"
COGNITIVE_PROJECTION_SCHEMA_V6 = "sentientos.epistemic_cognitive_projection:v6"
COGNITIVE_PROJECTION_SCHEMA_V7 = "sentientos.epistemic_cognitive_projection:v7"
COGNITIVE_PROJECTION_SCHEMA_V8 = "sentientos.epistemic_cognitive_projection:v8"
COGNITIVE_PROJECTION_SCHEMA_V9 = "sentientos.epistemic_cognitive_projection:v9"
COGNITIVE_PROJECTION_SCHEMA_V10 = "sentientos.epistemic_cognitive_projection:v10"
COGNITIVE_PACKET_SCHEMA = "sentientos.epistemic_cognitive_packet:v1"
COGNITIVE_PACKET_SCHEMA_V2 = "sentientos.epistemic_cognitive_packet:v2"
COGNITIVE_PACKET_SCHEMA_V3 = "sentientos.epistemic_cognitive_packet:v3"
COGNITIVE_PACKET_SCHEMA_V4 = "sentientos.epistemic_cognitive_packet:v4"
COGNITIVE_PACKET_SCHEMA_V5 = "sentientos.epistemic_cognitive_packet:v5"
COGNITIVE_PACKET_SCHEMA_V6 = "sentientos.epistemic_cognitive_packet:v6"
COGNITIVE_PACKET_SCHEMA_V7 = "sentientos.epistemic_cognitive_packet:v7"
MAX_COGNITIVE_PROJECTION_STATES = 128
MAX_COGNITIVE_PROJECTION_OMISSIONS = 16_384
MAX_COGNITIVE_PROJECTION_PRIORITIES = 512
MAX_COGNITIVE_PROJECTION_CALIBRATIONS_PER_STATE = 16
MAX_COGNITIVE_PROJECTION_UNVERIFIED_CONTEXT_BINDINGS_PER_STATE = 4
EPISTEMIC_CONTEXT_MIN_COSINE_SIMILARITY = 0.25
EMBODIED_LINEAGE_SOURCE_SCHEMA = "sentientos.embodied_prediction_lineage:v1"
EMBODIED_LINEAGE_CONTEXT_POSTURE = "embodied_comparison_report_context_only"
LEGACY_SEMANTIC_CONTEXT_SELECTION_POLICY = (
    "pinned_cpu_semantic_sample_then_token_overlap_recency_binding_id")
SEMANTIC_CONTEXT_SELECTION_POLICY_V2 = (
    "pinned_cpu_semantic_sample_lexical_overlap_then_cosine_desc_floor_0_25_"
    "then_recency_then_binding_id")
SEMANTIC_CONTEXT_SELECTION_POLICY_V9 = (
    "pinned_cpu_semantic_sample_unicode_morphology_short_anchor_overlap_then_"
    "cosine_desc_floor_0_25_then_recency_then_binding_id_invariant_s_and_is_nouns_"
    "stopword_preserving_irregular_s_anchor_exceptions_ie_plural_exceptions_"
    "ves_plural_exceptions:v9")
SEMANTIC_CONTEXT_SELECTION_POLICY_V10 = (
    "pinned_cpu_semantic_sample_unicode_morphology_short_anchor_overlap_then_"
    "cosine_desc_floor_0_25_then_recency_then_binding_id_invariant_s_and_is_nouns_"
    "stopword_preserving_irregular_s_anchor_exceptions_ie_plural_exceptions_"
    "ves_plural_exceptions_long_query_anchor_window:v10")
SEMANTIC_CONTEXT_SELECTION_POLICY_V11 = (
    "pinned_cpu_semantic_sample_unicode_morphology_short_anchor_overlap_then_"
    "cosine_desc_floor_0_25_then_recency_then_binding_id_invariant_s_and_is_nouns_"
    "stopword_preserving_irregular_s_anchor_exceptions_ie_plural_exceptions_"
    "ves_plural_exceptions_long_query_and_candidate_anchor_windows:v11")
SEMANTIC_CONTEXT_SELECTION_POLICY = (
    "pinned_cpu_semantic_sample_unicode_morphology_short_anchor_overlap_then_"
    "cosine_desc_floor_0_25_then_recency_then_binding_id_invariant_s_and_is_nouns_"
    "stopword_preserving_irregular_s_anchor_exceptions_ie_plural_exceptions_"
    "ves_plural_exceptions_long_query_candidate_windows_and_token_preflight:v12")
_PREVIOUS_SEMANTIC_CONTEXT_SELECTION_POLICY = (
    "pinned_cpu_semantic_sample_unicode_morphology_short_anchor_overlap_then_"
    "cosine_desc_floor_0_25_then_recency_then_binding_id_invariant_s_and_is_nouns_"
    "stopword_preserving_irregular_s_anchor_exceptions_ie_plural_exceptions:v8")
_OLDER_SEMANTIC_CONTEXT_SELECTION_POLICY = (
    "pinned_cpu_semantic_sample_unicode_morphology_short_anchor_overlap_then_"
    "cosine_desc_floor_0_25_then_recency_then_binding_id_invariant_s_and_is_nouns_"
    "stopword_preserving_irregular_s_anchor_exceptions:v7")
_OLDEST_SEMANTIC_CONTEXT_SELECTION_POLICY = (
    "pinned_cpu_semantic_sample_unicode_morphology_short_anchor_overlap_then_"
    "cosine_desc_floor_0_25_then_recency_then_binding_id_invariant_s_and_is_nouns:v6")
_OLDESTEST_SEMANTIC_CONTEXT_SELECTION_POLICY = (
    "pinned_cpu_semantic_sample_unicode_morphology_short_anchor_overlap_then_"
    "cosine_desc_floor_0_25_then_recency_then_binding_id_invariant_s_and_is_nouns:v5")
_OLDESTESTEST_SEMANTIC_CONTEXT_SELECTION_POLICY = (
    "pinned_cpu_semantic_sample_unicode_morphology_short_anchor_overlap_then_"
    "cosine_desc_floor_0_25_then_recency_then_binding_id_invariant_s_nouns:v4")
_OLDESTESTESTEST_SEMANTIC_CONTEXT_SELECTION_POLICY = (
    "pinned_cpu_semantic_sample_unicode_morphology_short_anchor_overlap_then_"
    "cosine_desc_floor_0_25_then_recency_then_binding_id:v3")
LEGACY_LEXICAL_CONTEXT_SELECTION_POLICY = (
    "query_token_overlap_then_recency_then_binding_id")
LEXICAL_CONTEXT_SELECTION_POLICY = (
    "unicode_morphology_short_anchor_query_token_overlap_then_recency_"
    "then_binding_id_invariant_s_and_is_nouns_stopword_preserving_"
    "irregular_s_anchor_exceptions_ie_plural_exceptions_ves_plural_exceptions:v8")
_PREVIOUS_LEXICAL_CONTEXT_SELECTION_POLICY = (
    "unicode_morphology_short_anchor_query_token_overlap_then_recency_"
    "then_binding_id_invariant_s_and_is_nouns_stopword_preserving_"
    "irregular_s_anchor_exceptions_ie_plural_exceptions:v7")
_OLDER_LEXICAL_CONTEXT_SELECTION_POLICY = (
    "unicode_morphology_short_anchor_query_token_overlap_then_recency_"
    "then_binding_id_invariant_s_and_is_nouns_stopword_preserving_"
    "irregular_s_anchor_exceptions:v6")
_OLDEST_LEXICAL_CONTEXT_SELECTION_POLICY = (
    "unicode_morphology_short_anchor_query_token_overlap_then_recency_"
    "then_binding_id_invariant_s_and_is_nouns:v5")
_OLDESTEST_LEXICAL_CONTEXT_SELECTION_POLICY = (
    "unicode_morphology_short_anchor_query_token_overlap_then_recency_"
    "then_binding_id_invariant_s_and_is_nouns:v4")
_OLDESTESTEST_LEXICAL_CONTEXT_SELECTION_POLICY = (
    "unicode_morphology_short_anchor_query_token_overlap_then_recency_"
    "then_binding_id_invariant_s_nouns:v3")
_OLDESTESTESTEST_LEXICAL_CONTEXT_SELECTION_POLICY = (
    "unicode_morphology_short_anchor_query_token_overlap_then_recency_"
    "then_binding_id:v2")
SEMANTIC_CONTEXT_SELECTION_POLICY_IDS = frozenset({
    LEGACY_SEMANTIC_CONTEXT_SELECTION_POLICY,
    SEMANTIC_CONTEXT_SELECTION_POLICY_V2,
    SEMANTIC_CONTEXT_SELECTION_POLICY_V9,
    _PREVIOUS_SEMANTIC_CONTEXT_SELECTION_POLICY,
    _OLDER_SEMANTIC_CONTEXT_SELECTION_POLICY,
    _OLDEST_SEMANTIC_CONTEXT_SELECTION_POLICY,
    _OLDESTEST_SEMANTIC_CONTEXT_SELECTION_POLICY,
    _OLDESTESTEST_SEMANTIC_CONTEXT_SELECTION_POLICY,
    _OLDESTESTESTEST_SEMANTIC_CONTEXT_SELECTION_POLICY,
    SEMANTIC_CONTEXT_SELECTION_POLICY_V10,
    SEMANTIC_CONTEXT_SELECTION_POLICY_V11,
    SEMANTIC_CONTEXT_SELECTION_POLICY,
})
LEXICAL_CONTEXT_SELECTION_POLICY_IDS = frozenset({
    LEGACY_LEXICAL_CONTEXT_SELECTION_POLICY,
    _PREVIOUS_LEXICAL_CONTEXT_SELECTION_POLICY,
    _OLDER_LEXICAL_CONTEXT_SELECTION_POLICY,
    _OLDEST_LEXICAL_CONTEXT_SELECTION_POLICY,
    _OLDESTEST_LEXICAL_CONTEXT_SELECTION_POLICY,
    _OLDESTESTEST_LEXICAL_CONTEXT_SELECTION_POLICY,
    _OLDESTESTESTEST_LEXICAL_CONTEXT_SELECTION_POLICY,
    LEXICAL_CONTEXT_SELECTION_POLICY,
})
ALL_CONTEXT_SELECTION_POLICY_IDS = (
    SEMANTIC_CONTEXT_SELECTION_POLICY_IDS
    | LEXICAL_CONTEXT_SELECTION_POLICY_IDS
    | {"recency_then_binding_id"})
MAX_COGNITIVE_PROJECTION_UPDATE_CANDIDATES_PER_STATE = 2
_COGNITIVE_CORRECTION_REASONS = frozenset({
    "evidence_withdrawal", "contradiction_arrival",
    "duplicate_evidence_correction", "dependency_correction",
    "source_reliability_revision", "proposition_refinement",
    "update_rule_correction", "calibration_outcome",
    "operator_error_correction",
})
PROPOSITION_CLASSES = frozenset({"descriptive", "predictive", "causal_hypothesis", "capability", "environmental", "relational", "system_hypothesis"})
RELATIONS = frozenset({"refines", "narrows", "broadens", "supersedes", "contradicts", "related_to"})
EVIDENCE_RELATIONS = frozenset({"supports", "contradicts", "undercuts", "contextualizes", "resolves", "predictive_outcome", "reliability_evidence"})
DEPENDENCIES = frozenset({"same_source_derivation", "shared_upstream_evidence", "repeated_observation", "independently_sourced_observation", "duplicate_alias", "unknown_dependency"})
STANCES = frozenset({"unknown", "suspended", "provisionally_supported", "supported", "contested", "provisionally_contradicted", "contradicted", "superseded"})
UPDATE_REASONS = frozenset({"initialization", "new_evidence", "evidence_withdrawal", "contradiction_arrival", "duplicate_evidence_correction", "dependency_correction", "source_reliability_revision", "proposition_refinement", "update_rule_correction", "calibration_outcome", "operator_error_correction"})
CALIBRATION_RESULTS = frozenset({"supported", "contradicted", "inconclusive"})
FALSE_AUTHORITY = {"policy": False, "goal": False, "permission": False, "effect_admission": False, "adoption": False, "memory_retention": False, "truth_oracle": False}
RECORD_COLLECTIONS = frozenset({"propositions", "bindings", "states", "updates", "relations", "calibrations", "transactions"})
MAX_EPISTEMIC_RECORD_BYTES = 1_048_576
MAX_EPISTEMIC_RECORDS_PER_COLLECTION = 65_536
MAX_EPISTEMIC_COLLECTION_BYTES = 67_108_864
MAX_EPISTEMIC_COGNITIVE_PROJECTION_BYTES = 4_194_304
def _epistemic_query_terms(text: str) -> set[str]:
    # Underscores delimit machine-authored predicate names such as
    # ``reports_temperature``; use the shared Unicode-aware tokenizer so
    # natural-language, negation, and machine-authored terms share normalization.
    # The shared negation marker remains lexical; query wording alone does not
    # determine the polarity of a structured proposition.
    return cognition_query_terms(text)


def _question_relevant_proposition_ids(propositions: Mapping[str, Any], *,
        query: str | None, limit: int,
        candidate_rationales_by_proposition: Mapping[str, Sequence[str]] | None = None,
        excluded_proposition_ids: set[str] | frozenset[str] = frozenset()
        ) -> tuple[str, ...]:
    """Rank propositions by overlap with the question and retained rationales.

    Candidate rationale is only a low-weight retrieval hint. It does not
    upgrade a proposal into evidence, truth, or authority.
    """
    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 0:
        raise EpistemicStateError("epistemic_projection_query_bound_invalid")
    query_terms = _epistemic_query_terms(query) if isinstance(query, str) else set()
    if not query_terms:
        return ()
    ranked: list[tuple[int, str]] = []
    weighted_fields = (
        ("subject", 3), ("predicate", 3), ("object_value", 2),
        ("qualifiers", 2), ("temporal_scope", 2),
        ("context_scope", 2), ("statement", 1),
    )
    for proposition_id, proposition in propositions.items():
        if (proposition_id in excluded_proposition_ids
                or not isinstance(proposition, EpistemicProposition)):
            continue
        term_weights: dict[str, int] = {}
        for field, weight in weighted_fields:
            field_terms = query_terms & _epistemic_query_terms(json.dumps(
                getattr(proposition, field), sort_keys=True,
                separators=(",", ":"), ensure_ascii=False))
            for term in field_terms:
                term_weights[term] = max(term_weights.get(term, 0), weight)
        for rationale in (candidate_rationales_by_proposition or {}).get(
                proposition_id, ()):
            if isinstance(rationale, str):
                for term in query_terms & _epistemic_query_terms(rationale):
                    term_weights[term] = max(term_weights.get(term, 0), 1)
        relevance = sum(term_weights.values())
        if relevance:
            ranked.append((relevance, proposition_id))
    ranked.sort(key=lambda item: (-item[0], item[1]))
    return tuple(proposition_id for _, proposition_id in ranked[:limit])


def _projection_priority_buckets(propositions: Mapping[str, Any], *,
        available_proposition_ids: set[str],
        prioritized_proposition_ids: Sequence[str], query: str | None,
        cited_proposition_ids: Sequence[str] = (),
        limit: int,
        candidate_rationales_by_proposition: Mapping[str, Sequence[str]] | None = None
        ) -> tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
    """Return disjoint explicit, query, and cited priority buckets."""
    active_explicit = tuple(item for item in prioritized_proposition_ids
        if item in available_proposition_ids)
    eligible_propositions = {proposition_id: proposition
        for proposition_id, proposition in propositions.items()
        if proposition_id in available_proposition_ids}
    remaining_slots = max(0, limit - len(active_explicit))
    active_query = _question_relevant_proposition_ids(eligible_propositions,
        query=query, limit=remaining_slots,
        candidate_rationales_by_proposition=candidate_rationales_by_proposition,
        excluded_proposition_ids=set(active_explicit))
    active_query = tuple(item for item in active_query
        if item not in active_explicit)
    preceding = active_explicit + active_query
    remaining_slots = max(0, limit - len(preceding))
    active_cited = tuple(item for item in cited_proposition_ids
        if item in available_proposition_ids and item not in preceding)[:remaining_slots]
    return active_explicit, active_query, active_cited


def _projection_priority_ids(propositions: Mapping[str, Any], *,
        available_proposition_ids: set[str],
        prioritized_proposition_ids: Sequence[str], query: str | None,
        cited_proposition_ids: Sequence[str] = (), limit: int,
        candidate_rationales_by_proposition: Mapping[str, Sequence[str]] | None = None
        ) -> tuple[str, ...]:
    """Compatibility view that flattens the explicit/query/cited priority buckets."""
    return tuple(item for bucket in _projection_priority_buckets(
        propositions, available_proposition_ids=available_proposition_ids,
        prioritized_proposition_ids=prioritized_proposition_ids, query=query,
        cited_proposition_ids=cited_proposition_ids, limit=limit,
        candidate_rationales_by_proposition=candidate_rationales_by_proposition)
        for item in bucket)


def _retained_update_candidate_rows(
        candidate_rows: Sequence[Mapping[str, Any]]) -> tuple[Mapping[str, Any], ...]:
    """Apply the projection's bounded candidate-history retention policy."""
    ordered = sorted(candidate_rows, key=lambda item: (
        item["generation"], item["event_id"]))
    if len(ordered) <= MAX_COGNITIVE_PROJECTION_UPDATE_CANDIDATES_PER_STATE:
        return tuple(ordered)
    correction_candidates = [item for item in ordered
        if item["candidate"]["reason"] in _COGNITIVE_CORRECTION_REASONS]
    preferred = correction_candidates[-1:] if correction_candidates else []
    other_candidates = [item for item in ordered if item not in preferred]
    newest_other = other_candidates[-1:] if other_candidates else []
    return tuple(sorted((preferred + newest_other)[-
        MAX_COGNITIVE_PROJECTION_UPDATE_CANDIDATES_PER_STATE:],
        key=lambda item: (item["generation"], item["event_id"])))


def _proposition_priorities_from_state_citations(
        states: Sequence[EpistemicState], prioritized_state_ids: Sequence[str]
        ) -> tuple[str, ...]:
    """Resolve cited generations to unique proposition lineages in citation order."""
    proposition_by_state_id = {state.state_id: state.proposition_id for state in states}
    return tuple(dict.fromkeys(proposition_by_state_id[state_id]
        for state_id in prioritized_state_ids if state_id in proposition_by_state_id))


class EpistemicStateError(ValueError):
    """Fail-closed identity, history, or admission error."""


def canonical_bytes(value: Any) -> bytes:
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (OverflowError, RecursionError, TypeError, UnicodeEncodeError, ValueError) as exc:
        raise EpistemicStateError("epistemic_payload_not_canonical") from exc


def digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(canonical_bytes(value)).hexdigest()


def _identity(prefix: str, payload: Mapping[str, Any]) -> tuple[str, str]:
    dg = digest(payload)
    return f"{prefix}:{dg[7:31]}", dg


def _valid_identity(value: Any, prefix: str) -> bool:
    marker = prefix + ":"
    return (isinstance(value, str) and len(value) == len(marker) + 24
            and value.startswith(marker)
            and all(character in "0123456789abcdef" for character in value[len(marker):]))


def _has_false_authority(value: Any) -> bool:
    """Require literal false flags; integers must not pass through equality."""
    return (isinstance(value, Mapping)
        and set(value) == set(FALSE_AUTHORITY)
        and all(type(value[key]) is bool and value[key] is False
            for key in FALSE_AUTHORITY))


def _authority(value: Mapping[str, bool]) -> None:
    if not _has_false_authority(value):
        raise EpistemicStateError("epistemic_authority_must_be_all_false")


def _validate_confidence_payload(value: Any) -> None:
    """Keep persisted confidence absent or explicitly structured as an object.

    Confidence semantics remain caller-owned and non-canonical; this boundary
    only enforces the declared storage shape before the value reaches cognition.
    """
    if value is None:
        return
    if not isinstance(value, Mapping):
        raise EpistemicStateError("epistemic_confidence_payload_invalid")
    try:
        encoded = canonical_bytes(dict(value))
    except EpistemicStateError as exc:
        raise EpistemicStateError("epistemic_confidence_payload_invalid") from exc
    if len(encoded) > MAX_EPISTEMIC_RECORD_BYTES:
        raise EpistemicStateError("epistemic_confidence_payload_invalid")
    pending = [value]
    visited: set[int] = set()
    while pending:
        item = pending.pop()
        if isinstance(item, Mapping):
            if id(item) in visited:
                continue
            visited.add(id(item))
            if any(not isinstance(key, str) for key in item):
                raise EpistemicStateError("epistemic_confidence_payload_invalid")
            pending.extend(item.values())
        elif isinstance(item, (list, tuple)):
            if id(item) in visited:
                continue
            visited.add(id(item))
            pending.extend(item)


def _aware_instant(value: Any) -> datetime:
    """Parse a bounded ISO timestamp whose offset identifies an actual instant."""
    if not isinstance(value, str) or not value or len(value) > 128 or value.endswith("-00:00"):
        raise ValueError("timestamp_not_aware")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("timestamp_not_aware") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("timestamp_not_aware")
    return parsed


@dataclass(frozen=True)
class EpistemicProposition:
    proposition_id: str; proposition_digest: str; namespace: str; subject: str; predicate: str
    object_value: Any; polarity: str; qualifiers: Mapping[str, Any]; temporal_scope: Mapping[str, Any]
    context_scope: Mapping[str, Any]; proposition_class: str; statement: str | None = None
    schema_version: str = PROPOSITION_SCHEMA

    def semantic_key(self) -> dict[str, Any]:
        return {"schema_version": self.schema_version, "namespace": self.namespace, "subject": self.subject,
                "predicate": self.predicate, "object_value": self.object_value, "polarity": self.polarity,
                "qualifiers": self.qualifiers, "temporal_scope": self.temporal_scope,
                "context_scope": self.context_scope, "proposition_class": self.proposition_class}


def make_proposition(**kwargs: Any) -> EpistemicProposition:
    raw = EpistemicProposition("", "", **kwargs)
    if (raw.schema_version != PROPOSITION_SCHEMA
            or not isinstance(raw.proposition_class, str)
            or raw.proposition_class not in PROPOSITION_CLASSES
            or not isinstance(raw.polarity, str)
            or raw.polarity not in {"positive", "negative"}
            or any(not isinstance(value, str) or not value.strip()
                for value in (raw.namespace, raw.subject, raw.predicate))
            or not isinstance(raw.qualifiers, Mapping)
            or not isinstance(raw.temporal_scope, Mapping)
            or not isinstance(raw.context_scope, Mapping)
            or (raw.statement is not None and not isinstance(raw.statement, str))):
        raise EpistemicStateError("proposition_shape_invalid")
    pid, dg = _identity("proposition", raw.semantic_key())
    proposition = replace(raw, proposition_id=pid, proposition_digest=dg)
    if len(canonical_bytes(asdict(proposition))) > MAX_EPISTEMIC_RECORD_BYTES:
        raise EpistemicStateError("epistemic_record_size_limit_exceeded")
    return proposition


@dataclass(frozen=True)
class PropositionRelation:
    source_proposition_id: str; target_proposition_id: str; relation: str; recorded_at: str


def _validated_proposition_relation(
        value: PropositionRelation | Mapping[str, Any]) -> PropositionRelation:
    try:
        relation = (value if isinstance(value, PropositionRelation)
            else PropositionRelation(**value))
    except (TypeError, KeyError) as exc:
        raise EpistemicStateError("proposition_relation_invalid") from exc
    if (not _valid_identity(relation.source_proposition_id, "proposition")
            or not _valid_identity(relation.target_proposition_id,
                "proposition")
            or not isinstance(relation.relation, str)
            or relation.relation not in RELATIONS
            or relation.source_proposition_id ==
                relation.target_proposition_id):
        raise EpistemicStateError("proposition_relation_invalid")
    try:
        _aware_instant(relation.recorded_at)
    except (TypeError, ValueError) as exc:
        raise EpistemicStateError("proposition_relation_invalid") from exc
    return relation


@dataclass(frozen=True)
class EvidenceBinding:
    binding_id: str; binding_digest: str; proposition_id: str; source_artifact_id: str
    source_digest: str; source_schema: str; source_class: str; observation_time: str
    evidence_relation: str; dependency_kind: str; dependency_group: str | None
    upstream_binding_ids: tuple[str, ...]; freshness: str; reliability_posture: str
    withdrawn: bool = False; superseded_by: str | None = None; authority: Mapping[str, bool] = None  # type: ignore[assignment]
    schema_version: str = BINDING_SCHEMA
    unverified_context_text: str | None = None

    def payload(self) -> dict[str, Any]:
        value = asdict(self); value.pop("binding_id"); value.pop("binding_digest")
        if self.schema_version == BINDING_SCHEMA:
            value.pop("unverified_context_text")
        return value

    def record(self) -> dict[str, Any]:
        value = asdict(self)
        if self.schema_version == BINDING_SCHEMA:
            value.pop("unverified_context_text")
        return value


def _is_undated_context_binding(binding: EvidenceBinding) -> bool:
    return (binding.observation_time == "undated"
        and binding.evidence_relation == "contextualizes"
        and binding.dependency_kind == "unknown_dependency"
        and binding.dependency_group is None
        and not binding.upstream_binding_ids
        and binding.freshness == "unknown"
        and _has_false_authority(binding.authority))


def _observation_time_order_key(value: str) -> tuple[int, datetime]:
    """Order unknown times before dated evidence without fabricating chronology."""
    if value == "undated":
        return (0, datetime.min.replace(tzinfo=timezone.utc))
    return (1, _aware_instant(value).astimezone(timezone.utc))


def make_evidence_binding(**kwargs: Any) -> EvidenceBinding:
    kwargs.setdefault("authority", dict(FALSE_AUTHORITY))
    if (kwargs.get("unverified_context_text") is not None
            and "schema_version" not in kwargs):
        kwargs["schema_version"] = BINDING_SCHEMA_V2
    raw = EvidenceBinding("", "", **kwargs)
    if (not _valid_identity(raw.proposition_id, "proposition")
            or not isinstance(raw.source_artifact_id, str)
            or not 1 <= len(raw.source_artifact_id) <= 256
            or not isinstance(raw.source_digest, str)
            or re.fullmatch(r"sha256:[0-9a-f]{64}", raw.source_digest) is None
            or not isinstance(raw.source_schema, str)
            or not 1 <= len(raw.source_schema) <= 256
            or not isinstance(raw.source_class, str)
            or not 1 <= len(raw.source_class) <= 128
            or not isinstance(raw.evidence_relation, str)
            or raw.evidence_relation not in EVIDENCE_RELATIONS
            or not isinstance(raw.dependency_kind, str)
            or raw.dependency_kind not in DEPENDENCIES
            or not isinstance(raw.freshness, str)
            or raw.freshness not in {"current", "stale", "unknown"}
            or not isinstance(raw.reliability_posture, str)
            or not 1 <= len(raw.reliability_posture) <= 128
            or type(raw.withdrawn) is not bool
            or (raw.superseded_by is not None
                and not _valid_identity(raw.superseded_by, "evidence"))):
        raise EpistemicStateError("evidence_binding_shape_invalid")
    if not _is_undated_context_binding(raw):
        try:
            _aware_instant(raw.observation_time)
        except ValueError as exc:
            raise EpistemicStateError("evidence_binding_observation_time_invalid") from exc
    group = raw.dependency_group
    if group is not None:
        try:
            group_bytes = len(group.encode("utf-8")) if isinstance(group, str) else 1025
        except UnicodeEncodeError:
            group_bytes = 1025
        if (not isinstance(group, str) or not group or group != group.strip()
                or len(group) > 256 or group_bytes > 1024):
            raise EpistemicStateError("evidence_dependency_group_invalid")
    if (not isinstance(raw.upstream_binding_ids, (list, tuple))
            or any(not _valid_identity(item, "evidence") for item in raw.upstream_binding_ids)
            or len(raw.upstream_binding_ids) != len(set(raw.upstream_binding_ids))
            or raw.binding_id in raw.upstream_binding_ids):
        raise EpistemicStateError("evidence_binding_upstream_shape_invalid")
    if (raw.dependency_kind in {"same_source_derivation", "shared_upstream_evidence", "duplicate_alias"}
            and not raw.upstream_binding_ids):
        raise EpistemicStateError("evidence_dependency_missing_upstream")
    _authority(raw.authority)
    operator_context_only = (raw.source_class == "operator_input"
        and raw.source_schema == "sentientos.local_operator_feedback:v5"
        and raw.evidence_relation == "contextualizes"
        and raw.dependency_kind == "unknown_dependency"
        and raw.reliability_posture == "operator_assertion_unverified_context_only"
        and _has_false_authority(raw.authority))
    embodied_lineage_context_only = _is_embodied_lineage_context(raw)
    context_only = operator_context_only or embodied_lineage_context_only
    if raw.schema_version == BINDING_SCHEMA:
        if raw.unverified_context_text is not None:
            raise EpistemicStateError("evidence_binding_context_text_schema_mismatch")
    elif raw.schema_version == BINDING_SCHEMA_V2:
        text = raw.unverified_context_text
        if (not context_only or not isinstance(text, str) or not text.strip()
                or text != text.strip() or len(text) > 800
                or len(text.encode("utf-8")) > 2048):
            raise EpistemicStateError("evidence_binding_context_text_invalid")
    else:
        raise EpistemicStateError("evidence_binding_schema_unsupported")
    bid, dg = _identity("evidence", raw.payload())
    return replace(raw, binding_id=bid, binding_digest=dg)


def _is_embodied_lineage_context(binding: EvidenceBinding) -> bool:
    return (binding.schema_version == BINDING_SCHEMA_V2
        and binding.source_schema == EMBODIED_LINEAGE_SOURCE_SCHEMA
        and re.fullmatch(r"embodied-prediction-lineage:[0-9a-f]{24}",
            binding.source_artifact_id) is not None
        and binding.source_artifact_id == (
            "embodied-prediction-lineage:" + binding.source_digest[7:31])
        and binding.evidence_relation == "contextualizes"
        and binding.dependency_kind == "unknown_dependency"
        and binding.dependency_group is None and not binding.upstream_binding_ids
        and binding.freshness == "unknown"
        and binding.reliability_posture == EMBODIED_LINEAGE_CONTEXT_POSTURE
        and _has_false_authority(binding.authority)
        and _valid_embodied_lineage_context_text(
            binding.unverified_context_text))


def _valid_embodied_lineage_context_text(value: Any) -> bool:
    if not isinstance(value, str) or value.strip() != value:
        return False
    match = re.fullmatch(
        r"Embodied consequence attribution reports classification "
        r"(?P<classification>[a-z][a-z0-9_]{0,63}); its comparison record "
        r"reports counts: satisfied=(?P<satisfied>0|[1-9][0-9]{0,1}), "
        r"contradicted=(?P<contradicted>0|[1-9][0-9]{0,1}), "
        r"missing=(?P<missing>0|[1-9][0-9]{0,1}), "
        r"indeterminate=(?P<indeterminate>0|[1-9][0-9]{0,1})\. "
        r"The adapter did not independently recompute the classification "
        r"or counts; this is context, not established truth, observer "
        r"independence, or causation\.", value)
    if match is None:
        return False
    counts = tuple(int(match.group(field)) for field in (
        "satisfied", "contradicted", "missing", "indeterminate"))
    return all(count <= 64 for count in counts) and sum(counts) <= 64


def _binding_supports_position(binding: EvidenceBinding | Mapping[str, Any]) -> bool:
    if isinstance(binding, Mapping):
        relation = binding.get("evidence_relation")
        reliability = binding.get("reliability_posture")
    else:
        relation = binding.evidence_relation
        reliability = binding.reliability_posture
    return (relation == "supports"
        or (relation == "predictive_outcome" and reliability == "supports"))


def _binding_contradicts_position(binding: EvidenceBinding | Mapping[str, Any]) -> bool:
    if isinstance(binding, Mapping):
        relation = binding.get("evidence_relation")
        reliability = binding.get("reliability_posture")
    else:
        relation = binding.evidence_relation
        reliability = binding.reliability_posture
    return (relation == "contradicts"
        or (relation == "predictive_outcome" and reliability == "contradicts"))


def _legacy_binding_supports_position(binding: EvidenceBinding) -> bool:
    """Preserve v1 state identity semantics for restart verification only."""
    return (binding.evidence_relation == "supports"
        or binding.reliability_posture == "supports")


def _legacy_binding_contradicts_position(binding: EvidenceBinding) -> bool:
    """Preserve v1 state identity semantics for restart verification only."""
    return (binding.evidence_relation == "contradicts"
        or binding.reliability_posture == "contradicts")


def evidence_posture(bindings: Sequence[EvidenceBinding], *,
        dependency_catalog: Sequence[EvidenceBinding] | None = None
        ) -> Mapping[str, Any]:
    """Summarize stance evidence; corroboration counts only current bindings."""
    active = [b for b in bindings if not b.withdrawn]
    support = [b for b in active if _binding_supports_position(b)]
    contradiction = [b for b in active if _binding_contradicts_position(b)]
    if not active: posture = "evidence_withdrawn" if bindings else "no_evidence"
    elif all(b.freshness == "stale" for b in active): posture = "all_evidence_stale"
    elif support and contradiction: posture = "mixed"
    elif support: posture = "support_only"
    elif contradiction: posture = "contradiction_only"
    else: posture = "context_only"
    unresolved = any(b.dependency_kind == "unknown_dependency" for b in active)
    parents: dict[tuple[str, ...], tuple[str, ...]] = {}
    sizes: dict[tuple[str, ...], int] = {}

    def find(key: tuple[str, ...]) -> tuple[str, ...]:
        parents.setdefault(key, key)
        sizes.setdefault(key, 1)
        root = key
        while parents[root] != root:
            root = parents[root]
        while key != root:
            parent = parents[key]
            parents[key] = root
            key = parent
        return root

    def join(left: tuple[str, ...], right: tuple[str, ...]) -> None:
        left_root, right_root = find(left), find(right)
        if left_root != right_root:
            if sizes[left_root] < sizes[right_root]:
                left_root, right_root = right_root, left_root
            parents[right_root] = left_root
            sizes[left_root] += sizes[right_root]

    source_keys: set[tuple[str, ...]] = set()
    for binding in active:
        if (binding.dependency_kind != "independently_sourced_observation"
                or binding.freshness != "current"
                or not (_binding_supports_position(binding)
                    or _binding_contradicts_position(binding))):
            continue
        source_key = ("source", binding.source_class, binding.source_schema,
            binding.source_artifact_id)
        source_keys.add(source_key)
        join(source_key, ("binding", binding.binding_id))
        group_key = ("dependency_group", binding.dependency_group) \
            if binding.dependency_group is not None else source_key
        join(source_key, group_key)
    catalog = bindings if dependency_catalog is None else dependency_catalog
    by_binding_id = {binding.binding_id: binding for binding in catalog}
    pending = [binding.binding_id for binding in active]
    visited: set[str] = set()
    while pending:
        binding_id = pending.pop()
        if binding_id in visited:
            continue
        visited.add(binding_id)
        binding = by_binding_id.get(binding_id)
        if binding is None:
            continue
        binding_key = ("binding", binding_id)
        for upstream_id in binding.upstream_binding_ids:
            join(binding_key, ("binding", upstream_id))
            if upstream_id in by_binding_id:
                pending.append(upstream_id)
    independent = {find(key) for key in source_keys}
    return {"posture": posture, "dependency_unresolved": unresolved,
            "insufficient_independent_evidence": len(independent) < 2, "record_count": len(bindings),
            "active_count": len(active), "independent_group_count": len(independent)}


@dataclass(frozen=True)
class EpistemicState:
    state_id: str; state_digest: str; proposition_id: str; generation: int
    predecessor_state_digest: str | None; stance: str; confidence: Mapping[str, Any] | None
    evidence_set_digest: str; support_binding_ids: tuple[str, ...]; contradiction_binding_ids: tuple[str, ...]
    dependency_unresolved: bool; freshness: str; last_update_event_id: str | None
    update_rule_id: str; created_at: str; updated_at: str; authority: Mapping[str, bool]
    schema_version: str = STATE_SCHEMA

    def payload(self) -> dict[str, Any]:
        value = asdict(self); value.pop("state_id"); value.pop("state_digest"); return value


@dataclass(frozen=True)
class EpistemicCognitiveProjection:
    """Prior-only fourth substrate; never a World-State fact."""
    projection_id: str; projection_digest: str; source_tick: int
    proposition_ids: tuple[str, ...]; state_ids: tuple[str, ...]
    state_digests: tuple[str, ...]; generations: tuple[int, ...]
    evidence_set_digests: tuple[str, ...]; states: tuple[Mapping[str, Any], ...]
    evidence_only: bool = False; prior_position_only: bool = True
    current_truth: bool = False; authority: bool = False; policy: bool = False; goal: bool = False


@dataclass(frozen=True)
class MeaningBearingEpistemicCognitiveProjection(EpistemicCognitiveProjection):
    """Versioned prior projection with canonical definitions and evidence joins."""
    schema_version: str = COGNITIVE_PROJECTION_SCHEMA_V2
    current_tick: int = 0
    propositions: tuple[Mapping[str, Any], ...] = ()
    active_evidence_bindings: tuple[tuple[Mapping[str, Any], ...], ...] = ()
    removed_evidence_bindings: tuple[tuple[Mapping[str, Any], ...], ...] = ()
    update_events: tuple[tuple[Mapping[str, Any], ...], ...] = ()
    omission_manifest: Mapping[str, Any] | None = None
    calibration_histories: tuple[Mapping[str, Any], ...] = ()
    unverified_context_evidence: tuple[Mapping[str, Any], ...] = ()
    proposition_relations: tuple[Mapping[str, Any], ...] = ()
    update_candidate_histories: tuple[Mapping[str, Any], ...] = ()


def make_cognitive_projection(states: Sequence[EpistemicState], *, source_tick: int, current_tick: int,
                              propositions: Sequence[Mapping[str, Any]] | None = None,
                              active_evidence_bindings: Sequence[Sequence[Mapping[str, Any]]] | None = None,
                              removed_evidence_bindings: Sequence[Sequence[Mapping[str, Any]]] | None = None,
                              update_events: Sequence[Sequence[Mapping[str, Any]]] | None = None,
                              omission_manifest: Mapping[str, Any] | None = None,
                              calibration_histories: Sequence[Mapping[str, Any]] | None = None,
                              unverified_context_evidence: Sequence[Mapping[str, Any]] | None = None,
                              proposition_relations: Sequence[Mapping[str, Any]] | None = None,
                              update_candidate_histories: Sequence[Mapping[str, Any]] | None = None,
                              ) -> EpistemicCognitiveProjection:
    if source_tick >= current_tick: raise EpistemicStateError("same_tick_epistemic_state_forbidden")
    state_order = tuple(sorted(range(len(states)),
        key=lambda index: states[index].proposition_id))
    ordered=tuple(states[index] for index in state_order); payload={"source_tick":source_tick,
        "proposition_ids":tuple(x.proposition_id for x in ordered),"state_ids":tuple(x.state_id for x in ordered),
        "state_digests":tuple(x.state_digest for x in ordered),"generations":tuple(x.generation for x in ordered),
        "evidence_set_digests":tuple(x.evidence_set_digest for x in ordered),"states":tuple(asdict(x) for x in ordered),
        "evidence_only":False,"prior_position_only":True,"current_truth":False,"authority":False,"policy":False,"goal":False}
    pid,pdg=_identity("epistemic-projection",payload)
    proposition_ids = tuple(x.proposition_id for x in ordered)
    state_ids = tuple(x.state_id for x in ordered)
    state_digests = tuple(x.state_digest for x in ordered)
    generations = tuple(x.generation for x in ordered)
    evidence_set_digests = tuple(x.evidence_set_digest for x in ordered)
    state_rows: tuple[Mapping[str, Any], ...] = tuple(asdict(x) for x in ordered)
    if all(value is None for value in (propositions, active_evidence_bindings,
            removed_evidence_bindings, update_events, calibration_histories,
            unverified_context_evidence)):
        return EpistemicCognitiveProjection(projection_id=pid, projection_digest=pdg,
            source_tick=source_tick, proposition_ids=proposition_ids,
            state_ids=state_ids, state_digests=state_digests,
            generations=generations, evidence_set_digests=evidence_set_digests,
            states=state_rows)
    if (propositions is None or active_evidence_bindings is None
            or removed_evidence_bindings is None or update_events is None):
        raise EpistemicStateError("epistemic_semantic_projection_incomplete")
    if (len(propositions) != len(states)
            or len(active_evidence_bindings) != len(states)
            or len(removed_evidence_bindings) != len(states)
            or len(update_events) != len(states)):
        raise EpistemicStateError("epistemic_semantic_projection_pairing_invalid")
    if calibration_histories is not None and len(calibration_histories) != len(states):
        raise EpistemicStateError("epistemic_semantic_projection_pairing_invalid")
    if (unverified_context_evidence is not None
            and len(unverified_context_evidence) != len(states)):
        raise EpistemicStateError("epistemic_semantic_projection_pairing_invalid")
    semantic_rows = tuple(dict(propositions[index]) for index in state_order)
    active_rows = tuple(tuple(dict(item) for item in
        active_evidence_bindings[index]) for index in state_order)
    removed_rows = tuple(tuple(dict(item) for item in
        removed_evidence_bindings[index]) for index in state_order)
    event_rows = tuple(tuple(dict(item) for item in update_events[index])
        for index in state_order)
    calibration_rows = (() if calibration_histories is None else tuple(
            dict(calibration_histories[index]) for index in state_order))
    context_rows = (() if unverified_context_evidence is None else tuple(
            dict(unverified_context_evidence[index]) for index in state_order))
    relation_rows = tuple(dict(item) for item in proposition_relations or ())
    candidate_history_rows = tuple(dict(item)
        for item in update_candidate_histories or ())
    if update_candidate_histories is not None:
        if len(candidate_history_rows) != len(states):
            raise EpistemicStateError("epistemic_semantic_projection_pairing_invalid")
        candidate_history_rows = tuple(candidate_history_rows[index]
            for index in state_order)
        schema = COGNITIVE_PROJECTION_SCHEMA_V9
        if calibration_histories is None:
            calibration_rows = tuple({"events": (), "evidence_bindings": (),
                "omitted_count": 0, "omitted_identity_digest": digest([])}
                for _ in ordered)
        if unverified_context_evidence is None:
            context_rows = tuple({"bindings": (), "omitted_count": 0,
                "omitted_identity_digest": digest([])} for _ in ordered)
    elif proposition_relations is not None:
        schema = COGNITIVE_PROJECTION_SCHEMA_V8
        if calibration_histories is None:
            calibration_rows = tuple({"events": (), "evidence_bindings": (),
                "omitted_count": 0, "omitted_identity_digest": digest([])}
                for _ in ordered)
        if unverified_context_evidence is None:
            context_rows = tuple({"bindings": (), "omitted_count": 0,
                "omitted_identity_digest": digest([])} for _ in ordered)
    elif unverified_context_evidence is not None:
        schema = COGNITIVE_PROJECTION_SCHEMA_V7
        if calibration_histories is None:
            calibration_rows = tuple({"events": (), "evidence_bindings": (),
                "omitted_count": 0, "omitted_identity_digest": digest([])}
                for _ in ordered)
    elif calibration_histories is not None:
        schema = COGNITIVE_PROJECTION_SCHEMA_V5
    elif omission_manifest is None:
        schema = COGNITIVE_PROJECTION_SCHEMA_V2
    elif omission_manifest.get("schema_version") == (
            "sentientos.epistemic_projection_omission_manifest:v2"):
        schema = COGNITIVE_PROJECTION_SCHEMA_V4
    else:
        schema = COGNITIVE_PROJECTION_SCHEMA_V3
    has_embodied_context = any(
        isinstance(history, Mapping)
        and any(isinstance(item, Mapping)
            and item.get("source_schema") == EMBODIED_LINEAGE_SOURCE_SCHEMA
            and item.get("reliability_posture") == EMBODIED_LINEAGE_CONTEXT_POSTURE
            for item in (history.get("bindings")
                if isinstance(history.get("bindings"), (list, tuple)) else ()))
        for history in context_rows)
    if has_embodied_context:
        schema = COGNITIVE_PROJECTION_SCHEMA_V10
        if calibration_histories is None:
            calibration_rows = tuple({"events": (), "evidence_bindings": (),
                "omitted_count": 0, "omitted_identity_digest": digest([])}
                for _ in ordered)
        if unverified_context_evidence is None:
            context_rows = tuple({"bindings": (), "omitted_count": 0,
                "omitted_identity_digest": digest([])} for _ in ordered)
        if update_candidate_histories is None:
            candidate_history_rows = tuple({"candidates": (), "omitted_count": 0,
                "omitted_identity_digest": digest([])} for _ in ordered)
    semantic_payload = {**payload, "schema_version": schema,
        "current_tick": current_tick, "propositions": semantic_rows,
        "active_evidence_bindings": active_rows,
        "removed_evidence_bindings": removed_rows, "update_events": event_rows}
    if omission_manifest is not None:
        semantic_payload["omission_manifest"] = dict(omission_manifest)
    if schema in {COGNITIVE_PROJECTION_SCHEMA_V5,
            COGNITIVE_PROJECTION_SCHEMA_V6, COGNITIVE_PROJECTION_SCHEMA_V7,
            COGNITIVE_PROJECTION_SCHEMA_V8, COGNITIVE_PROJECTION_SCHEMA_V9,
            COGNITIVE_PROJECTION_SCHEMA_V10}:
        semantic_payload["calibration_histories"] = calibration_rows
    if schema in {COGNITIVE_PROJECTION_SCHEMA_V6,
            COGNITIVE_PROJECTION_SCHEMA_V7, COGNITIVE_PROJECTION_SCHEMA_V8,
            COGNITIVE_PROJECTION_SCHEMA_V9, COGNITIVE_PROJECTION_SCHEMA_V10}:
        semantic_payload["unverified_context_evidence"] = context_rows
    if schema in {COGNITIVE_PROJECTION_SCHEMA_V8,
            COGNITIVE_PROJECTION_SCHEMA_V9, COGNITIVE_PROJECTION_SCHEMA_V10}:
        semantic_payload["proposition_relations"] = relation_rows
    if schema in {COGNITIVE_PROJECTION_SCHEMA_V9,
            COGNITIVE_PROJECTION_SCHEMA_V10}:
        semantic_payload["proposition_relations"] = relation_rows
        semantic_payload["update_candidate_histories"] = candidate_history_rows
    if len(canonical_bytes(semantic_payload)) > MAX_EPISTEMIC_COGNITIVE_PROJECTION_BYTES:
        raise EpistemicStateError("epistemic_projection_size_limit_exceeded")
    semantic_id, semantic_digest = _identity("epistemic-projection", semantic_payload)
    projection = MeaningBearingEpistemicCognitiveProjection(
        projection_id=semantic_id, projection_digest=semantic_digest, source_tick=source_tick,
        proposition_ids=proposition_ids, state_ids=state_ids,
        state_digests=state_digests, generations=generations,
        evidence_set_digests=evidence_set_digests, states=state_rows,
        current_tick=current_tick, propositions=semantic_rows,
        active_evidence_bindings=active_rows, removed_evidence_bindings=removed_rows,
        update_events=event_rows, schema_version=schema,
        omission_manifest=(dict(omission_manifest) if omission_manifest is not None else None),
        calibration_histories=calibration_rows,
        unverified_context_evidence=context_rows,
        proposition_relations=relation_rows,
        update_candidate_histories=candidate_history_rows)
    validate_cognitive_projection(projection, require_meaning=True)
    return projection


def _normalize_state_record(raw: Mapping[str, Any]) -> EpistemicState:
    value = dict(raw)
    if type(value.get("generation")) is not int or value["generation"] < 0:
        raise EpistemicStateError("epistemic_state_generation_invalid")
    _validate_confidence_payload(value.get("confidence"))
    value["support_binding_ids"] = tuple(value["support_binding_ids"])
    value["contradiction_binding_ids"] = tuple(value["contradiction_binding_ids"])
    return EpistemicState(**value)


def _normalize_binding_record(raw: Mapping[str, Any]) -> EvidenceBinding:
    value = dict(raw)
    value["upstream_binding_ids"] = tuple(value["upstream_binding_ids"])
    return EvidenceBinding(**value)


def _normalize_update_record(raw: Mapping[str, Any]) -> EpistemicUpdateEvent:
    value = dict(raw)
    if (type(value.get("generation")) is not int or value["generation"] < 0
            or type(value.get("tick")) is not int or value["tick"] < 0):
        raise EpistemicStateError("epistemic_update_chronology_invalid")
    added = value.get("added_binding_ids")
    removed = value.get("removed_binding_ids")
    dependency_changes = value.get("dependency_changes")
    reliability_changes = value.get("reliability_changes")
    if (not _valid_identity(value.get("proposition_id"), "proposition")
            or (value.get("prior_state_digest") is not None
                and (not isinstance(value["prior_state_digest"], str)
                    or re.fullmatch(r"sha256:[0-9a-f]{64}",
                        value["prior_state_digest"]) is None))
            or not isinstance(value.get("successor_state_digest"), str)
            or re.fullmatch(r"sha256:[0-9a-f]{64}",
                value["successor_state_digest"]) is None
            or not isinstance(value.get("reason"), str)
            or value["reason"] not in UPDATE_REASONS
            or not isinstance(added, (list, tuple))
            or not isinstance(removed, (list, tuple))
            or any(not _valid_identity(item, "evidence") for item in (*added, *removed))
            or len(added) != len(set(added)) or len(removed) != len(set(removed))
            or set(added) & set(removed)
            or not isinstance(dependency_changes, Mapping)
            or any(not isinstance(key, str) or not isinstance(item, str)
                for key, item in dependency_changes.items())
            or not isinstance(reliability_changes, Mapping)
            or any(not isinstance(key, str) or not isinstance(item, str)
                for key, item in reliability_changes.items())
            or (value.get("update_rule_revision") is not None
                and not isinstance(value["update_rule_revision"], str))
            or (value.get("candidate_id") is not None
                and not _valid_identity(value["candidate_id"], "epistemic-candidate"))
            or value.get("validation_result") != "deterministically_validated"
            or not isinstance(value.get("correlation_id"), str)
            or not value["correlation_id"] or len(value["correlation_id"]) > 256
            or value.get("schema_version") != UPDATE_SCHEMA
            or not _has_false_authority(value.get("authority"))):
        raise EpistemicStateError("epistemic_update_event_shape_invalid")
    value["added_binding_ids"] = tuple(value["added_binding_ids"])
    value["removed_binding_ids"] = tuple(value["removed_binding_ids"])
    return EpistemicUpdateEvent(**value)


def _normalize_calibration_record(raw: Mapping[str, Any]) -> EpistemicCalibrationEvent:
    value = dict(raw)
    value["source_binding_ids"] = tuple(value["source_binding_ids"])
    return EpistemicCalibrationEvent(**value)


def _calibration_evidence_consistency(outcome: Mapping[str, Any],
        evidence_by_id: Mapping[str, EvidenceBinding]) -> str:
    """Classify whether every cited binding agrees with a historical result label."""
    comparison_result = outcome.get("comparison_result")
    expected_relation = ({"supported": "supports",
        "contradicted": "contradicts"}.get(comparison_result)
        if isinstance(comparison_result, str) else None)
    binding_ids = outcome.get("source_binding_ids", ())
    cited = [evidence_by_id[binding_id] for binding_id in binding_ids
        if binding_id in evidence_by_id]
    complete = bool(binding_ids) and len(cited) == len(binding_ids)
    matching = complete and all(
        not binding.withdrawn
        and binding.freshness == "current"
        and binding.dependency_kind != "unknown_dependency"
        and expected_relation is not None
        and (binding.evidence_relation == expected_relation
            or (binding.evidence_relation == "predictive_outcome"
                and binding.reliability_posture == outcome.get("comparison_result")))
        for binding in cited)
    return ("consistent_with_bound_current_evidence" if matching
        else "unresolved_against_bound_evidence")


def calibration_review_correlation_id(calibration_id: str,
        calibration_digest: str) -> str:
    """Bind an admitted update event to one exact calibration record."""
    if (not _valid_identity(calibration_id, "epistemic-calibration")
            or not isinstance(calibration_digest, str)
            or not re.fullmatch(r"sha256:[0-9a-f]{64}", calibration_digest)):
        raise EpistemicStateError("epistemic_calibration_identity_invalid")
    return f"calibration-review:{calibration_id}:{calibration_digest}"


def validate_cognitive_projection(projection: EpistemicCognitiveProjection | Mapping[str, Any], *,
                                  require_meaning: bool = False) -> None:
    """Verify projection identity and every canonical position/evidence join."""
    raw = asdict(projection) if not isinstance(projection, Mapping) else dict(projection)
    try:
        if len(canonical_bytes(raw)) > MAX_EPISTEMIC_COGNITIVE_PROJECTION_BYTES + 4096:
            raise EpistemicStateError("epistemic_projection_size_limit_exceeded")
    except (TypeError, ValueError) as exc:
        raise EpistemicStateError("epistemic_projection_shape_invalid") from exc
    schema = raw.get("schema_version")
    legacy_payload = {"source_tick": raw.get("source_tick"),
        "proposition_ids": raw.get("proposition_ids"), "state_ids": raw.get("state_ids"),
        "state_digests": raw.get("state_digests"), "generations": raw.get("generations"),
        "evidence_set_digests": raw.get("evidence_set_digests"), "states": raw.get("states"),
        "evidence_only": False, "prior_position_only": True, "current_truth": False,
        "authority": False, "policy": False, "goal": False}
    if schema is None:
        if require_meaning:
            raise EpistemicStateError("epistemic_semantic_projection_required")
        calculated = _identity("epistemic-projection", legacy_payload)
        if (raw.get("projection_id") != calculated[0]
                or raw.get("projection_digest") != calculated[1]):
            raise EpistemicStateError("epistemic_projection_identity_mismatch")
        states = raw.get("states")
        ids = raw.get("proposition_ids")
        if not isinstance(states, (list, tuple)) or not isinstance(ids, (list, tuple)):
            raise EpistemicStateError("epistemic_projection_shape_invalid")
        generations = raw.get("generations", ())
        if (not isinstance(generations, (list, tuple))
                or any(type(item) is not int or item < 0 for item in generations)):
            raise EpistemicStateError("epistemic_projection_shape_invalid")
        normalized = tuple(_normalize_state_record(item) for item in states)
        if (tuple(ids) != tuple(item.proposition_id for item in normalized)
                or len(set(ids)) != len(ids)
                or tuple(raw.get("state_ids", ())) != tuple(item.state_id for item in normalized)
                or tuple(raw.get("state_digests", ())) != tuple(item.state_digest for item in normalized)
                or tuple(raw.get("generations", ())) != tuple(item.generation for item in normalized)
                or tuple(raw.get("evidence_set_digests", ())) != tuple(
                    item.evidence_set_digest for item in normalized)
                or raw.get("evidence_only") is not False
                or raw.get("prior_position_only") is not True
                or raw.get("current_truth") is not False
                or any(raw.get(key) is not False for key in ("authority", "policy", "goal"))):
            raise EpistemicStateError("epistemic_projection_pairing_ambiguous")
        for state in normalized:
            if (not _has_false_authority(state.authority)
                    or _identity("epistemic-state", state.payload()) !=
                        (state.state_id, state.state_digest)):
                raise EpistemicStateError("epistemic_state_digest_mismatch")
        return
    if schema not in {COGNITIVE_PROJECTION_SCHEMA_V2,
            COGNITIVE_PROJECTION_SCHEMA_V3, COGNITIVE_PROJECTION_SCHEMA_V4,
            COGNITIVE_PROJECTION_SCHEMA_V5, COGNITIVE_PROJECTION_SCHEMA_V6,
            COGNITIVE_PROJECTION_SCHEMA_V7, COGNITIVE_PROJECTION_SCHEMA_V8,
            COGNITIVE_PROJECTION_SCHEMA_V9, COGNITIVE_PROJECTION_SCHEMA_V10}:
        raise EpistemicStateError("epistemic_projection_schema_unsupported")
    omission_manifest = raw.get("omission_manifest")
    if schema == COGNITIVE_PROJECTION_SCHEMA_V2 and omission_manifest is not None:
        raise EpistemicStateError("epistemic_projection_omission_manifest_unexpected")
    states_raw = raw.get("states")
    props_raw = raw.get("propositions")
    active_raw = raw.get("active_evidence_bindings")
    removed_raw = raw.get("removed_evidence_bindings")
    events_raw = raw.get("update_events")
    calibration_histories_raw = raw.get("calibration_histories", ())
    unverified_context_raw = raw.get("unverified_context_evidence", ())
    relation_rows_raw = raw.get("proposition_relations", ())
    update_candidate_histories_raw = raw.get("update_candidate_histories", ())
    if (not all(isinstance(value, (list, tuple)) for value in
                (states_raw, props_raw, active_raw, removed_raw, events_raw))):
        raise EpistemicStateError("epistemic_semantic_projection_shape_invalid")
    assert isinstance(states_raw, (list, tuple))
    assert isinstance(props_raw, (list, tuple))
    assert isinstance(active_raw, (list, tuple))
    assert isinstance(removed_raw, (list, tuple))
    assert isinstance(events_raw, (list, tuple))
    if schema in {COGNITIVE_PROJECTION_SCHEMA_V9,
            COGNITIVE_PROJECTION_SCHEMA_V10}:
        if (not isinstance(update_candidate_histories_raw, (list, tuple))
                or len(update_candidate_histories_raw) != len(states_raw)):
            raise EpistemicStateError(
                "epistemic_semantic_update_candidate_projection_invalid")
    elif update_candidate_histories_raw not in ((), [], None):
        raise EpistemicStateError(
            "epistemic_semantic_update_candidate_projection_invalid")
    if (type(raw.get("current_tick")) is not int or type(raw.get("source_tick")) is not int
            or raw["source_tick"] >= raw["current_tick"]
            or not isinstance(raw.get("generations"), (list, tuple))
            or len(raw["generations"]) != len(states_raw)
            or any(type(item) is not int or item < 0 for item in raw["generations"])
            or len(states_raw) > MAX_COGNITIVE_PROJECTION_STATES or not states_raw
            or any(len(value) != len(states_raw) for value in
                (props_raw, active_raw, removed_raw, events_raw))):
        raise EpistemicStateError("epistemic_semantic_projection_shape_invalid")
    if schema in {COGNITIVE_PROJECTION_SCHEMA_V5,
            COGNITIVE_PROJECTION_SCHEMA_V6,
            COGNITIVE_PROJECTION_SCHEMA_V7, COGNITIVE_PROJECTION_SCHEMA_V8,
            COGNITIVE_PROJECTION_SCHEMA_V9, COGNITIVE_PROJECTION_SCHEMA_V10}:
        if (not isinstance(calibration_histories_raw, (list, tuple))
                or len(calibration_histories_raw) != len(states_raw)):
            raise EpistemicStateError("epistemic_semantic_calibration_projection_invalid")
    elif calibration_histories_raw not in ((), [], None):
        raise EpistemicStateError("epistemic_semantic_calibration_projection_invalid")
    if schema in {COGNITIVE_PROJECTION_SCHEMA_V6,
            COGNITIVE_PROJECTION_SCHEMA_V7, COGNITIVE_PROJECTION_SCHEMA_V8,
            COGNITIVE_PROJECTION_SCHEMA_V9, COGNITIVE_PROJECTION_SCHEMA_V10}:
        if (not isinstance(unverified_context_raw, (list, tuple))
                or len(unverified_context_raw) != len(states_raw)):
            raise EpistemicStateError(
                "epistemic_semantic_unverified_context_projection_invalid")
    elif unverified_context_raw not in ((), [], None):
        raise EpistemicStateError(
            "epistemic_semantic_unverified_context_projection_invalid")
    if (any(not isinstance(row, (list, tuple)) or not row for row in events_raw)
            or sum(len(row) for row in events_raw) > MAX_EPISTEMIC_RECORDS_PER_COLLECTION):
        raise EpistemicStateError("epistemic_semantic_event_history_bound_invalid")
    normalized_states = tuple(_normalize_state_record(item) for item in states_raw)
    if any(item.schema_version not in {STATE_SCHEMA_V1, STATE_SCHEMA_V2,
            STATE_SCHEMA}
            for item in normalized_states):
        raise EpistemicStateError("epistemic_state_schema_unsupported")
    if tuple(item.proposition_id for item in normalized_states) != tuple(raw.get("proposition_ids", ())):
        raise EpistemicStateError("epistemic_projection_pairing_ambiguous")
    if len({item.proposition_id for item in normalized_states}) != len(normalized_states):
        raise EpistemicStateError("epistemic_projection_pairing_ambiguous")
    if (schema in {COGNITIVE_PROJECTION_SCHEMA_V3, COGNITIVE_PROJECTION_SCHEMA_V4}
            or (schema in {COGNITIVE_PROJECTION_SCHEMA_V5,
                    COGNITIVE_PROJECTION_SCHEMA_V6,
                    COGNITIVE_PROJECTION_SCHEMA_V7,
                    COGNITIVE_PROJECTION_SCHEMA_V8, COGNITIVE_PROJECTION_SCHEMA_V9,
                    COGNITIVE_PROJECTION_SCHEMA_V10}
                and omission_manifest is not None)):
        legacy_manifest = (schema == COGNITIVE_PROJECTION_SCHEMA_V3
            or (schema in {COGNITIVE_PROJECTION_SCHEMA_V5,
                    COGNITIVE_PROJECTION_SCHEMA_V6,
                    COGNITIVE_PROJECTION_SCHEMA_V7,
                    COGNITIVE_PROJECTION_SCHEMA_V8, COGNITIVE_PROJECTION_SCHEMA_V9,
                    COGNITIVE_PROJECTION_SCHEMA_V10}
                and isinstance(omission_manifest, Mapping)
                and omission_manifest.get("schema_version") ==
                    "sentientos.epistemic_projection_omission_manifest:v1"))
        common_manifest_fields = {"selection_limit", "available_prior_state_count",
            "selected_state_count", "omitted_state_count", "omitted_identity_digest",
            "omitted_state_identities"}
        if legacy_manifest:
            required_manifest_fields = common_manifest_fields | {
                "schema_version", "selection_policy"}
            valid_manifest_version = (
                isinstance(omission_manifest, Mapping)
                and omission_manifest.get("schema_version") ==
                    "sentientos.epistemic_projection_omission_manifest:v1"
                and omission_manifest.get("selection_policy") ==
                    "latest_prior_state_by_proposition_id_ascending")
            priority_ids: tuple[str, ...] = ()
        else:
            required_manifest_fields = common_manifest_fields | {
                "schema_version", "selection_policy", "prioritized_proposition_ids"}
            raw_priority_ids = (omission_manifest.get("prioritized_proposition_ids")
                if isinstance(omission_manifest, Mapping) else None)
            valid_manifest_version = (
                isinstance(omission_manifest, Mapping)
                and omission_manifest.get("schema_version") ==
                    "sentientos.epistemic_projection_omission_manifest:v2"
                and omission_manifest.get("selection_policy") in {
                    "relation_bundle_then_existing_priority_order",
                    "goal_tagged_prior_state_then_proposition_id_ascending",
                    "question_relevance_then_proposition_id_ascending",
                    "explicit_priority_then_question_relevance_then_proposition_id_ascending",
                    "cited_proposition_then_proposition_id_ascending",
                    "question_relevance_then_cited_proposition_then_proposition_id_ascending",
                    "explicit_priority_then_cited_proposition_then_proposition_id_ascending",
                    "explicit_priority_then_question_relevance_then_cited_proposition_then_proposition_id_ascending"}
                and isinstance(raw_priority_ids, (list, tuple))
                and len(raw_priority_ids) <= MAX_COGNITIVE_PROJECTION_PRIORITIES
                and all(_valid_identity(item, "proposition") for item in raw_priority_ids)
                and len(raw_priority_ids) == len(set(raw_priority_ids)))
            priority_ids = (tuple(raw_priority_ids)
                if isinstance(raw_priority_ids, (list, tuple)) else ())
        if (not isinstance(omission_manifest, Mapping)
                or set(omission_manifest) != required_manifest_fields
                or not valid_manifest_version
                or type(omission_manifest.get("selection_limit")) is not int
                or not 1 <= omission_manifest["selection_limit"] <=
                    MAX_COGNITIVE_PROJECTION_STATES
                or type(omission_manifest.get("available_prior_state_count")) is not int
                or omission_manifest["available_prior_state_count"] < len(normalized_states)
                or type(omission_manifest.get("selected_state_count")) is not int
                or omission_manifest["selected_state_count"] != len(normalized_states)
                or type(omission_manifest.get("omitted_state_count")) is not int
                or omission_manifest["omitted_state_count"] < 1
                or not isinstance(omission_manifest.get("omitted_state_identities"), (list, tuple))):
            raise EpistemicStateError("epistemic_projection_omission_manifest_invalid")
        omitted_rows = tuple(omission_manifest["omitted_state_identities"])
        if (len(omitted_rows) != omission_manifest["omitted_state_count"]
                or len(omitted_rows) > MAX_COGNITIVE_PROJECTION_OMISSIONS
                or omission_manifest["available_prior_state_count"] !=
                    len(normalized_states) + len(omitted_rows)
                or len(normalized_states) != min(omission_manifest["selection_limit"],
                    omission_manifest["available_prior_state_count"])):
            raise EpistemicStateError("epistemic_projection_omission_manifest_count_invalid")
        omitted_ids: list[str] = []
        for row in omitted_rows:
            expected_fields = {"proposition_id", "state_id", "state_digest", "generation",
                "update_event_id", "update_tick", "stance", "dependency_unresolved",
                "freshness", "updated_at", "omission_reason"}
            if (not isinstance(row, Mapping) or set(row) != expected_fields
                    or not _valid_identity(row.get("proposition_id"), "proposition")
                    or not _valid_identity(row.get("state_id"), "epistemic-state")
                    or not isinstance(row.get("state_digest"), str)
                    or len(row["state_digest"]) != 71
                    or not row["state_digest"].startswith("sha256:")
                    or any(character not in "0123456789abcdef" for character in row["state_digest"][7:])
                    or type(row.get("generation")) is not int or row["generation"] < 0
                    or not _valid_identity(row.get("update_event_id"), "epistemic-update")
                    or type(row.get("update_tick")) is not int or row["update_tick"] < 0
                    or row["update_tick"] >= raw.get("current_tick", 0)
                    or row.get("stance") not in STANCES
                    or type(row.get("dependency_unresolved")) is not bool
                    or row.get("freshness") not in {"current", "stale", "unknown"}
                    or not isinstance(row.get("updated_at"), str)
                    or row.get("omission_reason") != "projection_state_bound"):
                raise EpistemicStateError("epistemic_projection_omitted_state_identity_invalid")
            PersistentEpistemicStateOwner.validate_update_timestamp(
                tick=row["update_tick"], recorded_at=row["updated_at"])
            omitted_ids.append(str(row["proposition_id"]))
        all_ids = {item.proposition_id for item in normalized_states} | set(omitted_ids)
        if legacy_manifest:
            ranked_ids = sorted(all_ids)
        else:
            if not set(priority_ids) <= all_ids:
                raise EpistemicStateError("epistemic_projection_omission_priority_invalid")
            ranked_ids = list(priority_ids) + sorted(all_ids - set(priority_ids))
        expected_selected_ids = set(ranked_ids[:omission_manifest["selection_limit"]])
        if (omitted_ids != sorted(omitted_ids)
                or len(omitted_ids) != len(set(omitted_ids))
                or set(omitted_ids) & {item.proposition_id for item in normalized_states}
                or {item.proposition_id for item in normalized_states} != expected_selected_ids
                or set(omitted_ids) != set(ranked_ids[omission_manifest["selection_limit"]:])
                or omission_manifest.get("omitted_identity_digest") != digest(list(omitted_rows))):
            raise EpistemicStateError("epistemic_projection_omission_identity_mismatch")
    elif omission_manifest is not None:
        raise EpistemicStateError("epistemic_projection_omission_manifest_unexpected")
    event_ticks: list[int] = []
    for i, (state, proposition_raw, active_values, removed_values, event_history_raw) in enumerate(
            zip(normalized_states, props_raw, active_raw, removed_raw, events_raw)):
        proposition = EpistemicProposition(**dict(proposition_raw))
        expected_proposition = make_proposition(**{key: value for key, value in
            asdict(proposition).items() if key not in {"proposition_id", "proposition_digest", "schema_version"}})
        if (proposition != expected_proposition or proposition.proposition_id != state.proposition_id
                or not _has_false_authority(state.authority)
                or raw["state_ids"][i] != state.state_id
                or raw["state_digests"][i] != state.state_digest
                or raw["generations"][i] != state.generation
                or raw["evidence_set_digests"][i] != state.evidence_set_digest):
            raise EpistemicStateError("epistemic_semantic_proposition_state_join_invalid")
        state_id, state_digest = _identity("epistemic-state", state.payload())
        if (state_id, state_digest) != (state.state_id, state.state_digest):
            raise EpistemicStateError("epistemic_state_digest_mismatch")
        active = tuple(_normalize_binding_record(item) for item in active_values)
        removed = tuple(_normalize_binding_record(item) for item in removed_values)
        for binding in (*active, *removed):
            expected_binding = make_evidence_binding(**{key: value for key, value in
                asdict(binding).items() if key not in {"binding_id", "binding_digest", "schema_version"}})
            if binding != expected_binding or binding.proposition_id != state.proposition_id:
                raise EpistemicStateError("epistemic_semantic_evidence_join_invalid")
        all_binding_rows: dict[str, EvidenceBinding] = {}
        for binding in (*active, *removed):
            existing = all_binding_rows.get(binding.binding_id)
            if existing is not None and existing != binding:
                raise EpistemicStateError("epistemic_semantic_evidence_identity_conflict")
            all_binding_rows[binding.binding_id] = binding
        active_ids = tuple(sorted(binding.binding_id for binding in active))
        if len(active_ids) != len(set(active_ids)):
            raise EpistemicStateError("epistemic_semantic_evidence_posture_mismatch")
        events = tuple(_normalize_update_record(item) for item in event_history_raw)
        if (len(events) != state.generation + 1 or state.update_rule_id == ""
                or not state.created_at or not state.updated_at):
            raise EpistemicStateError("epistemic_semantic_state_scope_invalid")
        reconstructed_active: set[str] = set()
        historically_removed: set[str] = set()
        predecessor_digest: str | None = None
        for generation, event in enumerate(events):
            event_ticks.append(event.tick)
            event_id, event_digest = _identity("epistemic-update", event.identity_payload())
            added, removed_ids = set(event.added_binding_ids), set(event.removed_binding_ids)
            if (event.event_id != event_id or event.event_digest != event_digest
                    or not _has_false_authority(event.authority)
                    or event.proposition_id != state.proposition_id
                    or event.generation != generation
                    or event.prior_state_digest != predecessor_digest
                    or event.tick >= raw["current_tick"]
                    or event.tick > raw["source_tick"]
                    or added & removed_ids or added & reconstructed_active
                    or not removed_ids <= reconstructed_active
                    or not (added | removed_ids) <= set(all_binding_rows)
                    or (event.update_rule_revision is not None
                        and not isinstance(event.update_rule_revision, str))):
                raise EpistemicStateError("epistemic_semantic_update_join_invalid")
            reconstructed_active.difference_update(removed_ids)
            reconstructed_active.update(added)
            historically_removed.update(removed_ids)
            predecessor_digest = event.successor_state_digest
        event = events[-1]
        support_classifier = (_legacy_binding_supports_position
            if state.schema_version == STATE_SCHEMA_V1
            else _binding_supports_position)
        contradiction_classifier = (_legacy_binding_contradicts_position
            if state.schema_version == STATE_SCHEMA_V1
            else _binding_contradicts_position)
        directional_freshness = state.schema_version not in {
            STATE_SCHEMA_V1, STATE_SCHEMA_V2}
        active_freshness = {binding.freshness for binding in active
            if not binding.withdrawn and (not directional_freshness
                or support_classifier(binding)
                or contradiction_classifier(binding))}
        expected_freshness = ("current" if "current" in active_freshness else
            "stale" if "stale" in active_freshness else "unknown")
        if (digest(sorted(reconstructed_active)) != state.evidence_set_digest
                or tuple(sorted(reconstructed_active)) != active_ids
                or tuple(sorted(historically_removed)) != tuple(sorted(
                    binding.binding_id for binding in removed))
                or tuple(sorted(state.support_binding_ids)) != tuple(sorted(
                    binding.binding_id for binding in active
                    if support_classifier(binding)))
                or tuple(sorted(state.contradiction_binding_ids)) != tuple(sorted(
                    binding.binding_id for binding in active
                    if contradiction_classifier(binding)))
                or state.dependency_unresolved != any(binding.dependency_kind == "unknown_dependency"
                    for binding in active)
                or state.freshness != expected_freshness
                or event.successor_state_digest != state.state_digest
                or event.prior_state_digest != state.predecessor_state_digest
                or state.last_update_event_id != event.event_id):
            raise EpistemicStateError("epistemic_semantic_evidence_posture_mismatch")
        PersistentEpistemicStateOwner.validate_update_timestamp(
            tick=event.tick, recorded_at=state.updated_at)
        if schema in {COGNITIVE_PROJECTION_SCHEMA_V9,
                COGNITIVE_PROJECTION_SCHEMA_V10}:
            history = update_candidate_histories_raw[i]
            if (not isinstance(history, Mapping)
                    or set(history) != {"candidates", "omitted_count",
                        "omitted_identity_digest"}):
                raise EpistemicStateError(
                    "epistemic_semantic_update_candidate_projection_invalid")
            candidates = history.get("candidates")
            omitted_count = history.get("omitted_count")
            omitted_digest = history.get("omitted_identity_digest")
            if (not isinstance(candidates, (list, tuple))
                    or len(candidates) > MAX_COGNITIVE_PROJECTION_UPDATE_CANDIDATES_PER_STATE
                    or type(omitted_count) is not int or omitted_count < 0
                    or omitted_count > MAX_EPISTEMIC_RECORDS_PER_COLLECTION
                    or not isinstance(omitted_digest, str)
                    or len(omitted_digest) != 71
                    or not omitted_digest.startswith("sha256:")
                    or any(character not in "0123456789abcdef"
                        for character in omitted_digest[7:])
                    or (omitted_count == 0 and omitted_digest != digest([]))):
                raise EpistemicStateError(
                    "epistemic_semantic_update_candidate_projection_invalid")
            event_by_id = {item.event_id: item for item in events}
            candidate_order: list[tuple[int, str]] = []
            seen_candidate_events: set[str] = set()
            for row in candidates:
                if (not isinstance(row, Mapping) or set(row) != {
                        "event_id", "event_digest", "generation", "candidate",
                        "candidate_digest"}):
                    raise EpistemicStateError(
                        "epistemic_semantic_update_candidate_projection_invalid")
                row_event_id = row.get("event_id")
                if not isinstance(row_event_id, str):
                    raise EpistemicStateError(
                        "epistemic_semantic_update_candidate_projection_invalid")
                event_row = event_by_id.get(row_event_id)
                try:
                    candidate_value = dict(row["candidate"])
                    candidate_value["evidence_binding_ids"] = tuple(
                        candidate_value["evidence_binding_ids"])
                    candidate = EpistemicUpdateCandidate(**candidate_value)
                    expected_candidate = make_epistemic_update_candidate(**{
                        key: value for key, value in asdict(candidate).items()
                        if key != "candidate_id"})
                except (KeyError, TypeError, ValueError) as exc:
                    raise EpistemicStateError(
                        "epistemic_semantic_update_candidate_invalid") from exc
                if (candidate != expected_candidate or event_row is None
                        or row_event_id in seen_candidate_events
                        or row["event_digest"] != event_row.event_digest
                        or type(row["generation"]) is not int
                        or row["generation"] != event_row.generation
                        or candidate.candidate_id != event_row.candidate_id
                        or candidate.proposition_id != state.proposition_id
                        or candidate.predecessor_state_digest
                            != event_row.prior_state_digest
                        or candidate.reason != event_row.reason
                        or candidate.candidate_digest != row["candidate_digest"]
                        or not _has_false_authority(candidate.authority)
                        or not set(candidate.evidence_binding_ids)
                            <= set(all_binding_rows)):
                    raise EpistemicStateError(
                        "epistemic_semantic_update_candidate_lineage_invalid")
                seen_candidate_events.add(row_event_id)
                candidate_order.append((row["generation"], row_event_id))
            if candidate_order != sorted(candidate_order):
                raise EpistemicStateError(
                    "epistemic_semantic_update_candidate_order_invalid")
        if schema in {COGNITIVE_PROJECTION_SCHEMA_V5,
                COGNITIVE_PROJECTION_SCHEMA_V6,
                COGNITIVE_PROJECTION_SCHEMA_V7, COGNITIVE_PROJECTION_SCHEMA_V8,
                COGNITIVE_PROJECTION_SCHEMA_V9, COGNITIVE_PROJECTION_SCHEMA_V10}:
            calibration_history = calibration_histories_raw[i]
            if (not isinstance(calibration_history, Mapping)
                    or set(calibration_history) != {
                        "events", "evidence_bindings", "omitted_count",
                        "omitted_identity_digest"}):
                raise EpistemicStateError(
                    "epistemic_semantic_calibration_projection_invalid")
            calibration_rows = calibration_history.get("events")
            calibration_binding_rows = calibration_history.get("evidence_bindings")
            omitted_count = calibration_history.get("omitted_count")
            omitted_digest = calibration_history.get("omitted_identity_digest")
            if (not isinstance(calibration_rows, (list, tuple))
                    or len(calibration_rows) > MAX_COGNITIVE_PROJECTION_CALIBRATIONS_PER_STATE
                    or not isinstance(calibration_binding_rows, (list, tuple))
                    or type(omitted_count) is not int or omitted_count < 0
                    or not isinstance(omitted_digest, str)
                    or len(omitted_digest) != 71 or not omitted_digest.startswith("sha256:")
                    or any(character not in "0123456789abcdef"
                        for character in omitted_digest[7:])
                    or omitted_count > MAX_EPISTEMIC_RECORDS_PER_COLLECTION
                    or (omitted_count == 0 and omitted_digest != digest([]))):
                raise EpistemicStateError(
                    "epistemic_semantic_calibration_projection_invalid")
            calibration_events: list[EpistemicCalibrationEvent] = []
            calibration_bindings: dict[str, EvidenceBinding] = {}
            for calibration_binding_raw in calibration_binding_rows:
                if not isinstance(calibration_binding_raw, Mapping):
                    raise EpistemicStateError(
                        "epistemic_semantic_calibration_projection_invalid")
                calibration_binding = _normalize_binding_record(
                    calibration_binding_raw)
                expected_calibration_binding = make_evidence_binding(**{
                    key: value for key, value in asdict(calibration_binding).items()
                    if key not in {"binding_id", "binding_digest", "schema_version"}})
                if (calibration_binding != expected_calibration_binding
                        or calibration_binding.proposition_id != state.proposition_id
                        or calibration_binding.binding_id in calibration_bindings):
                    raise EpistemicStateError(
                        "epistemic_semantic_calibration_evidence_invalid")
                calibration_bindings[calibration_binding.binding_id] = calibration_binding
            event_state_digests = {item.successor_state_digest for item in events}
            for calibration_raw in calibration_rows:
                if not isinstance(calibration_raw, Mapping):
                    raise EpistemicStateError(
                        "epistemic_semantic_calibration_projection_invalid")
                try:
                    calibration = _normalize_calibration_record(calibration_raw)
                    resolved_tick = int(_aware_instant(
                        calibration.resolved_at).timestamp())
                except (KeyError, TypeError, ValueError, OverflowError, OSError) as exc:
                    raise EpistemicStateError(
                        "epistemic_semantic_calibration_projection_invalid") from exc
                calibration_id, calibration_digest = _identity(
                    "epistemic-calibration", calibration.payload())
                if (calibration.calibration_id != calibration_id
                        or calibration.calibration_digest != calibration_digest
                        or calibration.proposition_id != state.proposition_id
                        or calibration.forecast_state_digest not in event_state_digests
                        or not _has_false_authority(calibration.authority)
                        or calibration.schema_version != CALIBRATION_SCHEMA
                        or not isinstance(calibration.forecast_artifact_id, str)
                        or not 1 <= len(calibration.forecast_artifact_id) <= 256
                        or not isinstance(calibration.observed_outcome_id, str)
                        or not 1 <= len(calibration.observed_outcome_id) <= 256
                        or not isinstance(calibration.comparison_result, str)
                        or calibration.comparison_result not in CALIBRATION_RESULTS
                        or not calibration.source_binding_ids
                        or any(not _valid_identity(binding_id, "evidence")
                            for binding_id in calibration.source_binding_ids)
                        or len(calibration.source_binding_ids) != len(
                            set(calibration.source_binding_ids))
                        or any(binding_id not in all_binding_rows
                            and binding_id not in calibration_bindings
                            for binding_id in calibration.source_binding_ids)
                        or resolved_tick < 0 or resolved_tick >= raw["current_tick"]):
                    raise EpistemicStateError(
                        "epistemic_semantic_calibration_join_invalid")
                calibration_events.append(calibration)
                event_ticks.append(resolved_tick)
            if set(calibration_bindings) != {binding_id for item in calibration_events
                    for binding_id in item.source_binding_ids
                    if binding_id not in all_binding_rows}:
                raise EpistemicStateError(
                    "epistemic_semantic_calibration_evidence_invalid")
            chronology = [(_aware_instant(item.resolved_at).astimezone(timezone.utc),
                item.calibration_id) for item in calibration_events]
            if (chronology != sorted(chronology)
                    or len({item.calibration_id for item in calibration_events})
                        != len(calibration_events)):
                raise EpistemicStateError(
                    "epistemic_semantic_calibration_order_invalid")
        if schema in {COGNITIVE_PROJECTION_SCHEMA_V6,
                COGNITIVE_PROJECTION_SCHEMA_V7, COGNITIVE_PROJECTION_SCHEMA_V8,
                COGNITIVE_PROJECTION_SCHEMA_V9, COGNITIVE_PROJECTION_SCHEMA_V10}:
            context_history = unverified_context_raw[i]
            if (not isinstance(context_history, Mapping)
                    or set(context_history) not in ({"bindings", "omitted_count",
                        "omitted_identity_digest"}, {"bindings", "omitted_count",
                        "omitted_identity_digest", "selection_provenance"})):
                raise EpistemicStateError(
                    "epistemic_semantic_unverified_context_projection_invalid")
            context_binding_rows = context_history.get("bindings")
            omitted_count = context_history.get("omitted_count")
            omitted_digest = context_history.get("omitted_identity_digest")
            if (not isinstance(context_binding_rows, (list, tuple))
                    or len(context_binding_rows)
                        > MAX_COGNITIVE_PROJECTION_UNVERIFIED_CONTEXT_BINDINGS_PER_STATE
                    or type(omitted_count) is not int or omitted_count < 0
                    or omitted_count > MAX_EPISTEMIC_RECORDS_PER_COLLECTION
                    or not isinstance(omitted_digest, str)
                    or not re.fullmatch(r"sha256:[0-9a-f]{64}", omitted_digest)
                    or (omitted_count == 0 and omitted_digest != digest([]))):
                raise EpistemicStateError(
                    "epistemic_semantic_unverified_context_projection_invalid")
            context_bindings: list[EvidenceBinding] = []
            selection_provenance = context_history.get("selection_provenance")
            if selection_provenance is not None:
                selected_binding_ids = (selection_provenance.get("selected_binding_ids")
                    if isinstance(selection_provenance, Mapping) else None)
                provenance_schema = (selection_provenance.get("schema_version")
                    if isinstance(selection_provenance, Mapping) else None)
                semantic_provenance = provenance_schema in {
                    "sentientos.epistemic_context_selection_provenance:v2",
                    "sentientos.epistemic_context_selection_provenance:v3",
                    "sentientos.epistemic_context_selection_provenance:v4",
                    "sentientos.epistemic_context_selection_provenance:v5"}
                query_window_provenance = provenance_schema in {
                    "sentientos.epistemic_context_selection_provenance:v3",
                    "sentientos.epistemic_context_selection_provenance:v4",
                    "sentientos.epistemic_context_selection_provenance:v5"}
                candidate_window_provenance = provenance_schema == (
                    "sentientos.epistemic_context_selection_provenance:v4") or (
                        provenance_schema ==
                            "sentientos.epistemic_context_selection_provenance:v5")
                token_preflight_provenance = provenance_schema == (
                    "sentientos.epistemic_context_selection_provenance:v5")
                semantic_policies = SEMANTIC_CONTEXT_SELECTION_POLICY_IDS
                expected_provenance_keys = {"schema_version", "selection_policy",
                    "query_digest", "selected_binding_ids"}
                if semantic_provenance:
                    expected_provenance_keys.update({"embedder_identity_digest",
                        "candidate_count", "candidate_identity_digest"})
                if query_window_provenance:
                    expected_provenance_keys.update({"query_text_view_digest",
                        "query_text_view_max_chars", "query_text_view_overlap_chars",
                        "query_text_view_policy"})
                if candidate_window_provenance:
                    expected_provenance_keys.update({"candidate_text_views_digest",
                        "candidate_text_view_max_chars",
                        "candidate_text_view_overlap_chars",
                        "candidate_text_view_policy"})
                if token_preflight_provenance:
                    expected_provenance_keys.add("input_token_limit_policy")
                if (not isinstance(selection_provenance, Mapping)
                        or set(selection_provenance) != expected_provenance_keys
                        or provenance_schema not in {
                            "sentientos.epistemic_context_selection_provenance:v1",
                            "sentientos.epistemic_context_selection_provenance:v2",
                            "sentientos.epistemic_context_selection_provenance:v3",
                            "sentientos.epistemic_context_selection_provenance:v4",
                            "sentientos.epistemic_context_selection_provenance:v5"}
                        or selection_provenance.get("selection_policy") not in
                            ALL_CONTEXT_SELECTION_POLICY_IDS
                        or (selection_provenance.get("query_digest") is not None
                            and (not isinstance(selection_provenance.get("query_digest"), str)
                                or not re.fullmatch(r"sha256:[0-9a-f]{64}",
                                    selection_provenance["query_digest"])))
                        or not isinstance(selected_binding_ids, (list, tuple))
                        or (semantic_provenance and (
                            selection_provenance.get("selection_policy") not in
                                semantic_policies
                            or selection_provenance.get("query_digest") is None
                            or type(selection_provenance.get("candidate_count")) is not int
                            or not 1 <= selection_provenance["candidate_count"] <= 256
                            or any(not isinstance(selection_provenance.get(key), str)
                                or not re.fullmatch(r"sha256:[0-9a-f]{64}",
                                    selection_provenance[key]) for key in (
                                        "embedder_identity_digest", "candidate_identity_digest"))))
                        or (query_window_provenance and (
                            not isinstance(selection_provenance.get(
                                "query_text_view_digest"), str)
                            or not re.fullmatch(r"sha256:[0-9a-f]{64}",
                                selection_provenance[
                                    "query_text_view_digest"])
                            or selection_provenance.get(
                                "query_text_view_max_chars")
                                != COGNITION_SEMANTIC_QUERY_VIEW_CHARS
                            or selection_provenance.get(
                                "query_text_view_overlap_chars")
                                != COGNITION_SEMANTIC_QUERY_VIEW_OVERLAP_CHARS
                            or selection_provenance.get("query_text_view_policy")
                                != "max_query_anchor_coverage_then_earliest_window"))
                        or (candidate_window_provenance and (
                            not isinstance(selection_provenance.get(
                                "candidate_text_views_digest"), str)
                            or not re.fullmatch(r"sha256:[0-9a-f]{64}",
                                selection_provenance[
                                    "candidate_text_views_digest"])
                            or selection_provenance.get(
                                "candidate_text_view_max_chars")
                                != COGNITION_SEMANTIC_QUERY_VIEW_CHARS
                            or selection_provenance.get(
                                "candidate_text_view_overlap_chars")
                                != COGNITION_SEMANTIC_QUERY_VIEW_OVERLAP_CHARS
                            or selection_provenance.get("candidate_text_view_policy")
                                != "max_query_anchor_coverage_then_earliest_window"))
                        or (token_preflight_provenance and
                            selection_provenance.get("input_token_limit_policy") !=
                                "preflight_all_inputs_against_model_max_seq_length_with_explicit_empty_prompt_or_reject_batch:v2")
                        or (not semantic_provenance and selection_provenance.get(
                            "selection_policy") in semantic_policies)
                        or tuple(selected_binding_ids) != tuple(
                            item.get("binding_id") for item in context_binding_rows)
                        or (selection_provenance.get("selection_policy") in
                                LEXICAL_CONTEXT_SELECTION_POLICY_IDS
                            and selection_provenance.get("query_digest") is None)):
                    raise EpistemicStateError(
                        "epistemic_semantic_unverified_context_selection_provenance_invalid")
            for context_binding_raw in context_binding_rows:
                if not isinstance(context_binding_raw, Mapping):
                    raise EpistemicStateError(
                        "epistemic_semantic_unverified_context_projection_invalid")
                context_binding = _normalize_binding_record(context_binding_raw)
                expected_context_binding = make_evidence_binding(**{
                    key: value for key, value in asdict(context_binding).items()
                    if key not in {"binding_id", "binding_digest", "schema_version"}})
                if (context_binding != expected_context_binding
                        or context_binding.proposition_id != state.proposition_id
                        or context_binding.binding_id in all_binding_rows
                        or not (
                            (context_binding.source_class == "operator_input"
                                and context_binding.source_schema
                                    == "sentientos.local_operator_feedback:v5"
                                and context_binding.reliability_posture
                                    == "operator_assertion_unverified_context_only")
                            or (schema == COGNITIVE_PROJECTION_SCHEMA_V10
                                and _is_embodied_lineage_context(context_binding)))
                        or (schema == COGNITIVE_PROJECTION_SCHEMA_V6
                            and (context_binding.schema_version != BINDING_SCHEMA
                                or context_binding.unverified_context_text is not None))
                        or (schema in {COGNITIVE_PROJECTION_SCHEMA_V7,
                                COGNITIVE_PROJECTION_SCHEMA_V8,
                                COGNITIVE_PROJECTION_SCHEMA_V9,
                                COGNITIVE_PROJECTION_SCHEMA_V10}
                            and context_binding.schema_version not in {
                                BINDING_SCHEMA, BINDING_SCHEMA_V2})
                        or (context_binding.schema_version == BINDING_SCHEMA_V2
                            and (not isinstance(context_binding.unverified_context_text, str)
                                or not context_binding.unverified_context_text.strip()))
                        or context_binding.evidence_relation != "contextualizes"
                        or context_binding.dependency_kind != "unknown_dependency"
                        or context_binding.withdrawn
                        or context_binding.superseded_by is not None
                        or not _has_false_authority(context_binding.authority)):
                    raise EpistemicStateError(
                        "epistemic_semantic_unverified_context_join_invalid")
                context_bindings.append(context_binding)
            context_chronology = [(_observation_time_order_key(item.observation_time),
                item.binding_id) for item in context_bindings]
            if (context_chronology != sorted(context_chronology)
                    or len({item.binding_id for item in context_bindings})
                        != len(context_bindings)):
                raise EpistemicStateError(
                    "epistemic_semantic_unverified_context_order_invalid")
    if schema in {COGNITIVE_PROJECTION_SCHEMA_V8,
            COGNITIVE_PROJECTION_SCHEMA_V9, COGNITIVE_PROJECTION_SCHEMA_V10}:
        if (not isinstance(relation_rows_raw, (list, tuple))
                or len(relation_rows_raw) > MAX_EPISTEMIC_RECORDS_PER_COLLECTION):
            raise EpistemicStateError("epistemic_semantic_relation_projection_invalid")
        selected_ids = set(raw.get("proposition_ids", ()))
        known_projection_ids = set(selected_ids)
        if isinstance(omission_manifest, Mapping):
            known_projection_ids.update(row["proposition_id"] for row in
                omission_manifest.get("omitted_state_identities", ())
                if isinstance(row, Mapping) and isinstance(row.get("proposition_id"), str))
        seen_relation_digests: set[str] = set()
        ordered_relation_keys = []
        for relation_row in relation_rows_raw:
            base_fields = {"source_proposition_id", "target_proposition_id",
                "relation", "recorded_at", "relation_digest"}
            if not isinstance(relation_row, Mapping):
                raise EpistemicStateError("epistemic_semantic_relation_projection_invalid")
            source_proposition_id = relation_row.get("source_proposition_id")
            target_proposition_id = relation_row.get("target_proposition_id")
            if (not _valid_identity(source_proposition_id, "proposition")
                    or not _valid_identity(target_proposition_id, "proposition")
                    or source_proposition_id == target_proposition_id):
                raise EpistemicStateError(
                    "epistemic_semantic_relation_projection_invalid")
            endpoint_ids = {source_proposition_id, target_proposition_id}
            omitted_endpoint_ids = endpoint_ids - selected_ids
            expected_fields = (base_fields | {"omitted_endpoint_proposition"}
                if omitted_endpoint_ids else base_fields)
            if (set(relation_row) != expected_fields
                    or not _valid_identity(relation_row.get("source_proposition_id"), "proposition")
                    or not _valid_identity(relation_row.get("target_proposition_id"), "proposition")
                    or relation_row.get("source_proposition_id") == relation_row.get("target_proposition_id")
                    or relation_row.get("relation") not in RELATIONS
                    or not isinstance(relation_row.get("recorded_at"), str)
                    or not {relation_row["source_proposition_id"],
                        relation_row["target_proposition_id"]} <= known_projection_ids
                    or not selected_ids.intersection((relation_row["source_proposition_id"],
                        relation_row["target_proposition_id"]))):
                raise EpistemicStateError("epistemic_semantic_relation_projection_invalid")
            if omitted_endpoint_ids:
                if len(omitted_endpoint_ids) != 1:
                    raise EpistemicStateError("epistemic_semantic_relation_projection_invalid")
                try:
                    peer_raw = relation_row["omitted_endpoint_proposition"]
                    peer = EpistemicProposition(**dict(peer_raw))
                    expected_peer = make_proposition(**{key: value for key, value in
                        asdict(peer).items() if key not in {
                            "proposition_id", "proposition_digest", "schema_version"}})
                except (KeyError, TypeError, ValueError) as exc:
                    raise EpistemicStateError(
                        "epistemic_semantic_relation_peer_proposition_invalid") from exc
                if (peer != expected_peer
                        or peer.proposition_id != next(iter(omitted_endpoint_ids))):
                    raise EpistemicStateError(
                        "epistemic_semantic_relation_peer_proposition_invalid")
            try:
                relation_tick = int(_aware_instant(relation_row["recorded_at"]).timestamp())
            except (ValueError, OverflowError, OSError) as exc:
                raise EpistemicStateError("epistemic_semantic_relation_projection_invalid") from exc
            if relation_tick < 0:
                raise EpistemicStateError("epistemic_semantic_relation_chronology_invalid")
            relation_base = {key: relation_row[key] for key in base_fields
                - {"relation_digest"}}
            expected_relation_digest = digest(relation_base)
            if (relation_row["relation_digest"] != expected_relation_digest
                    or expected_relation_digest in seen_relation_digests):
                raise EpistemicStateError("epistemic_semantic_relation_digest_mismatch")
            seen_relation_digests.add(expected_relation_digest)
            ordered_relation_keys.append((relation_row["source_proposition_id"],
                relation_row["target_proposition_id"], relation_row["relation"],
                relation_row["relation_digest"]))
        if ordered_relation_keys != sorted(ordered_relation_keys):
            raise EpistemicStateError("epistemic_semantic_relation_order_invalid")
    source_ticks = list(event_ticks)
    if (schema in {COGNITIVE_PROJECTION_SCHEMA_V3, COGNITIVE_PROJECTION_SCHEMA_V4}
            or (schema in {COGNITIVE_PROJECTION_SCHEMA_V5,
                    COGNITIVE_PROJECTION_SCHEMA_V6,
                    COGNITIVE_PROJECTION_SCHEMA_V7,
                    COGNITIVE_PROJECTION_SCHEMA_V8, COGNITIVE_PROJECTION_SCHEMA_V9, COGNITIVE_PROJECTION_SCHEMA_V10}
                and omission_manifest is not None)):
        if not isinstance(omission_manifest, Mapping):
            raise EpistemicStateError("epistemic_projection_omission_manifest_invalid")
        omitted_identities = omission_manifest.get("omitted_state_identities")
        if not isinstance(omitted_identities, (list, tuple)):
            raise EpistemicStateError("epistemic_projection_omission_manifest_invalid")
        source_ticks.extend(row["update_tick"] for row in omitted_identities)
    if max(source_ticks) != raw["source_tick"]:
        raise EpistemicStateError("epistemic_semantic_source_tick_mismatch")
    if (raw.get("evidence_only") is not False or raw.get("prior_position_only") is not True
            or raw.get("current_truth") is not False
            or any(raw.get(key) is not False for key in ("authority", "policy", "goal"))):
        raise EpistemicStateError("epistemic_projection_authority_invalid")
    payload = {key: raw[key] for key in ("source_tick", "proposition_ids", "state_ids",
        "state_digests", "generations", "evidence_set_digests", "states")}
    payload.update({"schema_version": schema, "current_tick": raw["current_tick"],
        "propositions": props_raw, "active_evidence_bindings": active_raw,
        "removed_evidence_bindings": removed_raw, "update_events": events_raw,
        "evidence_only": False, "prior_position_only": True, "current_truth": False,
        "authority": False, "policy": False, "goal": False})
    if schema in {COGNITIVE_PROJECTION_SCHEMA_V5,
            COGNITIVE_PROJECTION_SCHEMA_V6,
            COGNITIVE_PROJECTION_SCHEMA_V7, COGNITIVE_PROJECTION_SCHEMA_V8, COGNITIVE_PROJECTION_SCHEMA_V9, COGNITIVE_PROJECTION_SCHEMA_V10}:
        payload["calibration_histories"] = calibration_histories_raw
    if schema in {COGNITIVE_PROJECTION_SCHEMA_V6,
            COGNITIVE_PROJECTION_SCHEMA_V7, COGNITIVE_PROJECTION_SCHEMA_V8, COGNITIVE_PROJECTION_SCHEMA_V9, COGNITIVE_PROJECTION_SCHEMA_V10}:
        payload["unverified_context_evidence"] = unverified_context_raw
    if schema in {COGNITIVE_PROJECTION_SCHEMA_V8,
            COGNITIVE_PROJECTION_SCHEMA_V9, COGNITIVE_PROJECTION_SCHEMA_V10}:
        payload["proposition_relations"] = relation_rows_raw
    if schema in {COGNITIVE_PROJECTION_SCHEMA_V9,
            COGNITIVE_PROJECTION_SCHEMA_V10}:
        payload["update_candidate_histories"] = update_candidate_histories_raw
    if (schema in {COGNITIVE_PROJECTION_SCHEMA_V3, COGNITIVE_PROJECTION_SCHEMA_V4}
            or (schema in {COGNITIVE_PROJECTION_SCHEMA_V5,
                    COGNITIVE_PROJECTION_SCHEMA_V6,
                    COGNITIVE_PROJECTION_SCHEMA_V7,
                    COGNITIVE_PROJECTION_SCHEMA_V8, COGNITIVE_PROJECTION_SCHEMA_V9, COGNITIVE_PROJECTION_SCHEMA_V10}
                and omission_manifest is not None)):
        if not isinstance(omission_manifest, Mapping):
            raise EpistemicStateError("epistemic_projection_omission_manifest_invalid")
        payload["omission_manifest"] = dict(omission_manifest)
    identity = _identity("epistemic-projection", payload)
    if (identity[0], identity[1]) != (raw.get("projection_id"), raw.get("projection_digest")):
        raise EpistemicStateError("epistemic_semantic_projection_digest_mismatch")


def semantic_packets_for_projection(projection: EpistemicCognitiveProjection) -> tuple[dict[str, Any], ...]:
    """Return exact canonical packets; callers may select only whole packets."""
    validate_cognitive_projection(projection, require_meaning=True)
    assert isinstance(projection, MeaningBearingEpistemicCognitiveProjection)
    packets = []
    calibration_histories = (projection.calibration_histories
        if projection.schema_version in {COGNITIVE_PROJECTION_SCHEMA_V5,
                COGNITIVE_PROJECTION_SCHEMA_V6,
                COGNITIVE_PROJECTION_SCHEMA_V7,
                COGNITIVE_PROJECTION_SCHEMA_V8, COGNITIVE_PROJECTION_SCHEMA_V9, COGNITIVE_PROJECTION_SCHEMA_V10} else tuple(
            {"events": (), "evidence_bindings": (), "omitted_count": 0,
                "omitted_identity_digest": digest([])}
            for _ in projection.states))
    context_histories = (projection.unverified_context_evidence
        if projection.schema_version in {COGNITIVE_PROJECTION_SCHEMA_V6,
                COGNITIVE_PROJECTION_SCHEMA_V7,
                COGNITIVE_PROJECTION_SCHEMA_V8, COGNITIVE_PROJECTION_SCHEMA_V9, COGNITIVE_PROJECTION_SCHEMA_V10} else tuple(
            {"bindings": (), "omitted_count": 0,
                "omitted_identity_digest": digest([])}
            for _ in projection.states))
    candidate_histories = (projection.update_candidate_histories
        if projection.schema_version in {COGNITIVE_PROJECTION_SCHEMA_V9,
                COGNITIVE_PROJECTION_SCHEMA_V10} else tuple(
            {"candidates": (), "omitted_count": 0,
                "omitted_identity_digest": digest([])}
            for _ in projection.states))
    for proposition, state, bindings, removed, event_history, calibration_history, context_history, candidate_history in zip(projection.propositions,
            projection.states, projection.active_evidence_bindings,
            projection.removed_evidence_bindings, projection.update_events,
            calibration_histories, context_histories, candidate_histories):
        support_ids = {item["binding_id"] for item in bindings
            if _binding_supports_position(_normalize_binding_record(item))}
        contradiction_ids = {item["binding_id"] for item in bindings
            if _binding_contradicts_position(_normalize_binding_record(item))}
        packet_schema = (COGNITIVE_PACKET_SCHEMA_V4
            if projection.schema_version == COGNITIVE_PROJECTION_SCHEMA_V7 else
            COGNITIVE_PACKET_SCHEMA_V3
            if projection.schema_version == COGNITIVE_PROJECTION_SCHEMA_V6 else
            COGNITIVE_PACKET_SCHEMA_V2
            if projection.schema_version == COGNITIVE_PROJECTION_SCHEMA_V5 else
            COGNITIVE_PACKET_SCHEMA_V5
            if projection.schema_version == COGNITIVE_PROJECTION_SCHEMA_V8 else
            COGNITIVE_PACKET_SCHEMA_V7
            if projection.schema_version == COGNITIVE_PROJECTION_SCHEMA_V10 else
            COGNITIVE_PACKET_SCHEMA_V6
            if projection.schema_version == COGNITIVE_PROJECTION_SCHEMA_V9 else
            COGNITIVE_PACKET_SCHEMA)
        packet = {"schema_version": packet_schema,
            "proposition": dict(proposition), "state": dict(state),
            "statement_posture": "display_wording_not_proposition_identity",
            "active_evidence_bindings": [dict(item) for item in bindings],
            "evidence_posture": dict(evidence_posture(
                tuple(_normalize_binding_record(item) for item in bindings),
                dependency_catalog=tuple(_normalize_binding_record(item)
                    for item in (*bindings, *removed)))),
            "supporting_evidence": [item["binding_id"] for item in bindings
                if item["binding_id"] in support_ids],
            "contradicting_evidence": [item["binding_id"] for item in bindings
                if item["binding_id"] in contradiction_ids],
            "removed_evidence_history": [dict(item) for item in removed],
            "update_event_history": [dict(item) for item in event_history],
            "last_update_event": dict(event_history[-1]),
            "applicability": {"temporal_scope": proposition["temporal_scope"],
                "context_scope": proposition["context_scope"],
                "source_update_tick": event_history[-1]["tick"],
                "current_tick_cutoff": projection.current_tick},
            "interpretation_posture": "canonical_prior_position_not_current_truth",
            "authority": False, "policy": False, "goal": False}
        if projection.schema_version in {COGNITIVE_PROJECTION_SCHEMA_V8,
                COGNITIVE_PROJECTION_SCHEMA_V9, COGNITIVE_PROJECTION_SCHEMA_V10}:
            packet["proposition_relations"] = [dict(item) for item in
                projection.proposition_relations if proposition["proposition_id"] in {
                    item["source_proposition_id"], item["target_proposition_id"]}]
            packet["relation_interpretation"] = (
                "recorded_prior_link_not_truth_or_authority")
        if projection.schema_version in {COGNITIVE_PROJECTION_SCHEMA_V9,
                COGNITIVE_PROJECTION_SCHEMA_V10}:
            packet.update({
                "update_candidate_history": [dict(item)
                    for item in candidate_history["candidates"]],
                "omitted_update_candidate_count": candidate_history["omitted_count"],
                "omitted_update_candidate_identity_digest": (
                    candidate_history["omitted_identity_digest"]),
                "update_candidate_interpretation": (
                    "historical_proposal_not_evidence_truth_or_authority"),
            })
        if projection.schema_version in {COGNITIVE_PROJECTION_SCHEMA_V5,
                COGNITIVE_PROJECTION_SCHEMA_V6,
                COGNITIVE_PROJECTION_SCHEMA_V7, COGNITIVE_PROJECTION_SCHEMA_V8, COGNITIVE_PROJECTION_SCHEMA_V9, COGNITIVE_PROJECTION_SCHEMA_V10}:
            calibration_evidence = {
                item["binding_id"]: _normalize_binding_record(item)
                for item in (*bindings, *removed,
                    *calibration_history["evidence_bindings"])}
            calibration_outcomes = []
            for item in calibration_history["events"]:
                outcome = dict(item)
                outcome["evidence_consistency"] = _calibration_evidence_consistency(
                    outcome, calibration_evidence)
                calibration_outcomes.append(outcome)
            packet.update({
                "calibration_outcomes": calibration_outcomes,
                "calibration_evidence_bindings": [dict(item) for item in
                    calibration_history["evidence_bindings"]],
                "omitted_calibration_count": calibration_history["omitted_count"],
                "omitted_calibration_identity_digest": (
                    calibration_history["omitted_identity_digest"]),
                "calibration_posture": (
                    "historical_outcome_comparisons_not_current_truth")})
        if (projection.schema_version in {COGNITIVE_PROJECTION_SCHEMA_V6,
                COGNITIVE_PROJECTION_SCHEMA_V7, COGNITIVE_PROJECTION_SCHEMA_V8,
                COGNITIVE_PROJECTION_SCHEMA_V9, COGNITIVE_PROJECTION_SCHEMA_V10}
                and (context_history["bindings"]
                    or context_history["omitted_count"])):
            packet.update({
                "unverified_context_evidence_bindings": [dict(item)
                    for item in context_history["bindings"]],
                "omitted_unverified_context_evidence_count": (
                    context_history["omitted_count"]),
                "omitted_unverified_context_identity_digest": (
                    context_history["omitted_identity_digest"]),
                "unverified_context_interpretation": (
                    "context_only_not_state_evidence_or_truth"
                    if projection.schema_version == COGNITIVE_PROJECTION_SCHEMA_V10
                    else "operator_context_only_not_state_evidence_or_truth"),
            })
            if "selection_provenance" in context_history:
                packet["unverified_context_selection_provenance"] = {
                    **dict(context_history["selection_provenance"]),
                    "selected_binding_ids": list(context_history[
                        "selection_provenance"]["selected_binding_ids"]),
                }
        packet_identity = _identity("epistemic-packet", packet)
        packets.append({**packet, "packet_id": packet_identity[0],
            "packet_digest": packet_identity[1]})
    return tuple(packets)


@dataclass(frozen=True)
class EpistemicUpdateCandidate:
    candidate_id: str; proposition_id: str; predecessor_state_digest: str | None; proposed_stance: str
    evidence_binding_ids: tuple[str, ...]; reason: str; rationale: str; uncertainty: str
    model_id: str | None; authority: Mapping[str, bool]; schema_version: str = CANDIDATE_SCHEMA
    proposer_kind: str | None = None; proposer_id: str | None = None

    def payload(self) -> dict[str, Any]:
        value = asdict(self); value.pop("candidate_id"); return value

    @property
    def candidate_digest(self) -> str:
        return _identity("epistemic-candidate", self.payload())[1]


def make_epistemic_update_candidate(**kwargs: Any) -> EpistemicUpdateCandidate:
    """Construct a proposal identity without conferring runtime authority."""
    kwargs.setdefault("authority", dict(FALSE_AUTHORITY))
    if "schema_version" not in kwargs and kwargs.get("model_id"):
        kwargs["schema_version"] = LEGACY_CANDIDATE_SCHEMA
    raw = EpistemicUpdateCandidate("", **kwargs)
    if (not _valid_identity(raw.proposition_id, "proposition")
            or (raw.predecessor_state_digest is not None
                and (not isinstance(raw.predecessor_state_digest, str)
                    or re.fullmatch(r"sha256:[0-9a-f]{64}",
                        raw.predecessor_state_digest) is None))
            or not isinstance(raw.proposed_stance, str)
            or raw.proposed_stance not in STANCES
            or not isinstance(raw.reason, str)
            or raw.reason not in UPDATE_REASONS
            or not isinstance(raw.uncertainty, str)
            or raw.uncertainty not in {"low", "medium", "high", "unknown"}
            or not isinstance(raw.rationale, str)
            or not raw.rationale.strip() or len(raw.rationale) > 4000
            or not isinstance(raw.schema_version, str)
            or raw.schema_version not in {CANDIDATE_SCHEMA, LEGACY_CANDIDATE_SCHEMA}
            or not isinstance(raw.evidence_binding_ids, (list, tuple))
            or any(not _valid_identity(item, "evidence")
                for item in raw.evidence_binding_ids)
            or len(raw.evidence_binding_ids) != len(set(raw.evidence_binding_ids))):
        raise EpistemicStateError("epistemic_candidate_shape_invalid")
    if raw.schema_version == LEGACY_CANDIDATE_SCHEMA:
        if (not isinstance(raw.model_id, str) or not raw.model_id.strip()
                or len(raw.model_id) > 256 or raw.proposer_kind is not None
                or raw.proposer_id is not None):
            raise EpistemicStateError("epistemic_candidate_shape_invalid")
    elif (raw.model_id is not None or raw.proposer_kind != "deterministic_rule"
            or not isinstance(raw.proposer_id, str)
            or not raw.proposer_id.strip() or len(raw.proposer_id) > 256):
        raise EpistemicStateError("epistemic_candidate_shape_invalid")
    if (not raw.evidence_binding_ids and raw.reason != "initialization"
            and not (raw.reason == "evidence_withdrawal"
                     and raw.proposed_stance == "unknown")):
        raise EpistemicStateError("epistemic_candidate_evidence_required")
    _authority(raw.authority)
    candidate_id, _ = _identity("epistemic-candidate", raw.payload())
    candidate = replace(raw, candidate_id=candidate_id)
    if len(canonical_bytes(asdict(candidate))) > MAX_EPISTEMIC_RECORD_BYTES:
        raise EpistemicStateError("epistemic_record_size_limit_exceeded")
    return candidate


@dataclass(frozen=True)
class EpistemicUpdateEvent:
    event_id: str; event_digest: str; proposition_id: str; prior_state_digest: str | None
    successor_state_digest: str; reason: str; added_binding_ids: tuple[str, ...]
    removed_binding_ids: tuple[str, ...]; dependency_changes: Mapping[str, str]
    reliability_changes: Mapping[str, str]; update_rule_revision: str | None
    candidate_id: str | None; validation_result: str; correlation_id: str; tick: int
    generation: int; authority: Mapping[str, bool]; schema_version: str = UPDATE_SCHEMA

    def payload(self) -> dict[str, Any]:
        value = asdict(self); value.pop("event_id"); value.pop("event_digest"); return value

    def identity_payload(self) -> dict[str, Any]:
        """Break the state/event mutual reference while retaining the successor field."""
        value = self.payload(); value.pop("successor_state_digest"); return value


@dataclass(frozen=True)
class EpistemicCalibrationEvent:
    calibration_id: str; calibration_digest: str; proposition_id: str; forecast_artifact_id: str
    forecast_state_digest: str; observed_outcome_id: str; comparison_result: str
    source_binding_ids: tuple[str, ...]; resolved_at: str; authority: Mapping[str, bool]
    schema_version: str = CALIBRATION_SCHEMA

    def payload(self) -> dict[str, Any]:
        value = asdict(self); value.pop("calibration_id"); value.pop("calibration_digest"); return value


def _write_new(path: Path, value: Mapping[str, Any]) -> None:
    data = canonical_bytes(value) + b"\n"
    if len(data) > MAX_EPISTEMIC_RECORD_BYTES:
        raise EpistemicStateError("epistemic_record_size_limit_exceeded")
    if os.name == "nt":
        try:
            root_identity = observe_private_directory_identity(path.parent)
            publish_immutable_replay_bytes(path, data,
                max_bytes=MAX_EPISTEMIC_RECORD_BYTES, max_entries=8192,
                expected_root_identity=root_identity,
                filename_policy="epistemic_" + path.parent.name)
            return
        except WindowsHandleCustodyError as exc:
            raise EpistemicStateError("epistemic_custody_root_invalid") from exc
        except WindowsReplayCustodyError as exc:
            if str(exc) == "replay_owner_record_conflict":
                raise EpistemicStateError("immutable_record_collision") from exc
            raise EpistemicStateError("epistemic_publication_failed") from exc
    try:
        publish_immutable_bytes(
            path, data, max_bytes=MAX_EPISTEMIC_RECORD_BYTES,
            collision_code="immutable_record_collision")
    except PrivateFileCustodyError as exc:
        if exc.code == "publication_unsupported":
            raise EpistemicStateError("epistemic_publication_unsupported_platform") from exc
        if exc.code == "payload_size_limit_exceeded":
            raise EpistemicStateError("epistemic_record_size_limit_exceeded") from exc
        if exc.code == "immutable_record_collision":
            raise EpistemicStateError("immutable_record_collision") from exc
        raise EpistemicStateError("epistemic_custody_root_invalid") from exc


def _read_record_bytes(path: Path) -> bytes:
    if os.name == "nt":
        try:
            entries = read_regular_files(path.parent,
                max_entries=1, max_file_bytes=MAX_EPISTEMIC_RECORD_BYTES,
                max_total_bytes=MAX_EPISTEMIC_RECORD_BYTES, selected_names=(path.name,),
                require_private_acl=True)
        except WindowsHandleCustodyError as exc:
            raise EpistemicStateError("epistemic_record_windows_recovery_failed") from exc
        if len(entries) != 1 or entries[0][0] != path.name:
            raise FileNotFoundError(path)
        return entries[0][1]
    directory_fd: int | None = None
    try:
        directory_fd = open_private_directory(path.parent, create=False)
        return read_private_file_at(
            directory_fd, path.name, max_bytes=MAX_EPISTEMIC_RECORD_BYTES,
            require_private_mode=True)
    except PrivateFileCustodyError as exc:
        if exc.code == "file_missing":
            raise FileNotFoundError(path) from exc
        if exc.code == "file_unbounded_or_not_private":
            raise EpistemicStateError("epistemic_record_unbounded_or_not_regular") from exc
        raise EpistemicStateError("epistemic_record_custody_invalid") from exc
    finally:
        if directory_fd is not None:
            os.close(directory_fd)


class PersistentEpistemicStateOwner:
    """Explicit-root immutable custody with verified reconstruction and CAS."""
    def __init__(self, root: str | Path, *, allowed_namespaces: Sequence[str]) -> None:
        self.root = Path(root); self.allowed_namespaces = frozenset(allowed_namespaces)
        self._published_mutation_bound_state_digests: set[str] = set()
        self._verified_mutation_bound_state_digests: set[str] = set()
        self._incomplete_admission_bound_transactions = 0
        if not self.allowed_namespaces: raise EpistemicStateError("allowed_namespaces_required")
        if self.root.is_symlink(): raise EpistemicStateError("epistemic_custody_root_invalid")
        if os.name == "nt":
            try:
                try:
                    self.root.lstat()
                except FileNotFoundError:
                    pass
                self.root = ensure_private_child_directory(
                    self.root.parent, self.root.name)
                for part in RECORD_COLLECTIONS:
                    ensure_private_child_directory(self.root, part)
            except (WindowsHandleCustodyError, OSError) as exc:
                raise EpistemicStateError("epistemic_custody_root_invalid") from exc
            self.verify()
            return
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self.root.is_symlink() or not self.root.is_dir(): raise EpistemicStateError("epistemic_custody_root_invalid")
        for part in RECORD_COLLECTIONS:
            directory = self.root / part
            directory.mkdir(parents=True, exist_ok=True, mode=0o700)
            if directory.is_symlink() or not directory.is_dir(): raise EpistemicStateError("epistemic_collection_invalid")
        self.verify()

    def _read(self, kind: str) -> list[dict[str, Any]]:
        values = []
        for filename, data in self._collection_bytes(kind):
            try:
                value = json.loads(data.decode("utf-8"))
            except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
                raise EpistemicStateError("epistemic_history_corrupt") from exc
            if not isinstance(value, dict):
                raise EpistemicStateError("epistemic_history_corrupt")
            if canonical_bytes(value) + b"\n" != data:
                raise EpistemicStateError("epistemic_record_noncanonical")
            if not self._collection_identity_matches(kind, value, filename):
                raise EpistemicStateError("epistemic_record_path_identity_mismatch")
            values.append(value)
        return values

    @staticmethod
    def _collection_identity_matches(kind: str, value: Mapping[str, Any], filename: str) -> bool:
        if kind == "propositions":
            identity = value.get("proposition_id")
            if not _valid_identity(identity, "proposition"): return False
            expected = f"{identity}.json"
        elif kind == "bindings":
            identity = value.get("binding_id")
            if not _valid_identity(identity, "evidence"): return False
            expected = f"{identity}.json"
        elif kind == "states":
            generation, identity = value.get("generation"), value.get("state_id")
            if (not isinstance(generation, int) or isinstance(generation, bool) or generation < 0
                    or not _valid_identity(identity, "epistemic-state")):
                return False
            expected = f"{generation:012d}-{identity}.json"
        elif kind == "updates":
            generation, identity = value.get("generation"), value.get("event_id")
            if (not isinstance(generation, int) or isinstance(generation, bool) or generation < 0
                    or not _valid_identity(identity, "epistemic-update")):
                return False
            expected = f"{generation:012d}-{identity}.json"
        elif kind == "relations":
            expected = f"{digest(value)[7:]}.json"
        elif kind == "calibrations":
            identity = value.get("calibration_id")
            if not _valid_identity(identity, "epistemic-calibration"): return False
            expected = f"{identity}.json"
        elif kind == "transactions":
            transaction_keys = tuple(key for key in (
                "state", "event", "mutation_binding", "candidate") if key in value)
            transaction_semantic = {key: value.get(key) for key in transaction_keys}
            identity, transaction_digest = _identity("epistemic-transaction", transaction_semantic)
            if (value.get("transaction_id") != identity
                    or value.get("transaction_digest") != transaction_digest):
                return False
            expected = f"{identity.split(':', 1)[1]}.json"
        else:
            return False
        # Windows forbids ':' in file names. Its writer substitutes '-' for
        # identity separators; both spellings remain verifiable across hosts.
        return filename in {expected, expected.replace(":", "-")}

    def _record_path(self, kind: str, filename: str) -> Path:
        if kind not in RECORD_COLLECTIONS:
            raise EpistemicStateError("epistemic_collection_invalid")
        if os.name == "nt":
            filename = filename.replace(":", "-")
        return self.root / kind / filename

    def _collection_bytes(self, kind: str) -> tuple[tuple[str, bytes], ...]:
        if kind not in RECORD_COLLECTIONS or self.root.is_symlink():
            raise EpistemicStateError("epistemic_custody_root_invalid")
        directory = self.root / kind
        try:
            entries_mode = directory.lstat()
            if not stat.S_ISDIR(entries_mode.st_mode):
                raise EpistemicStateError("epistemic_collection_invalid")
        except FileNotFoundError:
            return ()
        except OSError as exc:
            raise EpistemicStateError("epistemic_collection_invalid") from exc
        if os.name == "nt":
            try:
                return tuple(read_regular_files(directory,
                    max_entries=MAX_EPISTEMIC_RECORDS_PER_COLLECTION,
                    max_file_bytes=MAX_EPISTEMIC_RECORD_BYTES,
                    max_total_bytes=MAX_EPISTEMIC_COLLECTION_BYTES,
                    require_private_acl=True))
            except WindowsHandleCustodyError as exc:
                raise EpistemicStateError("epistemic_collection_windows_recovery_failed") from exc

        directory_fd: int | None = None
        try:
            directory_fd = open_private_directory(directory, create=False)
            opened = os.fstat(directory_fd)
            if (not stat.S_ISDIR(opened.st_mode) or opened.st_ino != entries_mode.st_ino
                    or opened.st_dev != entries_mode.st_dev):
                raise EpistemicStateError("epistemic_collection_changed_during_read")
            names = list_bounded_json_names_at(
                directory_fd, max_entries=MAX_EPISTEMIC_RECORDS_PER_COLLECTION,
                max_directory_entries=MAX_EPISTEMIC_RECORDS_PER_COLLECTION + 1024)

            records: list[tuple[str, bytes]] = []
            total = 0
            for name in names:
                try:
                    data = read_private_file_at(
                        directory_fd, name, max_bytes=MAX_EPISTEMIC_RECORD_BYTES,
                        require_private_mode=True)
                except PrivateFileCustodyError as exc:
                    if exc.code == "file_unbounded_or_not_private":
                        raise EpistemicStateError("epistemic_record_unbounded_or_not_regular") from exc
                    raise EpistemicStateError("epistemic_collection_changed_during_read") from exc
                total += len(data)
                if total > MAX_EPISTEMIC_COLLECTION_BYTES:
                    raise EpistemicStateError("epistemic_collection_size_limit_exceeded")
                records.append((name, data))
            after = os.fstat(directory_fd)
            if (after.st_ino != opened.st_ino or after.st_dev != opened.st_dev
                    or after.st_mtime_ns != opened.st_mtime_ns
                    or after.st_ctime_ns != opened.st_ctime_ns):
                raise EpistemicStateError("epistemic_collection_changed_during_read")
            return tuple(records)
        except EpistemicStateError:
            raise
        except PrivateFileCustodyError as exc:
            if exc.code in {"directory_entry_limit_exceeded", "directory_file_count_limit_exceeded"}:
                raise EpistemicStateError("epistemic_record_count_limit_exceeded") from exc
            raise EpistemicStateError("epistemic_collection_custody_invalid") from exc
        except OSError as exc:
            raise EpistemicStateError("epistemic_collection_unavailable") from exc
        finally:
            if directory_fd is not None:
                os.close(directory_fd)

    def _recover_transactions(self, *, repair: bool = True) -> int:
        """Validate transactions and optionally publish storage-only state/event pairs."""
        incomplete_admission_bound = 0
        published_mutation_bound_state_digests: set[str] = set()
        prepared: list[tuple[EpistemicState, EpistemicUpdateEvent]] = []
        generation_bindings: dict[tuple[str, int], tuple[str, str, str]] = {}
        admission_bound_state_digests: set[str] = set()
        for raw in self._read("transactions"):
            expected_transaction_fields = {"transaction_id", "transaction_digest", "state", "event"}
            if "mutation_binding" in raw:
                expected_transaction_fields.add("mutation_binding")
            if "candidate" in raw:
                expected_transaction_fields.add("candidate")
            if set(raw) != expected_transaction_fields:
                raise EpistemicStateError("epistemic_transaction_shape_invalid")
            state_raw, event_raw = raw.get("state"), raw.get("event")
            if not isinstance(state_raw, dict) or not isinstance(event_raw, dict):
                raise EpistemicStateError("epistemic_transaction_shape_invalid")
            semantic: dict[str, Any] = {"state": state_raw, "event": event_raw}
            if "mutation_binding" in raw:
                semantic["mutation_binding"] = raw.get("mutation_binding")
            candidate = None
            if "candidate" in raw:
                try:
                    candidate_raw = dict(raw["candidate"])
                    candidate_raw["evidence_binding_ids"] = tuple(
                        candidate_raw["evidence_binding_ids"])
                    candidate = EpistemicUpdateCandidate(**candidate_raw)
                    expected_candidate = make_epistemic_update_candidate(**{
                        key: value for key, value in asdict(candidate).items()
                        if key != "candidate_id"})
                except (KeyError, TypeError, ValueError) as exc:
                    raise EpistemicStateError(
                        "epistemic_transaction_candidate_invalid") from exc
                if candidate != expected_candidate:
                    raise EpistemicStateError(
                        "epistemic_transaction_candidate_digest_mismatch")
                semantic["candidate"] = raw["candidate"]
            transaction_id, transaction_digest = _identity("epistemic-transaction", semantic)
            if (raw.get("transaction_id"), raw.get("transaction_digest")) != (
                    transaction_id, transaction_digest):
                raise EpistemicStateError("epistemic_transaction_digest_mismatch")
            try:
                normalized_state = dict(state_raw)
                normalized_state["support_binding_ids"] = tuple(normalized_state["support_binding_ids"])
                normalized_state["contradiction_binding_ids"] = tuple(normalized_state["contradiction_binding_ids"])
                _validate_confidence_payload(normalized_state.get("confidence"))
                normalized_event = dict(event_raw)
                normalized_event["added_binding_ids"] = tuple(normalized_event["added_binding_ids"])
                normalized_event["removed_binding_ids"] = tuple(normalized_event["removed_binding_ids"])
                state = EpistemicState(**normalized_state)
                event = _normalize_update_record(normalized_event)
            except (KeyError, TypeError, ValueError) as exc:
                raise EpistemicStateError("epistemic_transaction_record_invalid") from exc
            expected_state = _identity("epistemic-state", state.payload())
            expected_event = _identity("epistemic-update", event.identity_payload())
            if ((state.state_id, state.state_digest) != expected_state
                    or (event.event_id, event.event_digest) != expected_event
                    or state.schema_version not in {
                        STATE_SCHEMA_V1, STATE_SCHEMA_V2, STATE_SCHEMA}
                    or event.schema_version != UPDATE_SCHEMA
                    or state.proposition_id != event.proposition_id
                    or type(state.generation) is not int or state.generation < 0
                    or type(event.generation) is not int or event.generation < 0
                    or state.generation != event.generation
                    or state.predecessor_state_digest != event.prior_state_digest
                    or state.state_digest != event.successor_state_digest
                    or state.last_update_event_id != event.event_id
                    or type(event.tick) is not int or event.tick < 0
                    or state.stance not in STANCES
                    or event.reason not in UPDATE_REASONS
                    or not _has_false_authority(state.authority)
                    or not _has_false_authority(event.authority)):
                raise EpistemicStateError("epistemic_transaction_lineage_invalid")
            mutation_binding = raw.get("mutation_binding")
            if mutation_binding is not None:
                if (not isinstance(mutation_binding, Mapping)
                        or set(mutation_binding) != {"candidate_id", "candidate_digest", "admission_id",
                            "admission_binding_digest", "operation_id", "correlation_id"}
                        or mutation_binding.get("candidate_id") != event.candidate_id
                        or mutation_binding.get("correlation_id") != event.correlation_id
                        or any(not isinstance(mutation_binding.get(key), str) or not mutation_binding[key]
                            for key in ("candidate_id", "candidate_digest", "admission_id",
                                "admission_binding_digest", "operation_id", "correlation_id"))):
                    raise EpistemicStateError("epistemic_transaction_mutation_binding_invalid")
            if candidate is not None:
                if (event.candidate_id != candidate.candidate_id
                        or candidate.proposition_id != event.proposition_id
                        or candidate.predecessor_state_digest != event.prior_state_digest
                        or candidate.proposed_stance != state.stance
                        or candidate.reason != event.reason
                        or digest(sorted(candidate.evidence_binding_ids))
                            != state.evidence_set_digest):
                    raise EpistemicStateError(
                        "epistemic_transaction_candidate_lineage_invalid")
                if (mutation_binding is not None
                        and mutation_binding.get("candidate_digest") !=
                            candidate.candidate_digest):
                    raise EpistemicStateError(
                        "epistemic_transaction_candidate_binding_invalid")
            elif mutation_binding is not None and event.candidate_id is not None:
                # Historical v1 transactions retain their digest-only candidate
                # binding. New transactions persist the exact proposal payload.
                pass
            generation = (state.proposition_id, state.generation)
            pair = (state.state_digest, event.event_digest,
                    digest(mutation_binding) if mutation_binding is not None else digest(None))
            previous = generation_bindings.get(generation)
            if previous is not None and previous != pair:
                raise EpistemicStateError("epistemic_transaction_generation_conflict")
            generation_bindings[generation] = pair
            if mutation_binding is not None:
                admission_bound_state_digests.add(state.state_digest)
            prepared.append((state, event))
        for state, event in sorted(prepared, key=lambda pair: (
                pair[0].proposition_id, pair[0].generation, pair[0].state_id)):
            state_path = self._record_path(
                "states", f"{state.generation:012d}-{state.state_id}.json")
            event_path = self._record_path(
                "updates", f"{event.generation:012d}-{event.event_id}.json")
            if state.state_digest in admission_bound_state_digests:
                # Admission-bound transactions are not storage-only repair
                # intents. Leave a missing pair incomplete for the mutation
                # controller to classify; never publish state before it
                # authenticates the separately held admission intent.
                try:
                    existing_state = _read_record_bytes(state_path)
                    existing_event = _read_record_bytes(event_path)
                except FileNotFoundError:
                    incomplete_admission_bound += 1
                    continue
                if (existing_state != canonical_bytes(asdict(state)) + b"\n"
                        or existing_event != canonical_bytes(asdict(event)) + b"\n"):
                    raise EpistemicStateError("epistemic_transaction_record_conflict")
                published_mutation_bound_state_digests.add(state.state_digest)
                continue
            if repair:
                _write_new(state_path, asdict(state))
                _write_new(event_path, asdict(event))
            else:
                try:
                    existing_state = _read_record_bytes(state_path)
                    existing_event = _read_record_bytes(event_path)
                except FileNotFoundError as exc:
                    raise EpistemicStateError(
                        "epistemic_transaction_recovery_required") from exc
                if (existing_state != canonical_bytes(asdict(state)) + b"\n"
                        or existing_event != canonical_bytes(asdict(event)) + b"\n"):
                    raise EpistemicStateError(
                        "epistemic_transaction_record_conflict")
        self._published_mutation_bound_state_digests = published_mutation_bound_state_digests
        self._verified_mutation_bound_state_digests.intersection_update(
            published_mutation_bound_state_digests)
        self._incomplete_admission_bound_transactions = incomplete_admission_bound
        return incomplete_admission_bound

    def register_proposition(self, proposition: EpistemicProposition) -> None:
        expected = make_proposition(**{k:v for k,v in asdict(proposition).items() if k not in {"proposition_id","proposition_digest","schema_version"}})
        if expected != proposition: raise EpistemicStateError("proposition_identity_mismatch")
        if proposition.namespace not in self.allowed_namespaces: raise EpistemicStateError("proposition_namespace_not_allowed")
        _write_new(self._record_path("propositions",
            f"{proposition.proposition_id}.json"), asdict(proposition))

    def add_relation(self, relation: PropositionRelation) -> None:
        relation = _validated_proposition_relation(relation)
        self.proposition(relation.source_proposition_id); self.proposition(relation.target_proposition_id)
        _write_new(self._record_path("relations",
            f"{digest(asdict(relation))[7:]}.json"), asdict(relation))

    def proposition(self, proposition_id: str) -> EpistemicProposition:
        if not _valid_identity(proposition_id, "proposition"):
            raise EpistemicStateError("proposition_identity_invalid")
        path=self._record_path("propositions", f"{proposition_id}.json")
        try:
            data = _read_record_bytes(path)
            raw = json.loads(data.decode("utf-8"))
        except FileNotFoundError as exc:
            raise EpistemicStateError("proposition_not_found") from exc
        except (UnicodeError, json.JSONDecodeError, TypeError, KeyError) as exc:
            raise EpistemicStateError("proposition_record_corrupt") from exc
        try:
            if canonical_bytes(raw) + b"\n" != data:
                raise EpistemicStateError("epistemic_record_noncanonical")
        except (TypeError, ValueError) as exc:
            raise EpistemicStateError("epistemic_record_noncanonical") from exc
        if not isinstance(raw, dict) or not self._collection_identity_matches("propositions", raw, path.name):
            raise EpistemicStateError("proposition_record_identity_mismatch")
        value=EpistemicProposition(**raw); expected=make_proposition(**{k:v for k,v in asdict(value).items() if k not in {"proposition_id","proposition_digest","schema_version"}})
        if value != expected: raise EpistemicStateError("proposition_identity_mismatch")
        return value

    def bind_evidence(self, binding: EvidenceBinding) -> None:
        self.proposition(binding.proposition_id)
        expected=make_evidence_binding(**{k:v for k,v in asdict(binding).items() if k not in {"binding_id","binding_digest","schema_version"}})
        if expected != binding: raise EpistemicStateError("evidence_binding_digest_mismatch")
        if binding.dependency_kind in {"same_source_derivation","shared_upstream_evidence","duplicate_alias"} and not binding.upstream_binding_ids: raise EpistemicStateError("evidence_dependency_missing_upstream")
        known_bindings = {value.get("binding_id"): value for value in self._read("bindings")}
        for upstream in binding.upstream_binding_ids:
            if not _valid_identity(upstream, "evidence"):
                raise EpistemicStateError("evidence_upstream_identity_invalid")
            predecessor = known_bindings.get(upstream)
            if predecessor is None: raise EpistemicStateError("evidence_upstream_not_found")
            if predecessor.get("proposition_id") != binding.proposition_id:
                raise EpistemicStateError("evidence_upstream_proposition_mismatch")
        if binding.superseded_by is not None:
            successor = known_bindings.get(binding.superseded_by)
            if successor is None:
                raise EpistemicStateError("evidence_superseding_binding_not_found")
            if successor.get("proposition_id") != binding.proposition_id:
                raise EpistemicStateError("evidence_superseding_proposition_mismatch")
        _write_new(self._record_path("bindings",
            f"{binding.binding_id}.json"), binding.record())

    def bindings(self, proposition_id: str) -> tuple[EvidenceBinding, ...]:
        return tuple(EvidenceBinding(**{**v, "upstream_binding_ids": tuple(v["upstream_binding_ids"])})
                     for v in self._read("bindings") if v["proposition_id"] == proposition_id)

    def current_state(self, proposition_id: str) -> EpistemicState | None:
        states=[EpistemicState(**{**v, "support_binding_ids": tuple(v["support_binding_ids"]),
                "contradiction_binding_ids": tuple(v["contradiction_binding_ids"])})
                for v in self._read("states") if v["proposition_id"] == proposition_id]
        return max(states, key=lambda x:x.generation) if states else None

    def state_by_digest(self, state_digest: str) -> EpistemicState | None:
        """Resolve one exact historical state generation from immutable custody."""
        matches = [_normalize_state_record(raw) for raw in self._read("states")
            if raw.get("state_digest") == state_digest]
        if len(matches) > 1:
            raise EpistemicStateError("epistemic_state_digest_ambiguous")
        return matches[0] if matches else None

    def calibration_events(self, proposition_id: str
            ) -> tuple[EpistemicCalibrationEvent, ...]:
        """Return exact stored calibration events for one existing proposition."""
        self.proposition(proposition_id)
        events = tuple(_normalize_calibration_record(raw)
            for raw in self._read("calibrations")
            if raw.get("proposition_id") == proposition_id)
        return tuple(sorted(events, key=lambda item: (
            item.resolved_at, item.calibration_id)))

    def proposition_priorities_for_state_ids(
            self, state_ids: Sequence[str]) -> tuple[str, ...]:
        """Resolve cited state generations to allowed proposition lineages."""
        if (not isinstance(state_ids, Sequence) or isinstance(state_ids, (str, bytes))
                or len(state_ids) > 64
                or any(not _valid_identity(item, "epistemic-state") for item in state_ids)
                or len(state_ids) != len(set(state_ids))):
            raise EpistemicStateError("epistemic_projection_state_priority_invalid")
        self.verify()
        proposition_by_state_id = {str(row["state_id"]): str(row["proposition_id"])
            for row in self._read("states")}
        allowed_propositions = {str(row["proposition_id"])
            for row in self._read("propositions")
            if row.get("namespace") in self.allowed_namespaces}
        return tuple(dict.fromkeys(proposition_by_state_id[state_id]
            for state_id in state_ids
            if proposition_by_state_id.get(state_id) in allowed_propositions))

    @contextmanager
    def _mutation_lock(self) -> Iterator[None]:
        """Serialize state-generation compare-and-swap through private custody."""
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes

            try:
                root_identity = observe_private_directory_identity(self.root)
            except WindowsHandleCustodyError as exc:
                raise EpistemicStateError("epistemic_mutation_lock_unavailable") from exc
            root_key = digest({"volume": root_identity[0],
                "file_id": root_identity[1].hex()})[7:]
            kernel = getattr(ctypes, "WinDLL")("kernel32", use_last_error=True)
            create_mutex = kernel.CreateMutexW
            create_mutex.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
            create_mutex.restype = wintypes.HANDLE
            wait = kernel.WaitForSingleObject
            wait.argtypes = [wintypes.HANDLE, wintypes.DWORD]
            wait.restype = wintypes.DWORD
            release = kernel.ReleaseMutex
            release.argtypes = [wintypes.HANDLE]
            release.restype = wintypes.BOOL
            close = kernel.CloseHandle
            close.argtypes = [wintypes.HANDLE]
            close.restype = wintypes.BOOL
            mutex = create_mutex(None, False,
                "Local\\SentientOS-Epistemic-" + root_key)
            if not mutex:
                raise EpistemicStateError("epistemic_mutation_lock_unavailable")
            acquired = False
            try:
                result = int(wait(mutex, 30_000))
                if result not in {0, 0x80}:
                    raise EpistemicStateError("epistemic_mutation_lock_unavailable")
                acquired = True
                try:
                    if observe_private_directory_identity(self.root) != root_identity:
                        raise EpistemicStateError("epistemic_mutation_lock_root_changed")
                except WindowsHandleCustodyError as exc:
                    raise EpistemicStateError(
                        "epistemic_mutation_lock_unavailable") from exc
                yield
            finally:
                if acquired and not release(mutex):
                    close(mutex)
                    raise EpistemicStateError("epistemic_mutation_lock_release_failed")
                if not close(mutex):
                    raise EpistemicStateError("epistemic_mutation_lock_close_failed")
            return
        if os.name != "posix":
            raise EpistemicStateError("epistemic_mutation_unsupported_platform")
        directory_fd: int | None = None
        descriptor: int | None = None
        try:
            require_flock()
            directory_fd = open_private_directory(self.root, create=False)
            descriptor = os.open(
                ".epistemic-mutation.lock",
                os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0),
                0o600,
                dir_fd=directory_fd,
            )
            opened = os.fstat(descriptor)
            if (
                not stat.S_ISREG(opened.st_mode)
                or opened.st_uid != os.geteuid()
                or opened.st_nlink != 1
                or opened.st_mode & 0o077
            ):
                raise EpistemicStateError("epistemic_mutation_lock_invalid")
            fcntl.flock(descriptor, fcntl.LOCK_EX)
        except EpistemicStateError:
            if descriptor is not None:
                os.close(descriptor)
            if directory_fd is not None:
                os.close(directory_fd)
            raise
        except (OSError, PrivateFileCustodyError) as exc:
            if descriptor is not None:
                os.close(descriptor)
            if directory_fd is not None:
                os.close(directory_fd)
            raise EpistemicStateError("epistemic_mutation_lock_unavailable") from exc
        assert directory_fd is not None and descriptor is not None
        try:
            yield
        finally:
            try:
                fcntl.flock(descriptor, fcntl.LOCK_UN)
            finally:
                os.close(descriptor)
                os.close(directory_fd)

    def update_events(self, proposition_id: str) -> tuple[EpistemicUpdateEvent, ...]:
        return tuple(sorted((EpistemicUpdateEvent(**{**v,
                            "added_binding_ids": tuple(v["added_binding_ids"]),
                            "removed_binding_ids": tuple(v["removed_binding_ids"])}) for v in self._read("updates")
                            if v["proposition_id"] == proposition_id), key=lambda item: item.generation))

    def update_candidate_for_event(self, event_id: str) -> EpistemicUpdateCandidate | None:
        """Recover the exact proposal behind an update, when retained."""
        if not _valid_identity(event_id, "epistemic-update"):
            raise EpistemicStateError("epistemic_update_event_identity_invalid")
        self.verify()
        matches = [item for item in self._read("transactions")
            if isinstance(item.get("event"), Mapping)
                and item["event"].get("event_id") == event_id]
        if len(matches) != 1:
            if not matches:
                raise EpistemicStateError("epistemic_update_event_not_found")
            raise EpistemicStateError("epistemic_update_event_ambiguous")
        raw = matches[0].get("candidate")
        if raw is None:
            return None
        try:
            value = dict(raw)
            value["evidence_binding_ids"] = tuple(value["evidence_binding_ids"])
            candidate = EpistemicUpdateCandidate(**value)
            expected = make_epistemic_update_candidate(**{
                key: item for key, item in asdict(candidate).items()
                if key != "candidate_id"})
        except (KeyError, TypeError, ValueError) as exc:
            raise EpistemicStateError(
                "epistemic_transaction_candidate_invalid") from exc
        event = matches[0]["event"]
        if (candidate != expected or candidate.candidate_id != event.get("candidate_id")
                or candidate.proposition_id != event.get("proposition_id")
                or candidate.predecessor_state_digest != event.get("prior_state_digest")
                or candidate.reason != event.get("reason")):
            raise EpistemicStateError(
                "epistemic_transaction_candidate_lineage_invalid")
        return candidate

    def active_binding_ids(self, proposition_id: str) -> tuple[str, ...]:
        """Reconstruct explicit membership from attributable add/remove lineage."""
        active: set[str] = set()
        for event in self.update_events(proposition_id):
            active.difference_update(event.removed_binding_ids)
            active.update(event.added_binding_ids)
        state = self.current_state(proposition_id)
        if state is not None and digest(sorted(active)) != state.evidence_set_digest:
            raise EpistemicStateError("epistemic_active_evidence_lineage_mismatch")
        return tuple(sorted(active))

    def _accept_mutation_lineage_verification(self, state_digests: Sequence[str]) -> None:
        verified = set(state_digests)
        if (len(verified) != len(state_digests)
                or verified != self._published_mutation_bound_state_digests):
            raise EpistemicStateError("epistemic_mutation_lineage_verification_mismatch")
        self._verified_mutation_bound_state_digests = verified

    def cognitive_projection(self, *, max_states: int,
                             current_tick: int | None = None,
                             prioritized_proposition_ids: Sequence[str] = (),
                             prioritized_state_ids: Sequence[str] = (),
                             relevance_query: str | None = None,
                             semantic_model_id: str | None = None,
                             semantic_model_revision: str | None = None,
                             repair_transactions: bool = True
                             ) -> EpistemicCognitiveProjection | None:
        """Capture a verified, bounded prior projection.

        Set ``repair_transactions=False`` when the caller requires a read-only
        audit; the default permits storage-only transaction repair during
        verification.

        The update files visible in the first inventory are the chronology boundary:
        only their paired states are eligible.  A second inventory makes concurrent
        custody advancement fail closed rather than accidentally becoming same-cycle
        prior state.  The predecessor chain orders generations.  The integer tick
        marks their logical eligibility boundary; bounded processing may append
        multiple generations at the same tick.  Daemon tick strings are deliberately
        not interpreted as epistemic time.
        """
        if (not isinstance(max_states, int) or isinstance(max_states, bool)
                or not 1 <= max_states <= MAX_COGNITIVE_PROJECTION_STATES):
            raise EpistemicStateError("epistemic_projection_bound_invalid")
        if current_tick is not None and (not isinstance(current_tick, int)
                or isinstance(current_tick, bool) or current_tick < 0):
            raise EpistemicStateError("epistemic_projection_tick_invalid")
        if type(repair_transactions) is not bool:
            raise EpistemicStateError("epistemic_verification_mode_invalid")
        if (not isinstance(prioritized_proposition_ids, Sequence)
                or isinstance(prioritized_proposition_ids, (str, bytes))
                or len(prioritized_proposition_ids) > MAX_COGNITIVE_PROJECTION_PRIORITIES
                or any(not _valid_identity(item, "proposition")
                    for item in prioritized_proposition_ids)
                or len(prioritized_proposition_ids) !=
                    len(set(prioritized_proposition_ids))):
            raise EpistemicStateError("epistemic_projection_priority_invalid")
        if (not isinstance(prioritized_state_ids, Sequence)
                or isinstance(prioritized_state_ids, (str, bytes))
                or len(prioritized_state_ids) > MAX_COGNITIVE_PROJECTION_PRIORITIES
                or any(not _valid_identity(item, "epistemic-state")
                    for item in prioritized_state_ids)
                or len(prioritized_state_ids) != len(set(prioritized_state_ids))):
            raise EpistemicStateError("epistemic_projection_state_priority_invalid")
        if (relevance_query is not None
                and (not isinstance(relevance_query, str) or len(relevance_query) > 4000)):
            raise EpistemicStateError("epistemic_projection_query_invalid")
        requested_priorities = tuple(prioritized_proposition_ids)
        requested_state_priorities = tuple(prioritized_state_ids)
        self.verify(repair_transactions=repair_transactions)
        if (self._published_mutation_bound_state_digests
                - self._verified_mutation_bound_state_digests):
            raise EpistemicStateError("epistemic_mutation_lineage_unverified")
        update_bytes = self._collection_bytes("updates")
        state_bytes = self._collection_bytes("states")
        proposition_bytes = self._collection_bytes("propositions")
        binding_bytes = self._collection_bytes("bindings")
        calibration_bytes = self._collection_bytes("calibrations")
        relation_bytes = self._collection_bytes("relations")
        transaction_bytes = self._collection_bytes("transactions")
        if (update_bytes != self._collection_bytes("updates")
                or state_bytes != self._collection_bytes("states")
                or proposition_bytes != self._collection_bytes("propositions")
                or binding_bytes != self._collection_bytes("bindings")
                or calibration_bytes != self._collection_bytes("calibrations")
                or relation_bytes != self._collection_bytes("relations")
                or transaction_bytes != self._collection_bytes("transactions")):
            raise EpistemicStateError("epistemic_projection_boundary_changed")
        events = [EpistemicUpdateEvent(**json.loads(raw)) for _, raw in update_bytes]
        transaction_candidates: dict[str, Mapping[str, Any]] = {}
        for _, raw in transaction_bytes:
            transaction = json.loads(raw)
            candidate = transaction.get("candidate")
            event = transaction.get("event")
            if isinstance(candidate, Mapping) and isinstance(event, Mapping):
                event_id = event.get("event_id")
                if isinstance(event_id, str):
                    candidate_value = dict(candidate)
                    candidate_value["evidence_binding_ids"] = tuple(
                        candidate_value["evidence_binding_ids"])
                    candidate_record = EpistemicUpdateCandidate(**candidate_value)
                    transaction_candidates[event_id] = {
                        "event_id": event_id,
                        "event_digest": event.get("event_digest"),
                        "generation": event.get("generation"),
                        "candidate": asdict(candidate_record),
                        "candidate_digest": candidate_record.candidate_digest,
                    }
        reviewed_calibration_links = {
            (event.proposition_id, event.correlation_id) for event in events
            if event.reason == "calibration_outcome"}
        states = [EpistemicState(**json.loads(raw)) for _, raw in state_bytes]
        propositions = [EpistemicProposition(**json.loads(raw)) for _, raw in proposition_bytes]
        bindings = [EvidenceBinding(**{**json.loads(raw),
            "upstream_binding_ids": tuple(json.loads(raw)["upstream_binding_ids"])})
            for _, raw in binding_bytes]
        calibrations = [_normalize_calibration_record(json.loads(raw))
            for _, raw in calibration_bytes]
        relations = [PropositionRelation(**json.loads(raw)) for _, raw in relation_bytes]
        calibrations_by_proposition: dict[str, list[EpistemicCalibrationEvent]] = {}
        for calibration in calibrations:
            calibrations_by_proposition.setdefault(
                calibration.proposition_id, []).append(calibration)
        proposition_by_id = {item.proposition_id: item for item in propositions
            if item.namespace in self.allowed_namespaces}
        binding_by_id = {item.binding_id: item for item in bindings}
        allowed_propositions = set(proposition_by_id)
        paired = {event.successor_state_digest: event for event in events}
        if len(paired) != len(events) or any(state.state_digest not in paired for state in states):
            raise EpistemicStateError("epistemic_projection_pairing_ambiguous")
        latest: dict[str, EpistemicState] = {}
        for state in states:
            if state.proposition_id not in allowed_propositions:
                continue
            previous = latest.get(state.proposition_id)
            if previous is None or state.generation > previous.generation:
                latest[state.proposition_id] = state
        # Select the actual latest generation first. If it was written at or
        # after this cognition tick, omit that proposition entirely rather
        # than falling back to an older generation and presenting stale state
        # as the current prior position. This remains effective after restart,
        # because the cutoff is compared with the authenticated update event's
        # persisted tick, not process-local ordering.
        events_by_proposition: dict[str, list[EpistemicUpdateEvent]] = {}
        for event in events:
            events_by_proposition.setdefault(event.proposition_id, []).append(event)
        if current_tick is not None:
            latest = {proposition_id: state for proposition_id, state in latest.items()
                if all(event.tick < current_tick for event in
                    events_by_proposition.get(proposition_id, ()))}
        available_by_id = {item.proposition_id: item for item in latest.values()}
        # Use the same bounded candidate subset in ranking that will be
        # delivered in the semantic packet. This lets a retained correction's
        # rationale help retrieve its proposition without letting older or
        # omitted candidate text affect the model's context selection.
        candidate_rationales_by_proposition: dict[str, tuple[str, ...]] = {}
        for proposition_id, proposition_events in events_by_proposition.items():
            projected_state = available_by_id.get(proposition_id)
            if projected_state is None:
                continue
            candidate_rows = [transaction_candidates[item.event_id]
                for item in proposition_events
                if (item.event_id in transaction_candidates
                    and item.generation <= projected_state.generation
                    and (current_tick is None or item.tick < current_tick))]
            retained_candidate_rows = _retained_update_candidate_rows(candidate_rows)
            rationales = tuple(item["candidate"]["rationale"]
                for item in retained_candidate_rows
                if isinstance(item["candidate"].get("rationale"), str))
            if rationales:
                candidate_rationales_by_proposition[proposition_id] = rationales
        # A verified citation names a historical state generation. Resolve its
        # proposition lineage, then project only that proposition's latest
        # eligible prior state so a correction supersedes the cited generation.
        state_priorities = _proposition_priorities_from_state_citations(
            states, requested_state_priorities)
        (active_explicit_priorities, active_query_priorities,
            active_citation_priorities) = _projection_priority_buckets(
            proposition_by_id,
            available_proposition_ids=set(available_by_id),
            prioritized_proposition_ids=requested_priorities,
            query=relevance_query,
            cited_proposition_ids=state_priorities,
            candidate_rationales_by_proposition=candidate_rationales_by_proposition,
            limit=min(max_states, MAX_COGNITIVE_PROJECTION_PRIORITIES))
        active_priorities = (active_explicit_priorities
            + active_query_priorities + active_citation_priorities)
        base_ranked_ids = active_priorities + tuple(sorted(
            set(available_by_id) - set(active_priorities)))
        relation_neighbors: dict[str, set[str]] = {}
        for relation in relations:
            if (relation.relation not in {"contradicts", "supersedes"}
                    or relation.source_proposition_id not in available_by_id
                    or relation.target_proposition_id not in available_by_id):
                continue
            relation_neighbors.setdefault(
                relation.source_proposition_id, set()).add(
                    relation.target_proposition_id)
            relation_neighbors.setdefault(
                relation.target_proposition_id, set()).add(
                    relation.source_proposition_id)
        if max_states > 1 and relation_neighbors and len(active_priorities) < max_states:
            base_rank = {proposition_id: index for index, proposition_id in
                enumerate(base_ranked_ids)}
            relation_peers: list[str] = []
            seen_relation_ids = set(active_priorities)
            relation_queue = list(active_priorities)
            next_relation = 0
            relation_capacity = max_states - len(active_priorities)
            while (next_relation < len(relation_queue)
                    and len(relation_peers) < relation_capacity):
                proposition_id = relation_queue[next_relation]
                next_relation += 1
                peers = sorted(relation_neighbors.get(proposition_id, ()),
                    key=lambda item: (base_rank[item], item))
                for peer in peers:
                    if peer in seen_relation_ids:
                        continue
                    seen_relation_ids.add(peer)
                    relation_queue.append(peer)
                    relation_peers.append(peer)
                    if len(relation_peers) == relation_capacity:
                        break
            ranked_ids = tuple(active_priorities + tuple(relation_peers) + tuple(
                proposition_id for proposition_id in base_ranked_ids
                if proposition_id not in active_priorities
                and proposition_id not in relation_peers))
        else:
            ranked_ids = base_ranked_ids
        relation_bundle_order_changed = ranked_ids != base_ranked_ids
        ranked_latest = tuple(available_by_id[item] for item in ranked_ids)
        selected = ranked_latest[:max_states]
        if not selected:
            return None
        omitted_states = tuple(sorted(ranked_latest[max_states:],
            key=lambda item: item.proposition_id))
        if len(omitted_states) > MAX_COGNITIVE_PROJECTION_OMISSIONS:
            raise EpistemicStateError("epistemic_projection_omission_bound_exceeded")
        omission_manifest: dict[str, Any] | None = None
        if omitted_states:
            events_by_id = {event.event_id: event for event in events}
            omitted_rows: list[dict[str, Any]] = []
            for state in omitted_states:
                omitted_event = events_by_id.get(str(state.last_update_event_id))
                if (omitted_event is None
                        or omitted_event.successor_state_digest != state.state_digest):
                    raise EpistemicStateError("epistemic_projection_omitted_state_event_missing")
                omitted_rows.append({
                    "proposition_id": state.proposition_id,
                    "state_id": state.state_id,
                    "state_digest": state.state_digest,
                    "generation": state.generation,
                    "update_event_id": omitted_event.event_id,
                    "update_tick": omitted_event.tick,
                    "stance": state.stance,
                    "dependency_unresolved": state.dependency_unresolved,
                    "freshness": state.freshness,
                    "updated_at": state.updated_at,
                    "omission_reason": "projection_state_bound",
                })
            omission_manifest = {
                "schema_version": (
                    "sentientos.epistemic_projection_omission_manifest:v2"
                    if active_priorities or relation_bundle_order_changed else
                    "sentientos.epistemic_projection_omission_manifest:v1"),
                "selection_policy": (
                    "relation_bundle_then_existing_priority_order"
                    if relation_bundle_order_changed else
                    "explicit_priority_then_question_relevance_then_cited_proposition_then_proposition_id_ascending"
                    if active_explicit_priorities and active_query_priorities
                        and active_citation_priorities else
                    "question_relevance_then_cited_proposition_then_proposition_id_ascending"
                    if active_query_priorities and active_citation_priorities else
                    "explicit_priority_then_cited_proposition_then_proposition_id_ascending"
                    if active_explicit_priorities and active_citation_priorities else
                    "cited_proposition_then_proposition_id_ascending"
                    if active_citation_priorities else
                    "explicit_priority_then_question_relevance_then_proposition_id_ascending"
                    if active_explicit_priorities and active_query_priorities else
                    "question_relevance_then_proposition_id_ascending"
                    if active_query_priorities else
                    "goal_tagged_prior_state_then_proposition_id_ascending"
                    if active_explicit_priorities else
                    "latest_prior_state_by_proposition_id_ascending"),
                "selection_limit": max_states,
                "available_prior_state_count": len(ranked_latest),
                "selected_state_count": len(selected),
                "omitted_state_count": len(omitted_rows),
                "omitted_identity_digest": digest(omitted_rows),
                "omitted_state_identities": tuple(omitted_rows),
            }
            if active_priorities or relation_bundle_order_changed:
                omission_manifest["prioritized_proposition_ids"] = (
                    tuple(ranked_ids[:max_states]) if relation_bundle_order_changed
                    else active_priorities)
        event_histories_by_state = {state.proposition_id: tuple(sorted((item for item in
            events_by_proposition.get(state.proposition_id, ()) if item.generation <= state.generation),
            key=lambda item: item.generation)) for state in selected}
        calibration_histories: list[dict[str, Any]] = []
        selected_calibration_ticks: list[int] = []
        has_calibration_history = False
        for state in selected:
            history = event_histories_by_state[state.proposition_id]
            forecast_state_digests = {item.successor_state_digest for item in history}
            eligible = []
            excluded = []
            unreviewed = []
            for calibration in calibrations_by_proposition.get(
                    state.proposition_id, ()):
                if calibration.forecast_state_digest not in forecast_state_digests:
                    continue
                try:
                    resolved_tick = int(_aware_instant(
                        calibration.resolved_at).timestamp())
                except (OverflowError, OSError, ValueError) as exc:
                    raise EpistemicStateError(
                        "epistemic_calibration_invalid") from exc
                if resolved_tick < 0 or (current_tick is not None
                        and resolved_tick >= current_tick):
                    continue
                calibration_link = (state.proposition_id,
                    calibration_review_correlation_id(
                        calibration.calibration_id,
                        calibration.calibration_digest))
                if calibration_link not in reviewed_calibration_links:
                    unreviewed.append(calibration)
                    continue
                if (not isinstance(calibration.forecast_artifact_id, str)
                        or not 1 <= len(calibration.forecast_artifact_id) <= 256
                        or not isinstance(calibration.observed_outcome_id, str)
                        or not 1 <= len(calibration.observed_outcome_id) <= 256
                        or not isinstance(calibration.comparison_result, str)
                        or calibration.comparison_result not in CALIBRATION_RESULTS):
                    excluded.append((resolved_tick, calibration))
                    continue
                eligible.append((resolved_tick, calibration))
            eligible.sort(key=lambda item: (item[0], item[1].calibration_id))
            excluded.sort(key=lambda item: (item[0], item[1].calibration_id))
            has_calibration_history = has_calibration_history or bool(
                eligible or excluded or unreviewed)
            omitted = [*excluded,
                *eligible[:-MAX_COGNITIVE_PROJECTION_CALIBRATIONS_PER_STATE]]
            retained = eligible[-MAX_COGNITIVE_PROJECTION_CALIBRATIONS_PER_STATE:]
            omitted_identity_rows = [{"calibration_id": item.calibration_id,
                "calibration_digest": item.calibration_digest}
                for _, item in omitted]
            omitted_identity_rows.extend({"calibration_id": item.calibration_id,
                "calibration_digest": item.calibration_digest}
                for item in unreviewed)
            omitted_identity_rows.sort(key=lambda item: item["calibration_id"])
            calibration_histories.append({
                "events": tuple(asdict(item) for _, item in retained),
                "evidence_bindings": tuple(asdict(binding_by_id[binding_id])
                    for binding_id in sorted(
                        {binding_id for _, item in retained
                            for binding_id in item.source_binding_ids}
                        - {binding_id for item in history for binding_id in
                            (*item.added_binding_ids, *item.removed_binding_ids)})),
                "omitted_count": len(omitted_identity_rows),
                "omitted_identity_digest": digest(omitted_identity_rows)})
            selected_calibration_ticks.extend(tick for tick, _ in (*omitted, *retained))
        selected_ids = {state.proposition_id for state in selected}
        relation_projection_rows = []
        for relation in relations:
            if (relation.source_proposition_id not in available_by_id
                    or relation.target_proposition_id not in available_by_id
                    or not selected_ids.intersection((relation.source_proposition_id,
                        relation.target_proposition_id))):
                continue
            try:
                relation_tick = int(_aware_instant(relation.recorded_at).timestamp())
            except (OverflowError, OSError, ValueError) as exc:
                raise EpistemicStateError("proposition_relation_invalid") from exc
            # Relation timestamps are wall-clock values, while projection
            # update ticks are an independent logical sequence. The verified
            # inventory boundary, rather than cross-domain numeric comparison,
            # determines whether this relation is prior context.
            if relation_tick < 0:
                continue
            relation_row = asdict(relation)
            relation_projection = {**relation_row,
                "relation_digest": digest(relation_row)}
            if ((relation.source_proposition_id in selected_ids)
                    != (relation.target_proposition_id in selected_ids)):
                omitted_endpoint_id = (relation.target_proposition_id
                    if relation.source_proposition_id in selected_ids
                    else relation.source_proposition_id)
                relation_projection["omitted_endpoint_proposition"] = asdict(
                    proposition_by_id[omitted_endpoint_id])
            relation_projection_rows.append(relation_projection)
        relation_projection_rows.sort(key=lambda item: (item["source_proposition_id"],
            item["target_proposition_id"], item["relation"], item["relation_digest"]))
        source_tick = max([event.tick for history in event_histories_by_state.values()
            for event in history] + [row["update_tick"] for row in
                (omission_manifest or {}).get("omitted_state_identities", ())]
            + selected_calibration_ticks)
        projection_tick = current_tick if current_tick is not None else source_tick + 1
        active_by_proposition: dict[str, set[str]] = {}
        for event in sorted(events, key=lambda item: (item.proposition_id, item.generation)):
            active = active_by_proposition.setdefault(event.proposition_id, set())
            active.difference_update(event.removed_binding_ids)
            active.update(event.added_binding_ids)
        active_records: list[tuple[Mapping[str, Any], ...]] = []
        removed_records: list[tuple[Mapping[str, Any], ...]] = []
        event_histories: list[tuple[Mapping[str, Any], ...]] = []
        context_histories: list[Mapping[str, Any]] = []
        candidate_histories: list[Mapping[str, Any]] = []
        context_query_terms = (_epistemic_query_terms(relevance_query)
            if isinstance(relevance_query, str) else set())
        has_unverified_context = False
        has_update_candidate_history = False
        for state in selected:
            active_ids = tuple(sorted(active_by_proposition.get(state.proposition_id, set())))
            history = event_histories_by_state[state.proposition_id]
            if len(history) != state.generation + 1:
                raise EpistemicStateError("epistemic_projection_update_history_incomplete")
            removed_ids = tuple(sorted({binding_id for item in history
                for binding_id in item.removed_binding_ids}))
            if any(binding_id not in binding_by_id for binding_id in active_ids):
                raise EpistemicStateError("epistemic_projection_binding_missing")
            if digest(list(active_ids)) != state.evidence_set_digest:
                raise EpistemicStateError("epistemic_active_evidence_lineage_mismatch")
            if any(binding_id not in binding_by_id for binding_id in removed_ids):
                raise EpistemicStateError("epistemic_projection_removed_binding_missing")
            active_records.append(tuple(binding_by_id[binding_id].record()
                for binding_id in active_ids))
            removed_records.append(tuple(binding_by_id[binding_id].record()
                for binding_id in removed_ids))
            event_histories.append(tuple(asdict(item) for item in history))
            candidate_rows = [transaction_candidates[item.event_id]
                for item in history if item.event_id in transaction_candidates]
            retained_candidates = _retained_update_candidate_rows(candidate_rows)
            retained_ids = {item["event_id"] for item in retained_candidates}
            omitted_candidates = [item for item in candidate_rows
                if item["event_id"] not in retained_ids]
            omitted_candidate_identities = [{key: item[key] for key in (
                "event_id", "event_digest", "generation", "candidate_digest")}
                for item in omitted_candidates]
            candidate_histories.append({
                "candidates": tuple(retained_candidates),
                "omitted_count": len(omitted_candidate_identities),
                "omitted_identity_digest": digest(omitted_candidate_identities)})
            has_update_candidate_history = has_update_candidate_history or bool(candidate_rows)
            integrated_ids = set(active_ids) | set(removed_ids)
            pending_context = [binding for binding in bindings
                if binding.proposition_id == state.proposition_id
                and binding.binding_id not in integrated_ids
                and ((binding.source_class == "operator_input"
                        and binding.source_schema
                            == "sentientos.local_operator_feedback:v5"
                        and binding.evidence_relation == "contextualizes"
                        and binding.dependency_kind == "unknown_dependency"
                        and binding.reliability_posture
                            == "operator_assertion_unverified_context_only")
                    or _is_embodied_lineage_context(binding))
                and not binding.withdrawn and binding.superseded_by is None]
            pending_context.sort(key=lambda item: (
                _observation_time_order_key(item.observation_time),
                item.binding_id))
            ranked_context = sorted(pending_context,
                key=lambda item: item.binding_id)
            ranked_context.sort(key=lambda item: _observation_time_order_key(
                item.observation_time), reverse=True)
            ranked_context.sort(key=lambda item: len(context_query_terms
                & _epistemic_query_terms(item.unverified_context_text or "")),
                reverse=True)
            semantic_identity_digest = None
            semantic_candidate_count = 0
            semantic_candidate_digest = None
            semantic_input_token_limit_policy = None
            semantic_scored = False
            if (context_query_terms and isinstance(relevance_query, str)
                    and semantic_model_id is not None
                    and semantic_model_revision is not None and pending_context):
                semantic_query_text = query_anchor_text_view(relevance_query,
                    context_query_terms, term_extractor=cognition_query_terms)
                # Bound embedding work to a deterministic recent/lexical sample.
                recent = list(reversed(pending_context[-192:]))
                older = list(reversed(pending_context[:-192]))
                lexical_older = [item for item in older if context_query_terms
                    & _epistemic_query_terms(item.unverified_context_text or "")][:32]
                lexical_ids = {item.binding_id for item in lexical_older}
                sample_pool = [item for item in older if item.binding_id not in lexical_ids]
                sample_count = min(32, len(sample_pool))
                phase = (int.from_bytes(hashlib.sha256(relevance_query.encode(
                    "utf-8")).digest()[:8], "big") % len(sample_pool)
                    if sample_pool else 0)
                sampled = ([sample_pool[(phase + ((2 * index + 1)
                    * len(sample_pool)) // (2 * sample_count)) % len(sample_pool)]
                    for index in range(sample_count)] if sample_count else [])
                candidates = list(dict.fromkeys(item.binding_id for item in
                    recent + lexical_older + sampled))
                candidate_by_id = {item.binding_id: item for item in pending_context}
                semantic_candidates = [candidate_by_id[item] for item in candidates]
                semantic_candidate_count = len(semantic_candidates)
                semantic_candidate_digest = digest([{"binding_id": item.binding_id,
                    "binding_digest": item.binding_digest} for item in semantic_candidates])
                semantic_candidate_texts = [query_anchor_text_view(
                    item.unverified_context_text or "", context_query_terms,
                    term_extractor=cognition_query_terms)
                    for item in semantic_candidates]
                semantic_candidate_text_views_digest = digest([{
                    "binding_id": item.binding_id,
                    "text_digest": digest({"text": text})}
                    for item, text in zip(semantic_candidates,
                        semantic_candidate_texts)])
                try:
                    from semantic_embeddings import (SEMANTIC_INPUT_TOKEN_LIMIT_POLICY,
                        encode_semantic)
                    semantic_input_token_limit_policy = (
                        SEMANTIC_INPUT_TOKEN_LIMIT_POLICY)
                    embedded = encode_semantic([semantic_query_text] +
                        semantic_candidate_texts, model_id=semantic_model_id,
                        revision=semantic_model_revision)
                    if embedded is not None and len(embedded.vectors) == len(semantic_candidates) + 1:
                        query_vector = embedded.vectors[0]
                        scores = {item.binding_id: sum(a * b for a, b in zip(
                            query_vector, vector)) for item, vector in zip(
                                semantic_candidates, embedded.vectors[1:])}
                        def semantic_context_score(item: EvidenceBinding) -> float:
                            score = scores.get(item.binding_id)
                            return (score if score is not None
                                and score >= EPISTEMIC_CONTEXT_MIN_COSINE_SIMILARITY
                                else -2.0)
                        ranked_context.sort(key=semantic_context_score, reverse=True)
                        ranked_context.sort(key=lambda item: len(context_query_terms
                            & _epistemic_query_terms(
                                item.unverified_context_text or "")), reverse=True)
                        semantic_identity_digest = (embedded.identity_digest
                            if embedded.identity_digest.startswith("sha256:") else
                            "sha256:" + embedded.identity_digest)
                        semantic_scored = True
                except Exception:
                    # The pinned encoder is optional. Failure preserves lexical ranking.
                    pass
            retained_context_ids = {item.binding_id for item in ranked_context[
                :MAX_COGNITIVE_PROJECTION_UNVERIFIED_CONTEXT_BINDINGS_PER_STATE]}
            retained_context = [item for item in pending_context
                if item.binding_id in retained_context_ids]
            omitted_context = [item for item in pending_context
                if item.binding_id not in retained_context_ids]
            omitted_context_identities = [{"binding_id": item.binding_id,
                "binding_digest": item.binding_digest} for item in omitted_context]
            context_history = {
                "bindings": tuple(item.record() for item in retained_context),
                "omitted_count": len(omitted_context),
                "omitted_identity_digest": digest(omitted_context_identities),
                "selection_provenance": {
                "schema_version": ("sentientos.epistemic_context_selection_provenance:v5"
                    if semantic_scored else "sentientos.epistemic_context_selection_provenance:v1"),
                "selection_policy": (
                    SEMANTIC_CONTEXT_SELECTION_POLICY
                    if semantic_scored else (LEXICAL_CONTEXT_SELECTION_POLICY
                        if context_query_terms else "recency_then_binding_id")),
                "query_digest": (digest(relevance_query)
                    if isinstance(relevance_query, str) else None),
                **({"embedder_identity_digest": semantic_identity_digest,
                    "candidate_count": semantic_candidate_count,
                    "candidate_identity_digest": semantic_candidate_digest,
                    "candidate_text_views_digest": (
                        semantic_candidate_text_views_digest),
                    "candidate_text_view_max_chars": (
                        COGNITION_SEMANTIC_QUERY_VIEW_CHARS),
                    "candidate_text_view_overlap_chars": (
                        COGNITION_SEMANTIC_QUERY_VIEW_OVERLAP_CHARS),
                    "candidate_text_view_policy": (
                        "max_query_anchor_coverage_then_earliest_window"),
                    "input_token_limit_policy": (
                        semantic_input_token_limit_policy),
                    "query_text_view_digest": digest({
                        "text": semantic_query_text}),
                    "query_text_view_max_chars": (
                        COGNITION_SEMANTIC_QUERY_VIEW_CHARS),
                    "query_text_view_overlap_chars": (
                        COGNITION_SEMANTIC_QUERY_VIEW_OVERLAP_CHARS),
                    "query_text_view_policy": (
                        "max_query_anchor_coverage_then_earliest_window")}
                    if semantic_scored else {}),
                "selected_binding_ids": tuple(item.binding_id
                    for item in retained_context),
                },
            }
            context_histories.append(context_history)
            has_unverified_context = has_unverified_context or bool(pending_context)
        return make_cognitive_projection(selected, source_tick=source_tick,
            current_tick=projection_tick,
            propositions=tuple(asdict(proposition_by_id[state.proposition_id]) for state in selected),
            active_evidence_bindings=tuple(active_records),
            removed_evidence_bindings=tuple(removed_records),
            update_events=tuple(event_histories),
            omission_manifest=omission_manifest,
            calibration_histories=(tuple(calibration_histories)
                if has_calibration_history else None),
            unverified_context_evidence=(tuple(context_histories)
                if has_unverified_context else None),
            update_candidate_histories=(tuple(candidate_histories)
                if has_update_candidate_history else None),
            proposition_relations=(tuple(relation_projection_rows)
                if relation_projection_rows else None))

    @staticmethod
    def validate_update_timestamp(*, tick: int, recorded_at: str) -> None:
        """Validate persisted chronology inputs before any mutation intent is written."""
        if not isinstance(tick, int) or isinstance(tick, bool) or tick < 0:
            raise EpistemicStateError("epistemic_update_tick_invalid")
        try:
            _aware_instant(recorded_at)
        except ValueError as exc:
            raise EpistemicStateError("epistemic_recorded_at_invalid") from exc

    def commit_update(self, *, proposition_id: str, expected_predecessor_digest: str | None, stance: str,
                      reason: str, active_binding_ids: Sequence[str], added_binding_ids: Sequence[str] = (),
                      removed_binding_ids: Sequence[str] = (), dependency_changes: Mapping[str,str] = {},
                      reliability_changes: Mapping[str,str] = {}, update_rule_id: str = "qualitative_explicit:v1",
                      update_rule_revision: str | None = None, candidate: EpistemicUpdateCandidate | None = None,
                      correlation_id: str, tick: int, recorded_at: str, confidence: Mapping[str,Any] | None = None,
                      mutation_binding: Mapping[str, Any] | None = None) -> tuple[EpistemicState, EpistemicUpdateEvent]:
        with self._mutation_lock():
            return self._commit_update_locked(proposition_id=proposition_id,
                expected_predecessor_digest=expected_predecessor_digest, stance=stance, reason=reason,
                active_binding_ids=active_binding_ids, added_binding_ids=added_binding_ids,
                removed_binding_ids=removed_binding_ids, dependency_changes=dependency_changes,
                reliability_changes=reliability_changes, update_rule_id=update_rule_id,
                update_rule_revision=update_rule_revision, candidate=candidate,
                correlation_id=correlation_id, tick=tick, recorded_at=recorded_at, confidence=confidence,
                mutation_binding=mutation_binding)

    def _commit_update_locked(self, *, proposition_id: str, expected_predecessor_digest: str | None, stance: str,
                      reason: str, active_binding_ids: Sequence[str], added_binding_ids: Sequence[str] = (),
                      removed_binding_ids: Sequence[str] = (), dependency_changes: Mapping[str,str] = {},
                      reliability_changes: Mapping[str,str] = {}, update_rule_id: str = "qualitative_explicit:v1",
                      update_rule_revision: str | None = None, candidate: EpistemicUpdateCandidate | None = None,
                      correlation_id: str, tick: int, recorded_at: str, confidence: Mapping[str,Any] | None = None,
                      mutation_binding: Mapping[str, Any] | None = None) -> tuple[EpistemicState, EpistemicUpdateEvent]:
        self.validate_update_timestamp(tick=tick, recorded_at=recorded_at)
        _validate_confidence_payload(confidence)
        self.verify(); self.proposition(proposition_id); prior=self.current_state(proposition_id)
        actual=prior.state_digest if prior else None
        if actual != expected_predecessor_digest: raise EpistemicStateError("epistemic_state_compare_and_swap_failed")
        if stance not in STANCES or reason not in UPDATE_REASONS: raise EpistemicStateError("epistemic_update_vocabulary_invalid")
        if candidate:
            expected_candidate = make_epistemic_update_candidate(**{k:v for k,v in asdict(candidate).items() if k != "candidate_id"})
            if (candidate != expected_candidate or candidate.proposition_id != proposition_id or candidate.predecessor_state_digest != expected_predecessor_digest or candidate.proposed_stance != stance or candidate.reason != reason or not _has_false_authority(candidate.authority)): raise EpistemicStateError("epistemic_candidate_validation_failed")
        sequences = (active_binding_ids, added_binding_ids, removed_binding_ids)
        if (any(not isinstance(values, (list, tuple)) for values in sequences)
                or any(not _valid_identity(item, "evidence") for values in sequences for item in values)):
            raise EpistemicStateError("epistemic_evidence_delta_invalid")
        active_set, added_set, removed_set = map(set, sequences)
        if (len(active_set) != len(active_binding_ids) or len(added_set) != len(added_binding_ids)
                or len(removed_set) != len(removed_binding_ids) or added_set & removed_set):
            raise EpistemicStateError("epistemic_evidence_delta_invalid")
        known={b.binding_id:b for b in self.bindings(proposition_id)}
        if (active_set | added_set | removed_set) - set(known): raise EpistemicStateError("epistemic_evidence_not_found")
        prior_active = set(self.active_binding_ids(proposition_id))
        if (not removed_set <= prior_active or added_set & prior_active
                or active_set != ((prior_active - removed_set) | added_set)):
            raise EpistemicStateError("epistemic_evidence_delta_mismatch")
        if any(known[binding_id].withdrawn for binding_id in active_set):
            raise EpistemicStateError("epistemic_withdrawn_evidence_active")
        selected=[known[x] for x in active_binding_ids]
        posture=evidence_posture(selected,
            dependency_catalog=tuple(known.values())); support=tuple(sorted(b.binding_id for b in selected if _binding_supports_position(b))); contradiction=tuple(sorted(b.binding_id for b in selected if _binding_contradicts_position(b)))
        generation=(prior.generation+1 if prior else 0)
        active_freshness = {b.freshness for b in selected
            if not b.withdrawn and (_binding_supports_position(b)
                or _binding_contradicts_position(b))}
        # Contextual bindings cannot make a proposition's directional evidence
        # look current. Unknown directional evidence remains unknown unless an
        # actual current support or contradiction binding is present.
        freshness = ("current" if "current" in active_freshness else
                     "stale" if "stale" in active_freshness else "unknown")
        state_payload={"proposition_id":proposition_id,"generation":generation,"predecessor_state_digest":actual,"stance":stance,"confidence":confidence,"evidence_set_digest":digest(sorted(active_binding_ids)),"support_binding_ids":support,"contradiction_binding_ids":contradiction,"dependency_unresolved":posture["dependency_unresolved"],"freshness":freshness,"last_update_event_id":None,"update_rule_id":update_rule_id,"created_at":prior.created_at if prior else recorded_at,"updated_at":recorded_at,"authority":dict(FALSE_AUTHORITY),"schema_version":STATE_SCHEMA}
        # Event/state circularity is avoided by binding event id into state after deriving an event commitment to successor semantics without that id.
        event_payload={"proposition_id":proposition_id,"prior_state_digest":actual,"successor_state_digest":"","reason":reason,"added_binding_ids":tuple(sorted(added_binding_ids)),"removed_binding_ids":tuple(sorted(removed_binding_ids)),"dependency_changes":dict(dependency_changes),"reliability_changes":dict(reliability_changes),"update_rule_revision":update_rule_revision,"candidate_id":candidate.candidate_id if candidate else None,"validation_result":"deterministically_validated","correlation_id":correlation_id,"tick":tick,"generation":generation,"authority":dict(FALSE_AUTHORITY),"schema_version":UPDATE_SCHEMA}
        identity_payload=dict(event_payload); identity_payload.pop("successor_state_digest")
        eid,edg=_identity("epistemic-update",identity_payload); state_payload["last_update_event_id"]=eid
        sid,sdg=_identity("epistemic-state",state_payload); event_payload["successor_state_digest"]=sdg
        state=EpistemicState(sid,sdg,proposition_id,generation,actual,stance,confidence,
            str(state_payload["evidence_set_digest"]),support,contradiction,bool(posture["dependency_unresolved"]),
            str(state_payload["freshness"]),eid,update_rule_id,prior.created_at if prior else recorded_at,
            recorded_at,dict(FALSE_AUTHORITY))
        event=EpistemicUpdateEvent(eid,edg,proposition_id,actual,sdg,reason,tuple(sorted(added_binding_ids)),
            tuple(sorted(removed_binding_ids)),dict(dependency_changes),dict(reliability_changes),update_rule_revision,
            candidate.candidate_id if candidate else None,"deterministically_validated",correlation_id,tick,generation,dict(FALSE_AUTHORITY))
        event = _normalize_update_record(asdict(event))
        transaction_semantic = {"state": asdict(state), "event": asdict(event),
                                "mutation_binding": dict(mutation_binding) if mutation_binding is not None else None}
        if candidate is not None:
            transaction_semantic["candidate"] = asdict(candidate)
        transaction_id, transaction_digest = _identity("epistemic-transaction", transaction_semantic)
        transaction = {**transaction_semantic, "transaction_id": transaction_id,
                       "transaction_digest": transaction_digest}
        transaction_filename = transaction_id.split(":", 1)[1] + ".json"
        _write_new(self._record_path("transactions", transaction_filename), transaction)
        _write_new(self._record_path(
            "states", f"{generation:012d}-{sid}.json"), asdict(state))
        _write_new(self._record_path(
            "updates", f"{generation:012d}-{eid}.json"), asdict(event))
        return state,event

    def record_calibration(self, **kwargs: Any) -> EpistemicCalibrationEvent:
        raw=EpistemicCalibrationEvent("","",authority=dict(FALSE_AUTHORITY),**kwargs); self.proposition(raw.proposition_id)
        if (not isinstance(raw.forecast_artifact_id, str)
                or not 1 <= len(raw.forecast_artifact_id) <= 256
                or not isinstance(raw.forecast_state_digest, str)
                or not re.fullmatch(r"sha256:[0-9a-f]{64}", raw.forecast_state_digest)
                or not isinstance(raw.observed_outcome_id, str)
                or not 1 <= len(raw.observed_outcome_id) <= 256
                or not isinstance(raw.comparison_result, str)
                or raw.comparison_result not in CALIBRATION_RESULTS
                or not isinstance(raw.source_binding_ids, (list, tuple))
                or not raw.source_binding_ids
                or any(not _valid_identity(item, "evidence")
                    for item in raw.source_binding_ids)
                or len(raw.source_binding_ids) != len(set(raw.source_binding_ids))
                or not isinstance(raw.resolved_at, str) or len(raw.resolved_at) > 128
                or not _has_false_authority(raw.authority)
                or raw.schema_version != CALIBRATION_SCHEMA):
            raise EpistemicStateError("epistemic_calibration_invalid")
        states=[EpistemicState(**v) for v in self._read("states")]
        forecast=next((s for s in states if s.state_digest == raw.forecast_state_digest),None)
        if forecast is None: raise EpistemicStateError("calibration_forecast_state_missing")
        if forecast.proposition_id != raw.proposition_id: raise EpistemicStateError("calibration_forecast_proposition_mismatch")
        try:
            resolved_instant = _aware_instant(raw.resolved_at)
            forecast_instant = _aware_instant(forecast.updated_at)
        except ValueError as exc:
            raise EpistemicStateError("calibration_timestamp_invalid") from exc
        if resolved_instant <= forecast_instant: raise EpistemicStateError("calibration_outcome_not_after_forecast")
        bindings={b.binding_id:b for b in self.bindings(raw.proposition_id)}
        if not raw.source_binding_ids: raise EpistemicStateError("calibration_source_bindings_required")
        if set(raw.source_binding_ids)-set(bindings): raise EpistemicStateError("calibration_source_binding_missing_or_foreign")
        cid,dg=_identity("epistemic-calibration",raw.payload()); value=replace(raw,calibration_id=cid,calibration_digest=dg)
        _write_new(self._record_path("calibrations", f"{cid}.json"), asdict(value)); return value

    def verify(self, *, repair_transactions: bool = True) -> Mapping[str,int]:
        """Verify owner records; disable transaction repair for read-only audits."""
        if type(repair_transactions) is not bool:
            raise EpistemicStateError("epistemic_verification_mode_invalid")
        incomplete_admission_bound = self._recover_transactions(
            repair=repair_transactions)
        propositions={}
        for raw in self._read("propositions"):
            proposition_value=EpistemicProposition(**raw); expected_proposition=make_proposition(**{k:v for k,v in raw.items() if k not in {"proposition_id","proposition_digest","schema_version"}})
            if proposition_value != expected_proposition: raise EpistemicStateError("proposition_identity_mismatch")
            propositions[proposition_value.proposition_id]=proposition_value
        bindings={}
        for raw in self._read("bindings"):
            binding_value=EvidenceBinding(**raw)
            if binding_value.proposition_id not in propositions: raise EpistemicStateError("evidence_proposition_missing")
            expected_binding=make_evidence_binding(**{k:v for k,v in raw.items() if k not in {"binding_id","binding_digest","schema_version"}})
            if binding_value != expected_binding: raise EpistemicStateError("evidence_binding_digest_mismatch")
            bindings[binding_value.binding_id]=binding_value
        for binding in bindings.values():
            if binding.superseded_by is None:
                continue
            successor = bindings.get(binding.superseded_by)
            if successor is None:
                raise EpistemicStateError("evidence_superseding_binding_not_found")
            if successor.proposition_id != binding.proposition_id:
                raise EpistemicStateError("evidence_superseding_proposition_mismatch")
        for raw in self._read("relations"):
            relation = _validated_proposition_relation(raw)
            if (relation.source_proposition_id not in propositions
                    or relation.target_proposition_id not in propositions):
                raise EpistemicStateError("proposition_relation_invalid")
        children: dict[str, list[str]] = {binding_id: [] for binding_id in bindings}
        indegree: dict[str, int] = {}
        for binding in bindings.values():
            indegree[binding.binding_id] = len(binding.upstream_binding_ids)
            for upstream in binding.upstream_binding_ids:
                predecessor = bindings.get(upstream)
                if predecessor is None:
                    raise EpistemicStateError("evidence_upstream_not_found")
                if predecessor.proposition_id != binding.proposition_id:
                    raise EpistemicStateError("evidence_upstream_proposition_mismatch")
                children[upstream].append(binding.binding_id)
        ready = [binding_id for binding_id, count in indegree.items() if count == 0]
        visited = 0
        while ready:
            binding_id = ready.pop(); visited += 1
            for child in children[binding_id]:
                indegree[child] -= 1
                if indegree[child] == 0:
                    ready.append(child)
        if visited != len(bindings):
            raise EpistemicStateError("evidence_dependency_cycle")
        states=[EpistemicState(**v) for v in self._read("states")]; events=[_normalize_update_record(v) for v in self._read("updates")]
        event_by_generation={(e.proposition_id,e.generation):e for e in events}
        state_by_generation={(state.proposition_id,state.generation):state for state in states}
        if (len(event_by_generation) != len(events) or len(state_by_generation) != len(states)
                or len(states) != len(events)):
            raise EpistemicStateError("epistemic_update_state_pairing_ambiguous")
        for event in events:
            state = state_by_generation.get((event.proposition_id, event.generation))
            if (state is None or event.prior_state_digest != state.predecessor_state_digest
                    or event.successor_state_digest != state.state_digest
                    or event.event_id != state.last_update_event_id):
                raise EpistemicStateError("epistemic_update_state_pairing_invalid")
        active_by_proposition: dict[str, set[str]] = {}
        for event in sorted(events, key=lambda item: (item.proposition_id, item.generation)):
            state = state_by_generation[(event.proposition_id, event.generation)]
            if (not isinstance(event.added_binding_ids, (list, tuple))
                    or not isinstance(event.removed_binding_ids, (list, tuple))
                    or any(not _valid_identity(item, "evidence")
                        for item in (*event.added_binding_ids, *event.removed_binding_ids))):
                raise EpistemicStateError("epistemic_evidence_delta_invalid")
            added = set(event.added_binding_ids); removed = set(event.removed_binding_ids)
            active = active_by_proposition.setdefault(event.proposition_id, set())
            if (len(added) != len(event.added_binding_ids)
                    or len(removed) != len(event.removed_binding_ids)
                    or added & removed or not removed <= active or added & active):
                raise EpistemicStateError("epistemic_evidence_delta_invalid")
            for binding_id in added | removed:
                validated_binding = bindings.get(binding_id)
                if validated_binding is None:
                    raise EpistemicStateError("epistemic_update_binding_missing")
                if validated_binding.proposition_id != event.proposition_id:
                    raise EpistemicStateError("epistemic_update_binding_foreign")
            active.difference_update(removed)
            active.update(added)
            if any(bindings[binding_id].withdrawn for binding_id in active):
                raise EpistemicStateError("epistemic_withdrawn_evidence_active")
            if digest(sorted(active)) != state.evidence_set_digest:
                raise EpistemicStateError("epistemic_active_evidence_lineage_mismatch")
            support_classifier = (_legacy_binding_supports_position
                if state.schema_version == STATE_SCHEMA_V1
                else _binding_supports_position)
            contradiction_classifier = (_legacy_binding_contradicts_position
                if state.schema_version == STATE_SCHEMA_V1
                else _binding_contradicts_position)
            active_rows = [bindings[binding_id] for binding_id in active]
            if (tuple(sorted(state.support_binding_ids)) != tuple(sorted(
                    binding.binding_id for binding in active_rows
                    if support_classifier(binding)))
                    or tuple(sorted(state.contradiction_binding_ids)) != tuple(sorted(
                        binding.binding_id for binding in active_rows
                        if contradiction_classifier(binding)))):
                raise EpistemicStateError(
                    "epistemic_state_evidence_membership_mismatch")
        previous: dict[str, tuple[int, str]] = {}
        for state in sorted(states,key=lambda x:(x.proposition_id,x.generation)):
            _validate_confidence_payload(state.confidence)
            if (state.proposition_id not in propositions or state.stance not in STANCES
                    or state.schema_version not in {
                        STATE_SCHEMA_V1, STATE_SCHEMA_V2, STATE_SCHEMA}
                    or not _has_false_authority(state.authority)):
                raise EpistemicStateError("epistemic_state_invalid")
            sid,sdg=_identity("epistemic-state",state.payload())
            if (sid,sdg)!=(state.state_id,state.state_digest): raise EpistemicStateError("epistemic_state_digest_mismatch")
            prior = previous.get(state.proposition_id)
            expected_generation = prior[0] + 1 if prior is not None else 0
            expected_predecessor = prior[1] if prior is not None else None
            if (state.generation != expected_generation
                    or state.predecessor_state_digest != expected_predecessor):
                raise EpistemicStateError("epistemic_predecessor_missing_or_mismatch")
            validated_event=event_by_generation.get((state.proposition_id,state.generation))
            if validated_event is None or validated_event.prior_state_digest != state.predecessor_state_digest or validated_event.successor_state_digest != state.state_digest or validated_event.event_id != state.last_update_event_id: raise EpistemicStateError("epistemic_update_event_missing_or_mismatch")
            previous[state.proposition_id]=(state.generation,state.state_digest)
        for event in events:
            eid,edg=_identity("epistemic-update",event.identity_payload())
            if (eid,edg)!=(event.event_id,event.event_digest) or event.reason not in UPDATE_REASONS or not _has_false_authority(event.authority): raise EpistemicStateError("epistemic_update_event_invalid")
        state_by_digest={s.state_digest:s for s in states}
        for raw in self._read("calibrations"):
            calibration=EpistemicCalibrationEvent(**raw)
            source_binding_ids = calibration.source_binding_ids
            if (not _valid_identity(calibration.proposition_id, "proposition")
                    or not isinstance(calibration.forecast_artifact_id, str)
                    or not 1 <= len(calibration.forecast_artifact_id) <= 256
                    or not isinstance(calibration.forecast_state_digest, str)
                    or not re.fullmatch(r"sha256:[0-9a-f]{64}", calibration.forecast_state_digest)
                    or not isinstance(calibration.observed_outcome_id, str)
                    or not 1 <= len(calibration.observed_outcome_id) <= 256
                    or not isinstance(calibration.comparison_result, str)
                    or calibration.comparison_result not in CALIBRATION_RESULTS
                    or not isinstance(calibration.resolved_at, str)
                    or len(calibration.resolved_at) > 128
                    or not isinstance(source_binding_ids, (tuple, list))
                    or any(not _valid_identity(binding_id, "evidence") for binding_id in source_binding_ids)
                    or len(source_binding_ids) != len(set(source_binding_ids))):
                raise EpistemicStateError("epistemic_calibration_invalid")
            forecast=state_by_digest.get(calibration.forecast_state_digest)
            cid,cdg=_identity("epistemic-calibration",calibration.payload())
            chronology_valid = False
            if forecast is not None:
                try:
                    chronology_valid = (_aware_instant(calibration.resolved_at)
                        > _aware_instant(forecast.updated_at))
                except ValueError:
                    pass
            if ((cid,cdg)!=(calibration.calibration_id,calibration.calibration_digest) or
                    calibration.proposition_id not in propositions or forecast is None or
                    forecast.proposition_id != calibration.proposition_id or
                    not chronology_valid or not calibration.source_binding_ids or
                    calibration.schema_version != CALIBRATION_SCHEMA
                    or not _has_false_authority(calibration.authority)
                    or any(binding_id not in bindings or bindings[binding_id].proposition_id != calibration.proposition_id
                        for binding_id in calibration.source_binding_ids)):
                raise EpistemicStateError("epistemic_calibration_invalid")
        return {"propositions":len(propositions),"bindings":len(bindings),"states":len(states),"updates":len(events),"calibrations":len(self._read("calibrations")),"incomplete_admission_bound_transactions":incomplete_admission_bound}


def embodied_prediction_binding(*, proposition_id: str, expectation: Any,
        comparison: Any, attribution: Any, observation: Any,
        context_summary: str | None = None) -> EvidenceBinding:
    """Bind an observation to its verified prediction lineage without promoting it.

    This adapter checks that the expectation, comparison, attribution, and
    observation form one content-addressed chain. It still does not authenticate
    a self-declared observer or resolve the observation's independence,
    currentness, or consequence relation.
    """
    if observation is None:
        raise EpistemicStateError("independent_observation_required")
    try:
        from .embodied_consequence import (COMPARISON_SCHEMA,
            EmbodiedActionExpectation, IndependentConsequenceObservation,
            verify_consequence_attribution, verify_expectation,
            verify_independent_observation)
    except Exception as exc:
        raise EpistemicStateError(
            "embodied_prediction_verifier_unavailable") from exc
    if (not isinstance(expectation, EmbodiedActionExpectation)
            or not isinstance(observation, IndependentConsequenceObservation)
            or not isinstance(comparison, Mapping)
            or not isinstance(attribution, Mapping)):
        raise EpistemicStateError("embodied_prediction_lineage_shape_invalid")
    for verifier, value, label in (
            (verify_expectation, expectation, "expectation"),
            (verify_independent_observation, observation, "observation"),
            (verify_consequence_attribution, attribution, "attribution")):
        try:
            verifier(value)
        except Exception as exc:
            raise EpistemicStateError(
                f"embodied_prediction_{label}_identity_unverified") from exc
    comparison_fields = {
        "schema_version", "comparison_id", "comparison_digest",
        "expectation_id", "expectation_digest", "observation_id",
        "observation_digest", "observable_results", "counts",
        "universal_numeric_loss", "authority",
    }
    comparison_semantic = {key: value for key, value in comparison.items()
        if key not in {"comparison_id", "comparison_digest"}}
    comparison_digest = digest(comparison_semantic)
    comparison_id = "prediction-comparison:" + comparison_digest[7:31]
    if (set(comparison) != comparison_fields
            or comparison.get("schema_version") != COMPARISON_SCHEMA
            or comparison.get("comparison_id") != comparison_id
            or comparison.get("comparison_digest") != comparison_digest
            or comparison.get("expectation_id") != expectation.expectation_id
            or comparison.get("expectation_digest") != expectation.expectation_digest
            or comparison.get("observation_id") != observation.observation_id
            or comparison.get("observation_digest") != observation.observation_digest):
        raise EpistemicStateError("embodied_prediction_comparison_lineage_invalid")
    _authority(comparison.get("authority"))
    if (observation.expectation_id != expectation.expectation_id
            or observation.expectation_digest != expectation.expectation_digest
            or observation.handoff_id != expectation.handoff_id
            or observation.handoff_digest != expectation.handoff_digest
            or observation.body_generation != expectation.body_generation
            or observation.correlation_id != expectation.correlation_id
            or attribution.get("expectation_id") != expectation.expectation_id
            or attribution.get("expectation_digest") != expectation.expectation_digest
            or attribution.get("observation_id") != observation.observation_id
            or attribution.get("observation_digest") != observation.observation_digest
            or attribution.get("handoff_id") != observation.handoff_id
            or attribution.get("handoff_digest") != observation.handoff_digest
            or attribution.get("comparison_id") != comparison_id
            or attribution.get("comparison_digest") != comparison_digest
            or attribution.get("renderer_report_id") != observation.renderer_report_id
            or attribution.get("renderer_report_digest") != observation.renderer_report_digest
            or attribution.get("body_generation") != expectation.body_generation
            or attribution.get("effect_proven") is not False
            or ("correlation_id" in attribution
                and attribution.get("correlation_id") != observation.correlation_id)):
        raise EpistemicStateError("embodied_prediction_attribution_lineage_invalid")
    lineage = {
        "schema_version": "sentientos.embodied_prediction_lineage:v1",
        "expectation_id": expectation.expectation_id,
        "expectation_digest": expectation.expectation_digest,
        "handoff_id": expectation.handoff_id,
        "handoff_digest": expectation.handoff_digest,
        "renderer_report_id": observation.renderer_report_id,
        "renderer_report_digest": observation.renderer_report_digest,
        "observation_id": observation.observation_id,
        "observation_digest": observation.observation_digest,
        "comparison_id": comparison_id,
        "comparison_digest": comparison_digest,
        "attribution_id": attribution["attribution_id"],
        "attribution_digest": attribution["attribution_digest"],
    }
    lineage_digest = digest(lineage)
    binding_context: dict[str, Any] = {}
    if context_summary is not None:
        binding_context = {
            "schema_version": BINDING_SCHEMA_V2,
            "unverified_context_text": context_summary,
        }
    return make_evidence_binding(
        proposition_id=proposition_id,
        source_artifact_id=f"embodied-prediction-lineage:{lineage_digest[7:31]}",
        source_digest=lineage_digest,
        source_schema="sentientos.embodied_prediction_lineage:v1",
        source_class=observation.observation_source_class,
        observation_time=observation.observed_at,
        evidence_relation="contextualizes",
        dependency_kind="unknown_dependency",
        dependency_group=None,
        upstream_binding_ids=(),
        freshness="unknown",
        reliability_posture=(EMBODIED_LINEAGE_CONTEXT_POSTURE
            if context_summary is not None else "observer_identity_unverified"),
        **binding_context,
    )


__all__ = [name for name in tuple(globals()) if name.startswith("Epistemic") or name in {"PersistentEpistemicStateOwner","PropositionRelation","EvidenceBinding","make_proposition","make_evidence_binding","make_epistemic_update_candidate","evidence_posture","embodied_prediction_binding","FALSE_AUTHORITY"}]
