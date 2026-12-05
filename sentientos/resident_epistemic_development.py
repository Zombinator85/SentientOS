"""Bounded, configured World-State to persistent epistemic-state composition.

This orchestrator selects exact facts and asks an injected admission authority for
two narrow permissions.  It neither infers proposition meaning nor owns mutation.
"""
from __future__ import annotations

import json
import hashlib
import math
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

from .codex_task_authority_admission import (
    RESIDENT_EPISTEMIC_STATE_MUTATION,
    RESIDENT_EPISTEMIC_STATE_MUTATION_DEFINITION,
)
from .persistent_epistemic_state import (
    STATE_SCHEMA_V1, STATE_SCHEMA_V2, EpistemicCalibrationEvent,
    EpistemicStateError, EvidenceBinding,
    PersistentEpistemicStateOwner, _aware_instant,
    _binding_contradicts_position, _binding_supports_position,
    _legacy_binding_contradicts_position, _legacy_binding_supports_position,
    _calibration_evidence_consistency, _has_false_authority, digest,
    _identity, _normalize_state_record, evidence_posture,
    FALSE_AUTHORITY, STANCES, UPDATE_REASONS,
    make_epistemic_update_candidate, make_evidence_binding,
    embodied_prediction_binding,
    calibration_review_correlation_id, BINDING_SCHEMA_V2,
)
from .resident_epistemic_calibration_authority import (
    CALIBRATION_REVIEW_EFFECTS,
    RESIDENT_EPISTEMIC_CALIBRATION_REVIEW,
    RESIDENT_EPISTEMIC_CALIBRATION_REVIEW_DEFINITION,
    RESIDENT_EPISTEMIC_CALIBRATION_REVIEW_PRINCIPAL,
)
from .resident_epistemic_state_mutation import (
    EVIDENCE_BINDING_EFFECTS, PRINCIPAL, STATE_UPDATE_EFFECTS,
    ResidentEpistemicStateMutationController,
    make_epistemic_evidence_source_proof,
)
from .runtime_admission import (
    AdmissionError, AdmissionLedger, RuntimeAdmissionAuthority,
    RuntimeAdmissionVerifier,
)
from .world_state_board import WorldStateFact, WorldStateSnapshot, validate_snapshot
from .windows_handle_custody import WindowsHandleCustodyError, read_explicit_file

CONFIG_SCHEMA = "sentientos.resident_epistemic_development_config:v1"
RULE_SCHEMA = "sentientos.resident_epistemic_development_rule:v1"
ADAPTER_ID = "sentientos.world_state_epistemic_evidence_adapter:v1"
QUALITATIVE_RULE = "sentientos.qualitative_epistemic_posture:v1"
CONFIG_ENV = "SENTIENTOS_EPISTEMIC_DEVELOPMENT_CONFIG"
MAX_BINDINGS_PER_TICK = 64
MAX_PROPOSITIONS_PER_TICK = 16
MAX_ACTIVE_EVIDENCE = 256
MAX_EPISTEMIC_DEVELOPMENT_CONFIG_BYTES = 65_536
SELECTOR_FIELDS = frozenset({"source_kind", "source_id", "subject_kind", "subject_id", "stage", "disposition"})


def _epistemic_source_digest(fact: WorldStateFact) -> tuple[str, bool]:
    """Normalize World-State's bare SHA-256 form for epistemic bindings.

    The World-State board stores canonical digests as 64 lowercase hex
    characters; epistemic bindings require the explicit ``sha256:`` scheme.
    Malformed claims get a local identity digest and remain context-only.
    """
    claimed = fact.source.digest
    if isinstance(claimed, str) and re.fullmatch(r"[0-9a-f]{64}", claimed):
        return "sha256:" + claimed, True
    if isinstance(claimed, str) and re.fullmatch(r"sha256:[0-9a-f]{64}", claimed):
        return claimed, True
    identity = {
        "fact_id": fact.fact_id,
        "source_id": fact.source.source_id,
        "source_kind": fact.source.kind,
        "source_schema": fact.source.schema_version,
        "claimed_digest": claimed if isinstance(claimed, str) else None,
    }
    encoded = json.dumps(identity, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest(), False


class EpistemicDevelopmentError(ValueError):
    """Configuration, provenance, bound, or custody failed closed."""


def _adapt_embodied_prediction_lineage(snapshot: WorldStateSnapshot,
        fact: WorldStateFact, rule: EpistemicDevelopmentRule
        ) -> tuple[Any, EvidenceBinding] | None:
    """Bind a composed embodied prediction chain when every source row resolves.

    Incomplete or conflicted chains fall through to the generic contextual
    adapter, which cannot turn them into directional evidence.
    """
    if (fact.source.kind != "embodiment"
            or fact.subject.subject_kind not in {
                "embodied_prediction_comparison", "embodied_consequence_attribution"}
            or not isinstance(fact.payload, Mapping)):
        return None
    expectation_id = fact.payload.get("expectation_id")
    if not isinstance(expectation_id, str) or not expectation_id:
        return None

    def matches(subject_kind: str, subject_id: str | None = None,
            source_id: str | None = None) -> list[WorldStateFact]:
        return [candidate for candidate in snapshot.facts
            if candidate.source.kind == "embodiment"
            and candidate.subject.subject_kind == subject_kind
            and (subject_id is None or candidate.subject.subject_id == subject_id)
            and (source_id is None or candidate.source.source_id == source_id)]

    expectation_facts = [candidate for candidate in matches(
        "embodied_action_expectation", expectation_id)
        if isinstance(candidate.payload, Mapping)
        and candidate.payload.get("expectation_id") == expectation_id]
    if len(expectation_facts) != 1:
        return None
    expectation_fact = expectation_facts[0]
    payload_expectation = expectation_fact.payload
    expectation_digest = payload_expectation.get("expectation_digest")
    if (expectation_fact.source.source_id != expectation_id
            or expectation_fact.source.schema_version
                != payload_expectation.get("schema_version")
            or not isinstance(expectation_digest, str)):
        return None
    handoff_id = payload_expectation.get("handoff_id")
    if not isinstance(handoff_id, str):
        return None
    handoff_facts = matches("avatar_renderer_handoff", handoff_id, handoff_id)
    if len(handoff_facts) != 1:
        return None
    handoff_fact = handoff_facts[0]
    if (not isinstance(handoff_fact.payload, Mapping)
            or handoff_fact.payload.get("handoff_digest")
                != payload_expectation.get("handoff_digest")
            or handoff_fact.source.schema_version
                != handoff_fact.payload.get("schema_version")):
        return None

    comparison_facts = [candidate for candidate in matches(
        "embodied_prediction_comparison", expectation_id)
        if isinstance(candidate.payload, Mapping)
        and candidate.payload.get("expectation_id") == expectation_id]
    attribution_facts = [candidate for candidate in matches(
        "embodied_consequence_attribution", expectation_id)
        if isinstance(candidate.payload, Mapping)
        and candidate.payload.get("expectation_id") == expectation_id]
    if len(comparison_facts) != 1 or len(attribution_facts) != 1:
        return None
    comparison_fact, attribution_fact = comparison_facts[0], attribution_facts[0]
    if (comparison_fact.source.source_id
            != comparison_fact.payload.get("comparison_id")
            or comparison_fact.source.schema_version
                != comparison_fact.payload.get("schema_version")
            or attribution_fact.source.source_id
                != attribution_fact.payload.get("attribution_id")
            or attribution_fact.source.schema_version
                != attribution_fact.payload.get("schema_version")):
        return None
    if (fact.fact_id not in {comparison_fact.fact_id, attribution_fact.fact_id}
            or fact.payload != (comparison_fact.payload
                if fact.fact_id == comparison_fact.fact_id else attribution_fact.payload)):
        return None
    observation_id = comparison_fact.payload.get("observation_id")
    if not isinstance(observation_id, str):
        return None
    observation_facts = [candidate for candidate in matches(
        "avatar_independently_observed_state", expectation_id)
        if candidate.source.source_id == observation_id
        and isinstance(candidate.payload, Mapping)
        and candidate.payload.get("observation_id") == observation_id
        and candidate.source.schema_version
            == candidate.payload.get("schema_version")]
    if len(observation_facts) != 1:
        return None
    observation_fact = observation_facts[0]

    counts = comparison_fact.payload.get("counts")
    count_fields = {"satisfied", "contradicted", "missing", "indeterminate"}
    if (not isinstance(counts, Mapping) or set(counts) != count_fields
            or any(type(counts[key]) is not int or not 0 <= counts[key] <= 64
                for key in count_fields)
            or sum(counts.values()) > 64):
        return None
    classification = attribution_fact.payload.get("classification")
    if not isinstance(classification, str) or len(classification) > 64:
        return None
    context_summary = (
        "Embodied consequence attribution reports classification "
        + classification + "; its comparison record reports counts: "
        + ", ".join(
            key + "=" + str(counts[key]) for key in (
                "satisfied", "contradicted", "missing", "indeterminate"))
        + ". The adapter did not independently recompute the classification"
        + " or counts; this is context, not"
        + " established truth, observer independence, or causation.")

    renderer_report = None
    renderer_report_id = observation_fact.payload.get("renderer_report_id")
    if renderer_report_id is not None:
        report_facts = [candidate for candidate in matches(
            "avatar_renderer_report", expectation_id)
            if candidate.source.source_id == renderer_report_id
            and isinstance(candidate.payload, Mapping)]
        if len(report_facts) != 1:
            return None
        report_fact = report_facts[0]
        if (report_fact.source.schema_version
                != report_fact.payload.get("schema_version")):
            return None
        chain_facts = [expectation_fact, handoff_fact, report_fact,
            observation_fact, comparison_fact, attribution_fact]
        try:
            from .embodied_consequence import AvatarRendererReport
            renderer_report = AvatarRendererReport(**dict(report_fact.payload))
        except (TypeError, ValueError):
            return None
    else:
        chain_facts = [expectation_fact, handoff_fact, observation_fact,
            comparison_fact, attribution_fact]

    conflict_sources = {conflict.subject_id for conflict in snapshot.conflicts
        if conflict.conflict_type in {
            "source_digest_mismatch", "source_observation_time_mismatch"}}
    if any(candidate.source.finding != "ok"
            or candidate.source.source_id in conflict_sources
            for candidate in chain_facts):
        return None
    try:
        from .embodied_consequence import (
            EmbodiedActionExpectation, IndependentConsequenceObservation,
            verify_renderer_handoff, verify_renderer_report,
        )
        expectation = EmbodiedActionExpectation(**dict(expectation_fact.payload))
        observation = IndependentConsequenceObservation(**dict(observation_fact.payload))
        handoff = dict(handoff_fact.payload)
        verify_renderer_handoff(handoff)
        if (handoff.get("handoff_id") != expectation.handoff_id
                or handoff.get("handoff_digest") != expectation.handoff_digest
                or handoff.get("correlation_id") != expectation.correlation_id
                or handoff.get("body_manifest_digest")
                    != expectation.body_manifest_digest):
            return None
        if renderer_report is not None:
            verify_renderer_report(renderer_report)
            if (renderer_report.report_id != observation.renderer_report_id
                    or renderer_report.report_digest
                        != observation.renderer_report_digest
                    or renderer_report.handoff_id != handoff.get("handoff_id")
                    or renderer_report.handoff_digest
                        != handoff.get("handoff_digest")
                    or renderer_report.correlation_id
                        != expectation.correlation_id
                    or renderer_report.artifact_digest
                        != handoff.get("artifact_sha256")
                    or renderer_report.manifest_digest
                        != expectation.body_manifest_digest):
                return None
        binding = embodied_prediction_binding(
            proposition_id=rule.proposition_id, expectation=expectation,
            comparison=comparison_fact.payload,
            attribution=attribution_fact.payload, observation=observation,
            context_summary=context_summary)
    except (EpistemicStateError, TypeError, ValueError):
        return None

    provenance = json.dumps({
        "snapshot_id": snapshot.snapshot_id,
        "snapshot_digest": snapshot.digest,
        "chain_fact_ids": sorted(candidate.fact_id for candidate in chain_facts),
        "chain_source_digests": sorted(candidate.source.digest for candidate in chain_facts),
    }, sort_keys=True, separators=(",", ":"))
    proof = make_epistemic_evidence_source_proof(
        source_artifact_id=binding.source_artifact_id,
        source_digest=binding.source_digest, source_schema=binding.source_schema,
        source_class=binding.source_class, recorded_at=binding.observation_time,
        adapter_id="sentientos.embodied_prediction_lineage_evidence_adapter:v1",
        provenance_id=provenance)
    return proof, binding


def _strict_epistemic_development_json_loads(value: str) -> Any:
    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, item in pairs:
            if key in result:
                raise json.JSONDecodeError("duplicate_key", "", 0)
            result[key] = item
        return result

    def finite_float(value: str) -> float:
        parsed = float(value)
        if not math.isfinite(parsed):
            raise json.JSONDecodeError("nonfinite_number", value, 0)
        return parsed

    def reject_constant(value: str) -> None:
        raise json.JSONDecodeError("nonfinite_number", value, 0)

    return json.loads(value, object_pairs_hook=unique_object,
        parse_float=finite_float, parse_constant=reject_constant)


def _uncertainty_from_evidence_posture(posture: Mapping[str, Any]) -> str:
    """Keep uncertainty high for conflicts, weak corroboration, or stale-only evidence."""
    return "high" if (
        posture.get("dependency_unresolved") is True
        or posture.get("insufficient_independent_evidence") is True
        or posture.get("posture") == "mixed"
        or posture.get("posture") == "all_evidence_stale"
    ) else "medium"


def _valid_optional_lower_sha256(value: Any) -> bool:
    return (value is None or (type(value) is str and len(value) == 64
        and all(character in "0123456789abcdef" for character in value)))


def _valid_operator_assertion_text(value: Any) -> bool:
    if not isinstance(value, str) or not value or value != value.strip() or len(value) > 800:
        return False
    try:
        encoded = value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return len(encoded) <= 2048


def _latest_historical_event_time(values: list[str]) -> str | None:
    """Return the original text for the latest valid instant, or stay unknown."""
    if not values:
        return None
    parsed: list[tuple[datetime, str]] = []
    for value in values:
        if value.endswith("-00:00"):
            # -00:00 is an unknown offset, so it cannot participate in
            # chronological selection as though it were UTC.
            return None
        try:
            instant = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if instant.tzinfo is None or instant.utcoffset() is None:
                return None
            parsed.append((instant.astimezone(timezone.utc), value))
        except (OverflowError, OSError, ValueError):
            return None
    return max(parsed, key=lambda item: (item[0], item[1]))[1]


@dataclass(frozen=True)
class EpistemicDevelopmentRule:
    rule_id: str; proposition_id: str; proposition_digest: str
    selector: Mapping[str, str]; evidence_relation: str
    dependency_kind: str; reliability_posture: str
    qualitative_rule_revision: str = QUALITATIVE_RULE
    independence_basis: str | None = None
    schema: str = RULE_SCHEMA


@dataclass(frozen=True)
class EpistemicDevelopmentConfig:
    enabled: bool; max_new_bindings_per_tick: int
    max_updated_propositions_per_tick: int
    rules: tuple[EpistemicDevelopmentRule, ...]
    allowed_namespaces: tuple[str, ...]
    schema: str = CONFIG_SCHEMA


@dataclass(frozen=True)
class _CalibrationReviewPreparation:
    report: Mapping[str, Any]
    rule: EpistemicDevelopmentRule
    calibration: Any
    forecast: Any
    current: Any
    binding_by_id: Mapping[str, Any]
    active_ids: tuple[str, ...]
    posture: Mapping[str, Any] | None
    stance: str | None
    recovery: Mapping[str, Any]


_CALIBRATION_REVIEW_PREVIEW_FIELDS = frozenset({
    "schema", "status", "calibration_id", "calibration_digest",
    "proposition_id", "proposition_digest", "forecast_state_digest",
    "current_state_digest", "source_binding_ids", "source_binding_digests",
    "active_binding_ids", "evidence_consistency", "receipt_recovery_status",
    "authority", "truth", "runtime_admission_issued",
    "epistemic_state_mutation_performed", "review_request",
    "review_request_digest", "proposed_stance", "evidence_posture",
    "proposed_update", "preview_digest",
})


def verify_epistemic_calibration_review_preview(value: Mapping[str, Any]) -> bool:
    """Verify preview integrity and its internal review-request bindings only."""
    if (not isinstance(value, Mapping)
            or set(value) != _CALIBRATION_REVIEW_PREVIEW_FIELDS
            or value.get("schema") !=
                "sentientos.epistemic_calibration_review_preview:v1"
            or value.get("status") not in (
                "reviewable", "unresolved", "already_applied")
            or value.get("authority") is not False
            or value.get("truth") is not False
            or value.get("runtime_admission_issued") is not False
            or value.get("epistemic_state_mutation_performed") is not False
            or not isinstance(value.get("preview_digest"), str)
            or re.fullmatch(r"sha256:[0-9a-f]{64}",
                value["preview_digest"]) is None):
        return False
    identity_patterns = {
        "calibration_id": r"epistemic-calibration:[0-9a-f]{24}",
        "proposition_id": r"proposition:[0-9a-f]{24}",
        "calibration_digest": r"sha256:[0-9a-f]{64}",
        "proposition_digest": r"sha256:[0-9a-f]{64}",
        "forecast_state_digest": r"sha256:[0-9a-f]{64}",
        "current_state_digest": r"sha256:[0-9a-f]{64}",
    }
    if (value.get("receipt_recovery_status") != "verified"
            or any(not isinstance(value.get(field), str)
                or re.fullmatch(pattern, value[field]) is None
                for field, pattern in identity_patterns.items())):
        return False
    source_ids = value.get("source_binding_ids")
    source_digests = value.get("source_binding_digests")
    active_ids = value.get("active_binding_ids")
    if (not isinstance(source_ids, list) or not source_ids
            or len(source_ids) > MAX_ACTIVE_EVIDENCE
            or any(not isinstance(item, str)
                or re.fullmatch(r"epistemic-evidence:[0-9a-f]{24}", item) is None
                for item in source_ids)
            or len(set(source_ids)) != len(source_ids)
            or not isinstance(source_digests, list)
            or len(source_digests) != len(source_ids)
            or any(not isinstance(item, str)
                or re.fullmatch(r"sha256:[0-9a-f]{64}", item) is None
                for item in source_digests)
            or not isinstance(active_ids, list)
            or len(active_ids) > MAX_ACTIVE_EVIDENCE
            or any(not isinstance(item, str)
                or re.fullmatch(r"epistemic-evidence:[0-9a-f]{24}", item) is None
                for item in active_ids)
            or len(set(active_ids)) != len(active_ids)
            or not set(source_ids) <= set(active_ids)):
        return False
    if value.get("evidence_consistency") not in (
            "consistent_with_bound_current_evidence",
            "unresolved_against_bound_evidence"):
        return False
    posture = value.get("evidence_posture")
    posture_fields = {"posture", "dependency_unresolved",
        "insufficient_independent_evidence", "record_count", "active_count",
        "independent_group_count"}
    if posture is not None:
        if (not isinstance(posture, Mapping)
                or set(posture) != posture_fields
                or posture.get("posture") not in (
                    "evidence_withdrawn", "no_evidence", "all_evidence_stale",
                    "support_only", "contradiction_only", "mixed", "context_only")
                or type(posture.get("dependency_unresolved")) is not bool
                or type(posture.get("insufficient_independent_evidence")) is not bool
                or any(type(posture.get(field)) is not int or posture[field] < 0
                    for field in ("record_count", "active_count",
                        "independent_group_count"))
                or posture.get("record_count") != len(active_ids)
                or posture.get("active_count") != posture.get("record_count")
                or posture.get("independent_group_count") >
                    posture.get("active_count")
                or posture.get("insufficient_independent_evidence") !=
                    (posture.get("independent_group_count") < 2)):
            return False
    semantic = {key: item for key, item in value.items()
        if key != "preview_digest"}
    try:
        preview_digest_matches = digest(semantic) == value["preview_digest"]
    except (TypeError, ValueError, UnicodeError):
        return False
    if not preview_digest_matches:
        return False
    request = value.get("review_request")
    request_digest = value.get("review_request_digest")
    if value["status"] == "reviewable":
        proposed = value.get("proposed_update")
        posture_name = (posture.get("posture")
            if isinstance(posture, Mapping) else None)
        expected_stance = ({"support_only": "provisionally_supported",
            "contradiction_only": "provisionally_contradicted",
            "mixed": "contested", "all_evidence_stale": "suspended"}.get(
                posture_name) if isinstance(posture_name, str) else None)
        if (not isinstance(posture, Mapping)
                or expected_stance != value.get("proposed_stance")):
            return False
        request_fields = {"calibration_id", "calibration_digest",
            "proposition_id", "proposition_digest", "forecast_state_digest",
            "current_state_digest", "source_binding_ids",
            "source_binding_digests", "active_binding_ids",
            "proposed_stance", "proposed_update", "evidence_consistency",
            "update_tick", "update_recorded_at"}
        proposed_fields = {"stance", "evidence_binding_ids", "reason",
            "uncertainty", "model_id", "proposer_kind", "proposer_id"}
        if not isinstance(request, Mapping):
            return False
        update_tick = request.get("update_tick")
        update_recorded_at = request.get("update_recorded_at")
        if (type(update_tick) is not int or update_tick < 0
                or not isinstance(update_recorded_at, str)
                or not update_recorded_at or len(update_recorded_at) > 128
                or update_recorded_at.endswith("-00:00")):
            return False
        try:
            update_instant = datetime.fromisoformat(
                update_recorded_at.replace("Z", "+00:00"))
        except ValueError:
            return False
        if (update_instant.tzinfo is None
                or update_instant.utcoffset() is None):
            return False
        try:
            request_digest_matches = request_digest == digest(dict(request))
        except (TypeError, ValueError, UnicodeError):
            return False
        return (isinstance(request, Mapping)
            and set(request) == request_fields
            and request_digest_matches
            and request.get("calibration_id") == value.get("calibration_id")
            and request.get("calibration_digest") == value.get("calibration_digest")
            and request.get("proposition_id") == value.get("proposition_id")
            and request.get("proposition_digest") == value.get("proposition_digest")
            and request.get("forecast_state_digest") == value.get("forecast_state_digest")
            and request.get("current_state_digest") == value.get("current_state_digest")
            and request.get("source_binding_ids") == value.get("source_binding_ids")
            and request.get("source_binding_digests") ==
                value.get("source_binding_digests")
            and request.get("active_binding_ids") == value.get("active_binding_ids")
            and request.get("proposed_stance") == value.get("proposed_stance")
            and request.get("evidence_consistency") ==
                value.get("evidence_consistency")
            and type(request.get("update_tick")) is int
            and request.get("update_tick") >= 0
            and isinstance(request.get("update_recorded_at"), str)
            and 1 <= len(request["update_recorded_at"]) <= 128
            and request.get("proposed_update") == proposed
            and isinstance(proposed, Mapping)
            and set(proposed) == proposed_fields
            and proposed.get("stance") == value.get("proposed_stance")
            and proposed.get("evidence_binding_ids") ==
                value.get("active_binding_ids")
            and proposed.get("reason") == "calibration_outcome"
            and proposed.get("uncertainty") ==
                _uncertainty_from_evidence_posture(posture)
            and proposed.get("model_id") is None
            and proposed.get("proposer_kind") == "deterministic_rule"
            and isinstance(proposed.get("proposer_id"), str)
            and bool(proposed.get("proposer_id"))
            and value.get("evidence_consistency") ==
                "consistent_with_bound_current_evidence")
    if (value["status"] == "already_applied"
            and value.get("evidence_consistency") !=
                "consistent_with_bound_current_evidence"):
        return False
    if (value["status"] == "already_applied" and posture is not None):
        return False
    if (value["status"] == "unresolved"
            and value.get("evidence_consistency") ==
                "consistent_with_bound_current_evidence"
            and posture is None):
        return False
    if (value.get("evidence_consistency") ==
            "unresolved_against_bound_evidence"
            and (value["status"] != "unresolved" or posture is not None)):
        return False
    return (request is None and request_digest is None
        and value.get("proposed_stance") is None
        and value.get("proposed_update") is None)


@dataclass(frozen=True)
class EpistemicDevelopmentFeedback:
    status: str; snapshot_id: str; rule_count: int; matched_fact_count: int
    new_binding_count: int; updated_proposition_count: int
    evidence_receipt_ids: tuple[str, ...]; state_receipt_ids: tuple[str, ...]
    successor_state_ids: tuple[str, ...]; generations: tuple[int, ...]
    next_tick_only: bool = True; authority: bool = False
    recovery_status: str = "not_composed"
    pending_evidence_intent_count: int = 0
    pending_state_intent_count: int = 0
    pending_transaction_count: int = 0
    recovered_receipt_count: int = 0
    omitted_binding_ids: tuple[str, ...] = ()
    omitted_proposition_ids: tuple[str, ...] = ()


def load_epistemic_development_config(path: str | Path) -> EpistemicDevelopmentConfig:
    try:
        raw = _strict_epistemic_development_json_loads(read_explicit_file(Path(path),
            max_bytes=MAX_EPISTEMIC_DEVELOPMENT_CONFIG_BYTES).decode("utf-8"))
    except (WindowsHandleCustodyError, UnicodeError, json.JSONDecodeError) as exc:
        raise EpistemicDevelopmentError("configuration_unreadable_or_invalid") from exc
    fields = {"schema", "enabled", "max_new_bindings_per_tick",
        "max_updated_propositions_per_tick", "allowed_namespaces", "rules"}
    if not isinstance(raw, Mapping) or set(raw) != fields:
        raise EpistemicDevelopmentError("configuration_fields_invalid")
    raw_rules = raw["rules"]
    raw_namespaces = raw["allowed_namespaces"]
    if (not isinstance(raw_rules, list)
            or any(not isinstance(item, Mapping) for item in raw_rules)
            or not isinstance(raw_namespaces, list)):
        raise EpistemicDevelopmentError("configuration_fields_invalid")
    try:
        rules = tuple(EpistemicDevelopmentRule(**item) for item in raw_rules)
    except TypeError as exc:
        raise EpistemicDevelopmentError("rule_invalid") from exc
    config = EpistemicDevelopmentConfig(raw["enabled"], raw["max_new_bindings_per_tick"],
        raw["max_updated_propositions_per_tick"], rules, tuple(raw_namespaces), raw["schema"])
    _validate_config(config)
    return config


def _validate_config(config: EpistemicDevelopmentConfig) -> None:
    if (not isinstance(config, EpistemicDevelopmentConfig)
            or config.schema != CONFIG_SCHEMA or type(config.enabled) is not bool):
        raise EpistemicDevelopmentError("configuration_schema_invalid")
    if (type(config.max_new_bindings_per_tick) is not int
            or not 1 <= config.max_new_bindings_per_tick <= MAX_BINDINGS_PER_TICK):
        raise EpistemicDevelopmentError("binding_bound_invalid")
    if (type(config.max_updated_propositions_per_tick) is not int
            or not 1 <= config.max_updated_propositions_per_tick <= MAX_PROPOSITIONS_PER_TICK):
        raise EpistemicDevelopmentError("proposition_bound_invalid")
    if (not isinstance(config.rules, tuple)
            or any(not isinstance(rule, EpistemicDevelopmentRule)
                for rule in config.rules)
            or not isinstance(config.allowed_namespaces, tuple)
            or any(type(namespace) is not str or not namespace
                for namespace in config.allowed_namespaces)
            or len(config.allowed_namespaces) !=
                len(set(config.allowed_namespaces))):
        raise EpistemicDevelopmentError("configuration_fields_invalid")
    ids: set[str] = set()
    for rule in config.rules:
        if (rule.schema != RULE_SCHEMA or type(rule.rule_id) is not str
                or not rule.rule_id or rule.rule_id in ids
                or type(rule.proposition_id) is not str or not rule.proposition_id
                or type(rule.proposition_digest) is not str
                or not isinstance(rule.selector, Mapping) or not rule.selector
                or set(rule.selector) - SELECTOR_FIELDS
                or any(type(value) is not str or not value
                    for value in rule.selector.values())
                or type(rule.evidence_relation) is not str
                or rule.evidence_relation not in {"supports", "contradicts"}
                or type(rule.dependency_kind) is not str
                or rule.dependency_kind not in {"unknown_dependency", "independently_sourced_observation"}
                or type(rule.reliability_posture) is not str
                or not rule.reliability_posture
                or rule.qualitative_rule_revision != QUALITATIVE_RULE):
            raise EpistemicDevelopmentError("rule_invalid")
        if rule.dependency_kind == "independently_sourced_observation" and not rule.independence_basis:
            raise EpistemicDevelopmentError("independence_not_established")
        basis = rule.independence_basis
        if basis is not None:
            try:
                basis_bytes = len(basis.encode("utf-8")) if isinstance(basis, str) else 1025
            except UnicodeEncodeError:
                basis_bytes = 1025
            if (not isinstance(basis, str) or not basis or basis != basis.strip()
                    or len(basis) > 256 or basis_bytes > 1024):
                raise EpistemicDevelopmentError("independence_basis_invalid")
        ids.add(rule.rule_id)


class ResidentEpistemicDevelopmentRuntime:
    """One bounded maintenance-cycle orchestrator; cadence remains daemon-owned."""

    def __init__(self, *, config: EpistemicDevelopmentConfig,
                 owner: PersistentEpistemicStateOwner,
                 mutation_controller: ResidentEpistemicStateMutationController,
                 admission_authority: RuntimeAdmissionAuthority,
                 admission_ledger: AdmissionLedger,
                 calibration_review_verifier: RuntimeAdmissionVerifier | None = None) -> None:
        _validate_config(config)
        self.config, self.owner = config, owner
        self.controller, self.authority = mutation_controller, admission_authority
        self.ledger = admission_ledger
        self.calibration_review_verifier = calibration_review_verifier
        for rule in config.rules:
            proposition = owner.proposition(rule.proposition_id)
            if proposition.proposition_digest != rule.proposition_digest:
                raise EpistemicDevelopmentError("proposition_digest_mismatch")
            if proposition.namespace not in config.allowed_namespaces or proposition.namespace not in owner.allowed_namespaces:
                raise EpistemicDevelopmentError("proposition_namespace_not_allowed")

    @staticmethod
    def _binding_semantics(binding: EvidenceBinding) -> tuple[Any, ...]:
        """Identity shared by freshness revisions of one exact source fact."""
        return (binding.proposition_id, binding.source_artifact_id, binding.source_digest,
            binding.source_schema, binding.source_class, binding.observation_time,
            binding.evidence_relation, binding.dependency_kind, binding.dependency_group,
            binding.upstream_binding_ids, binding.reliability_posture,
            binding.schema_version, tuple(sorted(binding.authority.items())))

    def _effective_bindings(self, proposition_id: str) -> tuple[EvidenceBinding, ...]:
        """Recover active plus uncommitted evidence without reviving removed history.

        Evidence records are append-only. Update events, rather than the registry,
        define active membership. An unreferenced record is a pending append whose
        state transaction did not complete, so it remains eligible for recovery.
        When one source fact has multiple freshness revisions, retain the most
        conservative posture while preserving every immutable registry record.
        """
        records = self.owner.bindings(proposition_id)
        events = self.owner.update_events(proposition_id)
        accounted = {binding_id for event in events
            for binding_id in (*event.added_binding_ids, *event.removed_binding_ids)}
        eligible_ids = set(self.owner.active_binding_ids(proposition_id)) | {
            item.binding_id for item in records if item.binding_id not in accounted}
        rank = {"current": 0, "stale": 1, "unknown": 2}
        by_semantics: dict[tuple[Any, ...], EvidenceBinding] = {}
        for item in records:
            if item.binding_id not in eligible_ids or item.withdrawn:
                continue
            key = self._binding_semantics(item)
            previous = by_semantics.get(key)
            if (previous is None or (rank[item.freshness], item.binding_id)
                    > (rank[previous.freshness], previous.binding_id)):
                by_semantics[key] = item
        return tuple(sorted(by_semantics.values(), key=lambda item: item.binding_id))

    @classmethod
    def _freshness_revision(cls, proposition_id: str,
            effective: Sequence[EvidenceBinding], active_ids: Sequence[str],
            records: Sequence[EvidenceBinding]) -> bool:
        prior = {item.binding_id: item for item in records
            if item.binding_id in set(active_ids)}
        return any(old.freshness == "current" and new.freshness in {"stale", "unknown"}
            and cls._binding_semantics(old) == cls._binding_semantics(new)
            for old in prior.values() for new in effective
            if old.proposition_id == proposition_id)

    def trace_proposition(self, *, proposition_id: str, reconstructed_at: str,
            max_events: int = 16, cognitive_tick: int | None = None) -> dict[str, Any]:
        """Return a bounded, explicitly selected, read-only evidence-to-state trace.

        Receipt verification is required before a state generation is described
        as admitted. Verification runs without transaction or receipt repair;
        incomplete custody fails closed. The trace is provenance, not a truth
        or authority judgment.
        """
        if (not isinstance(proposition_id, str) or not proposition_id
                or isinstance(max_events, bool) or not isinstance(max_events, int)
                or not 1 <= max_events <= 16 or not isinstance(reconstructed_at, str)
                or not reconstructed_at or len(reconstructed_at) > 128
                or (cognitive_tick is not None
                    and (type(cognitive_tick) is not int or cognitive_tick < 0))):
            raise EpistemicDevelopmentError("epistemic_trace_selection_invalid")
        try:
            _aware_instant(reconstructed_at)
        except ValueError as exc:
            raise EpistemicDevelopmentError(
                "epistemic_trace_selection_invalid") from exc
        if not any(rule.proposition_id == proposition_id for rule in self.config.rules):
            raise EpistemicDevelopmentError("epistemic_trace_proposition_not_configured")
        collection_kinds = ("updates", "states", "propositions", "bindings",
            "calibrations", "relations", "transactions")
        try:
            owner_boundary = tuple((kind, self.owner._collection_bytes(kind))
                for kind in collection_kinds)
        except EpistemicStateError as exc:
            raise EpistemicDevelopmentError(
                "epistemic_trace_owner_inventory_invalid") from exc
        def receipt_boundary() -> tuple[tuple[str, str, str], ...]:
            entries = []
            for stage in ("evidence", "state"):
                directory = self.controller.receipt_root / "receipts" / stage
                for path in sorted(directory.glob("*.json")):
                    raw = self.controller._read_bounded(path)
                    if raw is None:
                        raise EpistemicDevelopmentError(
                            "epistemic_trace_receipt_missing")
                    entries.append((stage, path.name,
                        hashlib.sha256(raw).hexdigest()))
            return tuple(entries)
        proposition = self.owner.proposition(proposition_id)
        recovery = self.controller.verify_receipts(repair=False)
        if recovery.get("status") != "verified":
            raise EpistemicDevelopmentError("epistemic_trace_receipts_unverified")
        receipt_inventory = receipt_boundary()
        recovery = self.controller.verify_receipts(repair=False)
        if recovery.get("status") != "verified":
            raise EpistemicDevelopmentError("epistemic_trace_receipts_unverified")
        bindings = self.owner.bindings(proposition_id)
        binding_ids: set[str] = set()
        for binding in bindings:
            try:
                expected_binding = make_evidence_binding(**{
                    key: value for key, value in asdict(binding).items()
                    if key not in {"binding_id", "binding_digest", "schema_version"}})
            except (TypeError, ValueError, EpistemicStateError) as exc:
                raise EpistemicDevelopmentError(
                    "epistemic_trace_binding_invalid") from exc
            if (binding != expected_binding
                    or binding.proposition_id != proposition_id
                    or binding.binding_id in binding_ids):
                raise EpistemicDevelopmentError(
                    "epistemic_trace_binding_identity_invalid")
            binding_ids.add(binding.binding_id)
        events = self.owner.update_events(proposition_id)
        if len(events) > max_events:
            raise EpistemicDevelopmentError("epistemic_trace_event_bound_exceeded")
        states = [state for state in self.owner._read("states")
            if state.get("proposition_id") == proposition_id]
        try:
            normalized_states = [_normalize_state_record(item) for item in states]
        except (KeyError, TypeError, ValueError) as exc:
            raise EpistemicDevelopmentError(
                "epistemic_trace_state_record_invalid") from exc
        ordered_states = sorted(normalized_states,
            key=lambda item: item.generation)
        if len(events) != len(ordered_states):
            raise EpistemicDevelopmentError(
                "epistemic_trace_event_state_coverage_mismatch")
        if (any(type(event.generation) is not int
                    or event.proposition_id != proposition_id for event in events)
                or sorted(event.generation for event in events) !=
                    list(range(len(events)))):
            raise EpistemicDevelopmentError(
                "epistemic_trace_event_generations_invalid")
        prior_digest = None
        for generation, state in enumerate(ordered_states):
            if (_identity("epistemic-state", state.payload()) !=
                    (state.state_id, state.state_digest)
                    or state.proposition_id != proposition_id
                    or type(state.generation) is not int
                    or state.generation != generation
                    or state.predecessor_state_digest != prior_digest
                    or state.stance not in STANCES
                    or not _has_false_authority(state.authority)):
                raise EpistemicDevelopmentError(
                    "epistemic_trace_state_lineage_invalid")
            prior_digest = state.state_digest
        for event in events:
            if (_identity("epistemic-update", event.identity_payload()) != (
                    event.event_id, event.event_digest)
                    or event.reason not in UPDATE_REASONS
                    or not _has_false_authority(event.authority)):
                raise EpistemicDevelopmentError(
                    "epistemic_trace_event_identity_invalid")
        state_by_digest = {item["state_digest"]: item for item in states}
        receipts: list[dict[str, Any]] = []
        for stage in ("evidence", "state"):
            directory = self.controller.receipt_root / "receipts" / stage
            for path in sorted(directory.glob("*.json")):
                raw = self.controller._read_bounded(path)
                if raw is None:
                    raise EpistemicDevelopmentError("epistemic_trace_receipt_missing")
                value = _strict_epistemic_development_json_loads(raw.decode("utf-8"))
                if stage == "evidence" and value.get("binding_id") in {
                        item.binding_id for item in bindings}:
                    receipts.append({"receipt_id": value["receipt_id"],
                        "receipt_digest": value["receipt_digest"], "stage": stage,
                        "binding_id": value["binding_id"], "admission_id": value["admission_id"]})
                if stage == "state" and value.get("successor_state_digest") in state_by_digest:
                    receipts.append({"receipt_id": value["receipt_id"],
                        "receipt_digest": value["receipt_digest"], "stage": stage,
                        "generation": value["generation"],
                        "successor_state_digest": value["successor_state_digest"],
                        "admission_id": value["admission_id"]})
        evidence_receipt_bindings = {item["binding_id"] for item in receipts
            if item["stage"] == "evidence"}
        state_receipt_digests = {item["successor_state_digest"] for item in receipts
            if item["stage"] == "state"}
        if (evidence_receipt_bindings != {item.binding_id for item in bindings}
                or state_receipt_digests != set(state_by_digest)):
            raise EpistemicDevelopmentError("epistemic_trace_receipt_link_missing")
        active = {item.binding_id: item for item in bindings
            if item.binding_id in set(self.owner.active_binding_ids(proposition_id))}
        # Reconstruct the evidence membership at each generation from the same
        # append-only event lineage used by the owner. This makes additions and
        # withdrawals visible together without treating either as truth.
        binding_by_id = {item.binding_id: item for item in bindings}
        active_at_generation: dict[int, tuple[str, ...]] = {}
        active_ids: set[str] = set()
        for event in events:
            active_ids.difference_update(event.removed_binding_ids)
            active_ids.update(event.added_binding_ids)
            if any(binding_id not in binding_by_id for binding_id in active_ids):
                raise EpistemicDevelopmentError("epistemic_trace_event_binding_missing")
            successor = state_by_digest.get(event.successor_state_digest)
            active_bindings = [binding_by_id[binding_id]
                for binding_id in active_ids]
            if any(binding.withdrawn for binding in active_bindings):
                raise EpistemicDevelopmentError(
                    "epistemic_trace_withdrawn_evidence_active")
            legacy_state = (isinstance(successor, Mapping)
                and successor.get("schema_version") == STATE_SCHEMA_V1)
            support_classifier = (_legacy_binding_supports_position
                if legacy_state else _binding_supports_position)
            contradiction_classifier = (_legacy_binding_contradicts_position
                if legacy_state else _binding_contradicts_position)
            expected_support = tuple(sorted(binding_id for binding_id in active_ids
                if support_classifier(binding_by_id[binding_id])))
            expected_contradiction = tuple(sorted(binding_id for binding_id in active_ids
                if contradiction_classifier(binding_by_id[binding_id])))
            state_schema = (successor.get("schema_version")
                if isinstance(successor, Mapping) else None)
            directional_freshness = state_schema not in {
                STATE_SCHEMA_V1, STATE_SCHEMA_V2}
            active_freshness = {binding.freshness
                for binding in active_bindings if not directional_freshness
                or support_classifier(binding)
                or contradiction_classifier(binding)}
            expected_freshness = ("current" if "current" in active_freshness else
                "stale" if "stale" in active_freshness else "unknown")
            if (successor is None
                    or successor.get("generation") != event.generation
                    or successor.get("predecessor_state_digest") !=
                        event.prior_state_digest
                    or successor.get("last_update_event_id") != event.event_id
                    or successor.get("evidence_set_digest") !=
                        digest(sorted(active_ids))
                    or tuple(successor.get("support_binding_ids", ())) !=
                        expected_support
                    or tuple(successor.get("contradiction_binding_ids", ())) !=
                        expected_contradiction
                    or successor.get("dependency_unresolved") != any(
                        binding.dependency_kind == "unknown_dependency"
                        for binding in active_bindings)
                    or successor.get("freshness") != expected_freshness):
                raise EpistemicDevelopmentError(
                    "epistemic_trace_event_state_evidence_mismatch")
            active_at_generation[event.generation] = tuple(sorted(active_ids))
        current = self.owner.current_state(proposition_id)
        latest_traced_state = max(states, key=lambda item: item["generation"]
            ) if states else None
        if ((current is None) != (latest_traced_state is None)
                or (current is not None and latest_traced_state is not None
                    and current.state_digest != latest_traced_state.get("state_digest"))
                or active_ids != set(active)):
            raise EpistemicDevelopmentError(
                "epistemic_trace_current_reconstruction_mismatch")
        projection = None
        if current is not None and cognitive_tick is not None:
            current_event = next((item for item in events
                if item.event_id == current.last_update_event_id), None)
            if current_event is None:
                raise EpistemicDevelopmentError(
                    "epistemic_trace_current_event_missing")
            if all(item.tick < cognitive_tick for item in events):
                projection = self.owner.cognitive_projection(max_states=1,
                    current_tick=cognitive_tick,
                    prioritized_proposition_ids=(proposition_id,),
                    repair_transactions=False)
                if (projection is not None
                        and (proposition_id not in projection.proposition_ids
                            or current.state_digest not in projection.state_digests)):
                    raise EpistemicDevelopmentError(
                        "epistemic_trace_prior_projection_mismatch")
        trace = {"schema": "sentientos.epistemic_proposition_trace:v2",
            "proposition": {"id": proposition.proposition_id,
                "digest": proposition.proposition_digest, "subject": proposition.subject,
                "predicate": proposition.predicate, "context_scope": dict(proposition.context_scope)},
            "evidence": [{"binding_id": item.binding_id,
                "binding_digest": item.binding_digest, "source_run_id": item.source_artifact_id,
                "source_digest": item.source_digest, "relation": item.evidence_relation,
                "reliability_posture": item.reliability_posture,
                "observation_time": item.observation_time, "freshness": item.freshness,
                "dependency_kind": item.dependency_kind,
                "withdrawn": item.withdrawn,
                "active": item.binding_id in active} for item in bindings],
            "states": [{"state_id": item["state_id"], "state_digest": item["state_digest"],
                "generation": item["generation"], "predecessor_digest": item.get("predecessor_state_digest"),
                "last_update_event_id": item["last_update_event_id"],
                "stance": item["stance"], "dependency_unresolved": item["dependency_unresolved"],
                "freshness": item["freshness"],
                "evidence_set_digest": item["evidence_set_digest"],
                "support_binding_ids": list(item["support_binding_ids"]),
                "contradiction_binding_ids": list(item["contradiction_binding_ids"])}
                    for item in sorted(states, key=lambda x: x["generation"])],
            "events": [{"event_id": event.event_id, "event_digest": event.event_digest,
                "generation": event.generation, "prior_state_digest": event.prior_state_digest,
                "successor_state_digest": event.successor_state_digest,
                "added_binding_ids": list(event.added_binding_ids),
                "removed_binding_ids": list(event.removed_binding_ids),
                "active_binding_ids_after": list(active_at_generation[event.generation]),
                "recorded_at": state_by_digest[event.successor_state_digest]["updated_at"]
                    if event.successor_state_digest in state_by_digest else None}
                for event in events],
            "mutation_receipts": receipts,
            "resulting_prior_projection": ({"projection_id": projection.projection_id,
                "projection_digest": projection.projection_digest,
                "state_digests": list(projection.state_digests),
                "delivered_tick": getattr(projection, "current_tick", None)}
                    if projection is not None else None),
            "original_observation_times_preserved": True,
            "reconstructed_at": reconstructed_at,
            "receipt_recovery_status": recovery.get("status"),
            "truth": False, "authority": False}
        if len(json.dumps(trace, sort_keys=True, separators=(",", ":"))) > 32_768:
            raise EpistemicDevelopmentError("epistemic_trace_size_bound_exceeded")
        try:
            final_owner_boundary = tuple((kind, self.owner._collection_bytes(kind))
                for kind in collection_kinds)
        except EpistemicStateError as exc:
            raise EpistemicDevelopmentError(
                "epistemic_trace_owner_inventory_invalid") from exc
        if final_owner_boundary != owner_boundary:
            raise EpistemicDevelopmentError(
                "epistemic_trace_owner_inventory_changed")
        if receipt_boundary() != receipt_inventory:
            raise EpistemicDevelopmentError(
                "epistemic_trace_receipt_inventory_changed")
        return trace

    @staticmethod
    def _matches(rule: EpistemicDevelopmentRule, fact: WorldStateFact) -> bool:
        values = {"source_kind": fact.source.kind, "source_id": fact.source.source_id,
            "subject_kind": fact.subject.subject_kind, "subject_id": fact.subject.subject_id,
            "stage": fact.stage, "disposition": fact.disposition}
        return all(values[key] == value for key, value in rule.selector.items())

    def _operator_correction_propositions(self, fact: WorldStateFact) -> frozenset[str] | None:
        """Resolve v5 operator correction citations without trusting their claims.

        ``None`` preserves the legacy configured selector behavior. A v5 report
        with an absent, malformed, or unknown citation resolves to an empty set
        and cannot be attached to any proposition by a broad operator selector.
        Resolved citations are used only to bind the report as contextualizing
        evidence; the ordinary independent evidence and mutation admissions
        remain the only way to change state.
        """
        if (fact.source.kind != "operator_input"
                or fact.source.schema_version != "sentientos.local_operator_feedback:v5"):
            return None
        payload = fact.payload if isinstance(fact.payload, Mapping) else {}
        target = payload.get("correction_target")
        text = payload.get("assertion_text")
        if not isinstance(text, str):
            return frozenset()
        expected_fields = {"schema_version", "request_id", "assistant_turn_id",
            "assistant_response_digest", "source_capture_digest",
            "followup_capture_digest", "conversation_citations", "assertion_text",
            "assertion_digest", "evidence_posture", "authority",
            "conversation_session_id", "correction_target"}
        if (fact.subject.subject_kind != "operator_reported_companion_feedback"
                or fact.stage != "observation" or fact.disposition != "reported"
                or fact.evidence_strength != "operator_assertion_unverified"
                or fact.effect_claimed is not False or fact.effect_proven is not False
                or payload.get("schema_version") != "sentientos.local_operator_feedback:v5"
                or set(payload) != expected_fields or not isinstance(target, Mapping)
                or not _valid_operator_assertion_text(text)
                or not isinstance(payload.get("request_id"), str)
                or not payload["request_id"] or len(payload["request_id"]) > 256
                or not isinstance(payload.get("assistant_turn_id"), str)
                or not payload["assistant_turn_id"]
                or len(payload["assistant_turn_id"]) > 256
                or payload.get("assertion_digest") != hashlib.sha256(
                    text.encode("utf-8")).hexdigest()
                or payload.get("evidence_posture") != "operator_assertion_unverified"
                or payload.get("authority") != {"decision": False,
                    "admission": False, "execution": False, "adoption": False,
                    "truth": False}):
            return frozenset()
        citations = payload.get("conversation_citations")
        if (any(not isinstance(payload.get(key), str)
                or re.fullmatch(r"[0-9a-f]{64}", payload[key]) is None
                for key in ("assistant_response_digest", "source_capture_digest",
                    "followup_capture_digest"))
                or not isinstance(citations, (tuple, list)) or not citations
                or len(citations) > 16
                or any(not isinstance(item, Mapping)
                    or set(item) != {"turn_id", "text_digest"}
                    or not isinstance(item.get("turn_id"), str)
                    or re.fullmatch(r"turn-[0-9a-f]{24}", item["turn_id"]) is None
                    or not isinstance(item.get("text_digest"), str)
                    or re.fullmatch(r"[0-9a-f]{64}", item["text_digest"]) is None
                    for item in citations)
                or len({item["turn_id"] for item in citations}) != len(citations)
                or not isinstance(payload.get("conversation_session_id"), str)
                or re.fullmatch(r"[a-z0-9][a-z0-9-]{7,63}",
                    payload["conversation_session_id"]) is None
                or set(target) != {"turn_id", "text_digest",
                    "epistemic_state_citation_ids"}):
            return frozenset()
        cited_turn = next((item for item in citations
            if item["turn_id"] == target.get("turn_id")), None)
        if (cited_turn is None or target.get("text_digest") != cited_turn["text_digest"]
                or not isinstance(target.get("epistemic_state_citation_ids"), (tuple, list))):
            return frozenset()
        identity = hashlib.sha256(json.dumps(dict(payload), sort_keys=True,
            separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()
        if fact.source.source_id != f"local-operator-feedback:{identity}":
            return frozenset()
        state_ids = target.get("epistemic_state_citation_ids")
        if (not isinstance(state_ids, (tuple, list)) or not state_ids
                or len(state_ids) > 16
                or any(not isinstance(item, str)
                    or re.fullmatch(r"epistemic-state:[0-9a-f]{24}", item) is None
                    for item in state_ids)
                or len(set(state_ids)) != len(state_ids)):
            return frozenset()
        return frozenset(self.owner.proposition_priorities_for_state_ids(state_ids))

    @staticmethod
    def _adapt(snapshot: WorldStateSnapshot, fact: WorldStateFact,
               rule: EpistemicDevelopmentRule) -> tuple[Any, EvidenceBinding]:
        embodied_lineage = _adapt_embodied_prediction_lineage(snapshot, fact, rule)
        if embodied_lineage is not None:
            return embodied_lineage
        observed = fact.observed_at
        historical_resource_fact = fact.source.kind == "resource_governor"
        resource_invocation_lineage = (historical_resource_fact and fact.subject.subject_kind in {
            "strategy_invocation_resource_lineage", "model_replacement_invocation_resource_lineage"})
        resource_payload = fact.payload if isinstance(fact.payload, Mapping) else {}
        predecessor_reference = resource_payload.get("predecessor_invocation_reference")
        predecessor_posture = resource_payload.get("predecessor_invocation_reference_posture")
        parent_reference_fields = {
            "receipt_id", "receipt_digest", "request_id", "source_user_turn_id"}
        parent_reference_shape_valid = (
            isinstance(predecessor_reference, Mapping)
            and set(predecessor_reference) == parent_reference_fields
            and isinstance(predecessor_reference.get("receipt_id"), str)
            and len(predecessor_reference["receipt_id"]) == 30
            and predecessor_reference["receipt_id"].startswith("lmrec-")
            and all(character in "0123456789abcdef"
                for character in predecessor_reference["receipt_id"][6:])
            and isinstance(predecessor_reference.get("receipt_digest"), str)
            and len(predecessor_reference["receipt_digest"]) == 64
            and all(character in "0123456789abcdef"
                for character in predecessor_reference["receipt_digest"])
            and isinstance(predecessor_reference.get("request_id"), str)
            and len(predecessor_reference["request_id"]) == 30
            and predecessor_reference["request_id"].startswith("lmreq-")
            and all(character in "0123456789abcdef"
                for character in predecessor_reference["request_id"][6:])
            and isinstance(predecessor_reference.get("source_user_turn_id"), str)
            and len(predecessor_reference["source_user_turn_id"]) == 29
            and predecessor_reference["source_user_turn_id"].startswith("turn-")
            and all(character in "0123456789abcdef"
                for character in predecessor_reference["source_user_turn_id"][5:]))
        exact_parent_reference_claim_valid = (
            predecessor_posture == "exact_predecessor_receipt_and_source_turn_reconciled"
            and parent_reference_shape_valid)
        chat_invocation_lineage_incomplete = (
            historical_resource_fact
            and fact.subject.subject_kind == "chat_process_software_generation_invocation"
            and (fact.disposition != "recorded"
                or (predecessor_reference is not None
                    and not exact_parent_reference_claim_valid)
                or (predecessor_posture
                    == "exact_predecessor_receipt_and_source_turn_reconciled"
                    and not exact_parent_reference_claim_valid)))
        resource_findings = resource_payload.get("lineage_findings")
        resource_findings_empty = (
            isinstance(resource_findings, (list, tuple)) and not resource_findings)
        incomplete_resource_lineage = (
            (resource_invocation_lineage
                and (fact.disposition != "verified" or not resource_findings_empty))
            or chat_invocation_lineage_incomplete)
        if (historical_resource_fact
                and fact.subject.subject_kind == "causal_resource_consumption"):
            incomplete_resource_lineage = incomplete_resource_lineage or (
                fact.disposition != "recorded"
                or resource_payload.get("lineage_posture") != "verified"
                or not resource_findings_empty
                or resource_payload.get("recovery_posture") != "reconciled_or_restored"
                or resource_payload.get("retention_posture") != "complete")
        historical_resource_introspection = (fact.source.kind == "owner_introspection"
            and fact.subject.subject_kind == "causal_resources")
        historical_unverified_owner_record = (fact.source.kind == "owner_introspection"
            and fact.subject.subject_kind == "post_adoption_attribution_campaign")
        if historical_unverified_owner_record:
            # The World-State row is a retrieval of a campaign record, not the
            # campaign's outcome event. Its declared completion time is
            # caller supplied and cannot be promoted to an epistemic event
            # timestamp without an authenticated source.
            observed = None
        historical_introspection_recovery_failure = (
            fact.source.kind == "owner_introspection"
            and fact.subject.subject_kind == "causal_introspection_recovery")
        historical_introspection_diagnostics = (
            fact.source.kind == "owner_introspection"
            and fact.subject.subject_kind == "snapshot_diagnostics")
        historical_software_launch_observation = (
            fact.source.kind == "runtime_supervisor"
            and fact.subject.subject_kind == "observed_running_software_generation")
        historical_transition_event = (
            fact.source.kind == "runtime_supervisor"
            and fact.subject.subject_kind in {"resident_model_transition", "software_generation_transition",
                "software_generation_transition_history_retention"}
            and isinstance(fact.payload, Mapping))
        historical_parent_lifecycle = (
            fact.source.kind == "runtime_supervisor"
            and fact.subject.subject_kind == "resident_parent_lifecycle_history")
        historical_chat_recovery_event = (
            fact.source.kind == "runtime_supervisor"
            and fact.subject.subject_kind == "chat_process_recovery_transition"
            and isinstance(fact.payload, Mapping)
            and fact.payload.get("phase_evidence_posture")
                == "canonical_installation_custody_and_digest_chain_checked_not_independently_signed")
        historical_chat_runtime_observation = (
            fact.source.kind == "runtime_supervisor"
            and fact.subject.subject_kind == "chat_process_runtime_generation_observation"
            and isinstance(fact.payload, Mapping)
            and isinstance(fact.payload.get("chat_process_runtime_observation"), Mapping)
            and fact.payload.get("event_time_posture")
                == "runtime_owner_observation_not_current_liveness")
        historical_serving_operation_attempt = (
            fact.source.kind == "runtime_supervisor"
            and fact.subject.subject_kind == "serving_operation_attempt"
            and isinstance(fact.payload, Mapping)
            and isinstance(fact.payload.get("serving_operation_attempt"), Mapping)
            and fact.payload.get("event_time_posture")
                == "reservation_time_not_model_load_time")
        historical_serving_operation_history = (
            fact.source.kind == "runtime_supervisor"
            and fact.subject.subject_kind == "serving_operation_history"
            and isinstance(fact.payload, Mapping)
            and fact.payload.get("historical_only") is True
            and fact.payload.get("current_model_claimed") is False
            and fact.payload.get("event_time_posture") in {
                "owner_observed_model_load_time",
                "reservation_time_model_load_outcome_unknown"})
        current_running_model_candidate = (
            fact.source.kind == "runtime_supervisor"
            and fact.subject.subject_kind == "observed_running_model")
        current_model_payload = fact.payload if isinstance(fact.payload, Mapping) else {}
        verified_current_running_model_observation = (
            current_running_model_candidate
            and fact.stage == "observation" and fact.disposition == "observed"
            and fact.evidence_strength in {
                "serving_session_observation", "current_serving_owner_session"}
            and isinstance(current_model_payload.get("running_model_identity_observed"), Mapping)
            and bool(current_model_payload.get("running_model_identity_observed"))
            and isinstance(current_model_payload.get("serving_session_id"), str)
            and bool(current_model_payload.get("serving_session_id"))
            and current_model_payload.get("event_time_posture")
                == "serving_session_observation_time_not_model_load_time"
            and isinstance(fact.observed_at, str)
            and _latest_historical_event_time([fact.observed_at]) is not None
            and current_model_payload.get("authority") is False
            and current_model_payload.get("effect_proven") is False
            and fact.effect_claimed is False and fact.effect_proven is False)
        unverified_current_running_model_observation = (
            current_running_model_candidate and not verified_current_running_model_observation)
        current_software_candidate = (
            fact.source.kind == "runtime_supervisor"
            and fact.subject.subject_kind == "verified_current_running_software_generation")
        current_software_payload = fact.payload if isinstance(fact.payload, Mapping) else {}
        def bound_digest(value: Any) -> bool:
            return (isinstance(value, str) and len(value) == 71
                and value.startswith("sha256:")
                and all(character in "0123456789abcdef" for character in value[7:]))
        verified_current_software_observation = (
            current_software_candidate
            and fact.stage == "observation" and fact.disposition == "observed"
            and current_software_payload.get("currentness_posture")
                == "owner_verified_process_and_source_at_observation"
            and current_software_payload.get("event_time_posture")
                == "owner_point_observation_time"
            and current_software_payload.get("process_identity_scope")
                == "pid_startup_argv_executable_entrypoint_module_origin_and_environment"
            and current_software_payload.get("software_generation_scope")
                == "configured_manifest_and_clean_repository_state_at_observation"
            and current_software_payload.get("loaded_code_identity_posture")
                == "not_independently_attested"
            and bound_digest(current_software_payload.get("running_software_generation_observed"))
            and bound_digest(current_software_payload.get("software_generation"))
            and current_software_payload.get("running_software_generation_observed")
                == current_software_payload.get("software_generation")
            and bound_digest(current_software_payload.get("process_instance_id"))
            and bound_digest(current_software_payload.get("provenance_digest"))
            and isinstance(current_software_payload.get("repository_commit"), str)
            and bool(current_software_payload.get("repository_commit"))
            and isinstance(current_software_payload.get("repository_tree"), str)
            and bool(current_software_payload.get("repository_tree"))
            and isinstance(fact.observed_at, str)
            and _latest_historical_event_time([fact.observed_at]) is not None
            and current_software_payload.get("authority") is False
            and current_software_payload.get("effect_proven") is False
            and fact.effect_claimed is False and fact.effect_proven is False)
        unverified_current_software_observation = (
            current_software_candidate and not verified_current_software_observation)
        historical_transition_observation = (
            historical_transition_event
            and fact.subject.subject_kind == "resident_model_transition"
            and fact.payload.get("transition_phase") in {"b_epoch_observed", "post_restoration_observed"})
        qualified_transition_observation = (
            historical_transition_observation
            and fact.disposition == "completed"
            and fact.payload.get("transition_observation_posture")
                == "owner_verified_durable_cognition_history_handoff")

        historical_undated_consequence = (fact.source.kind == "embodiment"
            and fact.subject.subject_kind in {"embodied_strategy_experiment",
                                               "developmental_model_replacement_experiment",
                                               "embodied_consequence_chain",
                                               "embodied_action_expectation",
                                               "avatar_renderer_handoff",
                                               "avatar_renderer_report",
                                               "embodied_consequence_attribution",
                                               "embodied_prediction_comparison",
                                               "embodied_proposal_fulfillment_receipt"})
        historical_consequence_chain = (fact.source.kind == "embodiment"
            and fact.subject.subject_kind == "embodied_consequence_chain")
        historical_embodied_event_fields = {
            "embodied_action_expectation": ("created_at",),
            "avatar_renderer_handoff": ("commanded_at",),
            "avatar_renderer_report": ("completed_at",),
            "avatar_independently_observed_state": ("observed_at",),
            "embodied_consequence_attribution": ("evaluated_at",),
            "embodied_prediction_comparison": ("evaluated_at",),
        }.get(fact.subject.subject_kind)
        historical_strategy_proposal = (fact.source.kind == "embodiment"
            and fact.subject.subject_kind == "embodied_strategy_proposal")
        historical_strategy_review = (fact.source.kind == "embodiment"
            and fact.subject.subject_kind == "embodied_strategy_proposal_review")
        unverified_embodiment_observation = (fact.source.kind == "embodiment"
            and (isinstance(fact.payload.get("embodiment_evidence_class"), str)
                or fact.subject.subject_kind == "avatar_independently_observed_state"))
        stable_source_digest, source_digest_well_formed = _epistemic_source_digest(fact)
        source_integrity_conflict = (not source_digest_well_formed
            or fact.source.finding != "ok" or any(
            conflict.subject_id == fact.source.source_id
            and conflict.conflict_type in {"source_digest_mismatch",
                "source_observation_time_mismatch"}
            for conflict in snapshot.conflicts))
        quarantine_payload = fact.payload if isinstance(fact.payload, Mapping) else {}
        quarantine_custody_context = (
            fact.source.kind == "quarantine"
            and fact.subject.subject_kind == "quarantine_custody_observation"
            and quarantine_payload.get("observation_schema")
                == "sentientos.integrity_quarantine_custody_observation:v1"
            and quarantine_payload.get("source_owner")
                == "sentientos.integrity_quarantine.load_state_with_status"
            and quarantine_payload.get("custody_result") in {
                "first_use_absent", "valid_v1", "invalid", "observer_unavailable"}
            and quarantine_payload.get("event_time_posture")
                == "daemon_tick_point_observation_of_owner_read"
            and quarantine_payload.get("independent_signature") is False
            and quarantine_payload.get("attack_established") is False
            and quarantine_payload.get("authority") is False
            and quarantine_payload.get("effect_authority") is False
            and fact.effect_claimed is False and fact.effect_proven is False)
        quarantine_incident_custody_context = (
            fact.source.kind == "quarantine"
            and fact.source.source_id == "integrity-quarantine-incident-custody:resident-daemon"
            and fact.subject.subject_kind == "quarantine_incident_custody_observation"
            and fact.stage == "observation"
            and fact.disposition in {"recorded", "degraded"}
            and fact.evidence_strength == "owner_observed_local_incident_custody_reconciliation"
            and quarantine_payload.get("observation_schema")
                == "sentientos.integrity_quarantine_incident_custody_observation:v1"
            and quarantine_payload.get("source_owner")
                == "sentientos.integrity_incident.inspect_quarantine_incident_custody"
            and quarantine_payload.get("reconciliation_status") in {
                "complete_local_custody", "incomplete", "conflict",
                "incomplete_identity", "observer_unavailable"}
            and quarantine_payload.get("event_time_posture")
                == "historical_activation_reference_reconciled_at_observation"
            and quarantine_payload.get("feed_is_authenticated") is False
            and quarantine_payload.get("attack_established") is False
            and quarantine_payload.get("hostile_activity_established") is False
            and quarantine_payload.get("defensive_consequence_established") is False
            and quarantine_payload.get("cause_unknown") is True
            and quarantine_payload.get("authority") is False
            and quarantine_payload.get("current_truth") is False
            and quarantine_payload.get("effect_proven") is False
            and quarantine_payload.get("effect_authority") is False
            and quarantine_payload.get("read_only") is True
            and quarantine_payload.get("artifact_status") in {"valid", "missing", "invalid", "conflict", "not_checked"}
            and quarantine_payload.get("feed_status") in {"present_unverified", "missing", "invalid", "conflict", "not_checked"}
            and quarantine_payload.get("catalog_status") in {"present_unverified", "missing", "incomplete", "invalid", "conflict", "unsupported", "unavailable"}
            and type(quarantine_payload.get("catalog_duplicate_count")) is int
            and 0 <= quarantine_payload["catalog_duplicate_count"] <= 8_192
            and quarantine_payload.get("catalog_row_is_authenticated") is False
            and _valid_optional_lower_sha256(quarantine_payload.get("artifact_sha256"))
            and _valid_optional_lower_sha256(quarantine_payload.get("feed_row_sha256"))
            and _valid_optional_lower_sha256(quarantine_payload.get("catalog_entry_sha256"))
            and fact.effect_claimed is False and fact.effect_proven is False)
        attestation_payload = fact.payload if isinstance(fact.payload, Mapping) else {}
        attestation_snapshot_verification_context = (
            fact.source.kind == "audit_trust"
            and fact.source.source_id == "attestation-snapshot-verification:resident-daemon"
            and fact.subject.subject_kind == "attestation_snapshot_verification_observation"
            and fact.stage == "observation"
            and fact.disposition == "degraded"
            and fact.evidence_strength == "owner_observed_signature_chain_verification_failure"
            and attestation_payload.get("observation_schema") in {
                "sentientos.attestation_snapshot_verification_observation:v1",
                "sentientos.attestation_snapshot_verification_observation:v2",
            }
            and (attestation_payload.get("failed_signature_record_sha256") is None
                or (isinstance(attestation_payload.get("failed_signature_record_sha256"), str)
                    and len(attestation_payload["failed_signature_record_sha256"]) == 64
                    and all(ch in "0123456789abcdef"
                        for ch in attestation_payload["failed_signature_record_sha256"])))
            and attestation_payload.get("source_owner")
                == "sentientos.attestation_snapshot.verify_recent_snapshots"
            and attestation_payload.get("event_time_posture")
                == "daemon_tick_point_observation_of_bounded_verifier"
            and attestation_payload.get("verification_result") in {"warn", "fail"}
            and attestation_payload.get("verification_ok") is False
            and isinstance(attestation_payload.get("verification_reason"), str)
            and type(attestation_payload.get("checked_signature_count")) is int
            and 0 <= attestation_payload["checked_signature_count"] <= 64
            and attestation_payload.get("cause_unknown") is True
            and attestation_payload.get("attack_established") is False
            and attestation_payload.get("hostile_activity_established") is False
            and attestation_payload.get("compromise_established") is False
            and attestation_payload.get("authority") is False
            and attestation_payload.get("effect_proven") is False
            and attestation_payload.get("effect_authority") is False
            and attestation_payload.get("independent_signature") is False
            and attestation_payload.get("read_only") is True
            and fact.effect_claimed is False and fact.effect_proven is False)
        integrity_payload = fact.payload if isinstance(fact.payload, Mapping) else {}
        integrity_controller_context = (
            fact.source.kind == "audit_trust"
            and fact.source.source_id == "integrity-controller:resident-daemon"
            and fact.subject.subject_kind == "integrity_controller_observation"
            and fact.stage == "observation"
            and fact.disposition in {"recorded", "degraded", "unavailable"}
            and fact.evidence_strength in {
                "source_integrity_status", "integrity_controller_observation_unavailable"}
            and integrity_payload.get("observation_schema") in {
                "sentientos.integrity_controller_observation:v1",
                "sentientos.integrity_controller_observation:v2",
            }
            and integrity_payload.get("source_owner")
                == "sentientos.integrity_controller.evaluate_integrity"
            and integrity_payload.get("event_time_posture")
                == "daemon_tick_point_observation_of_integrity_controller"
            and integrity_payload.get("controller_posture") in {"ok", "warn", "fail", "unknown"}
            and type(integrity_payload.get("gate_count")) is int
            and 0 <= integrity_payload["gate_count"] <= 32
            and isinstance(integrity_payload.get("gate_results"), list)
            and len(integrity_payload["gate_results"]) == integrity_payload["gate_count"]
            and all(isinstance(gate, Mapping)
                and (gate.get("failed_record_sha256") is None
                    or (isinstance(gate.get("failed_record_sha256"), str)
                        and len(gate["failed_record_sha256"]) == 64
                        and all(ch in "0123456789abcdef"
                            for ch in gate["failed_record_sha256"])))
                for gate in integrity_payload["gate_results"])
            and integrity_payload.get("cause_unknown") is True
            and integrity_payload.get("attack_established") is False
            and integrity_payload.get("hostile_activity_established") is False
            and integrity_payload.get("compromise_established") is False
            and integrity_payload.get("effect_proven") is False
            and integrity_payload.get("effect_authority") is False
            and integrity_payload.get("authority") is False
            and integrity_payload.get("current_truth") is False
            and integrity_payload.get("read_only") is True
            and fact.effect_claimed is False and fact.effect_proven is False
        )
        unverified_source_context = (historical_undated_consequence
            or fact.source.kind == "operator_input"
            or historical_unverified_owner_record
            or historical_chat_recovery_event or historical_chat_runtime_observation
            or historical_parent_lifecycle
            or historical_introspection_recovery_failure
            or historical_introspection_diagnostics
            or historical_software_launch_observation
            or unverified_current_running_model_observation
            or historical_serving_operation_attempt or historical_serving_operation_history
            or (historical_transition_observation and not qualified_transition_observation)
            or historical_strategy_proposal
            or historical_strategy_review or unverified_embodiment_observation
            or incomplete_resource_lineage or source_integrity_conflict
            or unverified_current_software_observation)
        stable_fact_identity = {"source_id": fact.source.source_id, "fact_id": fact.fact_id}
        artifact_id = "world-state-fact:" + hashlib.sha256(json.dumps(stable_fact_identity,
            sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()[:32]
        if (historical_serving_operation_history and isinstance(fact.payload, Mapping)):
            # Preserve the event time from the canonical serving receipt or
            # reservation. World-State retrieval time is not a substitute.
            source_event_time = fact.payload.get("event_time")
            observed = (_latest_historical_event_time([source_event_time])
                if isinstance(source_event_time, str) else None)
        if (historical_chat_runtime_observation and isinstance(fact.payload, Mapping)):
            # The runtime row timestamp is a historical observation event, not
            # retrieval time. Preserve it in the evidence binding while the
            # freshness posture below remains non-current.
            runtime_observation = fact.payload.get("chat_process_runtime_observation")
            source_event_time = (fact.payload.get("event_time")
                if isinstance(fact.payload.get("event_time"), str)
                else runtime_observation.get("observed_at")
                    if isinstance(runtime_observation, Mapping) else None)
            observed = (_latest_historical_event_time([source_event_time])
                if isinstance(source_event_time, str) else None)
        if (historical_chat_recovery_event and isinstance(fact.payload, Mapping)):
            # Preserve the evidenced phase interval's latest source event.
            # Reconstruction/retrieval time is never used to complete a
            # missing transition phase.
            phase_times = fact.payload.get("phase_event_times")
            source_event_times = ([phase_times.get(key) for key in (
                "attempt_started_at", "readiness_observed_at", "snapshot_advanced_at")]
                if isinstance(phase_times, Mapping) else [])
            observed = _latest_historical_event_time([
                value for value in source_event_times if isinstance(value, str)])
        if (historical_resource_fact and fact.subject.subject_kind == "host_resource_snapshot"
                and isinstance(fact.payload, Mapping)):
            # The snapshot's payload timestamp belongs to the owner's
            # digest-bound telemetry object. The World-State row timestamp is
            # retrieval metadata and must not be substituted during replay.
            source_event_time = fact.payload.get("observed_at")
            observed = (_latest_historical_event_time([source_event_time])
                if isinstance(source_event_time, str) else None)
        elif fact.source.kind == "resource_governor" and isinstance(fact.payload, Mapping):
            if fact.subject.subject_kind == "chat_process_software_generation_invocation":
                # The receipt's observed_at is custody metadata outside its
                # semantic receipt digest. Retain it in the source payload, but
                # do not promote it into an epistemic event time.
                event_time_posture = fact.payload.get("event_time_posture")
                source_event_time = fact.payload.get("event_time")
                historical_times = (
                    [source_event_time]
                    if event_time_posture == "invocation_receipt_created_at_semantic_digest_bound"
                        and isinstance(source_event_time, str)
                    else [])
            else:
                historical_times = [str(item.get("observed_at")) for item in fact.payload.get("consumption_receipts", ())
                                    if isinstance(item, Mapping) and item.get("observed_at")]
            if resource_invocation_lineage:
                historical_times.extend(str(item) for item in fact.payload.get("event_times", ())
                    if isinstance(item, str))
            observed = _latest_historical_event_time(historical_times)
        if historical_consequence_chain and isinstance(fact.payload, Mapping):
            event_times = fact.payload.get("event_times")
            event_time_fields = ("expectation_created_at", "commanded_at",
                "renderer_started_at", "renderer_completed_at", "claimed_observation_at",
                "comparison_evaluated_at")
            if isinstance(event_times, Mapping):
                raw_times = [event_times.get(key) for key in event_time_fields
                    if event_times.get(key) is not None]
                normalized_times = [value for value in raw_times if isinstance(value, str)]
                observed = (_latest_historical_event_time(normalized_times)
                    if len(normalized_times) == len(raw_times) and raw_times else None)
            else:
                observed = None
        if (fact.source.kind == "embodiment" and historical_embodied_event_fields
                and isinstance(fact.payload, Mapping)):
            raw_times = [fact.payload.get(key) for key in historical_embodied_event_fields
                if fact.payload.get(key) is not None]
            normalized_times = [value for value in raw_times if isinstance(value, str)]
            observed = (_latest_historical_event_time(normalized_times)
                if len(normalized_times) == len(raw_times) and raw_times else None)
        if fact.source.kind == "runtime_supervisor":
            if fact.subject.subject_kind == "resident_parent_lifecycle_history" and isinstance(fact.payload, Mapping):
                event_time = fact.payload.get("event_time")
                observed = (_latest_historical_event_time([event_time])
                    if fact.payload.get("event_time_posture") == "verified_historical_receipt_time"
                    and isinstance(event_time, str) else None)
            elif fact.subject.subject_kind == "serving_operation_attempt" and isinstance(fact.payload, Mapping):
                attempt = fact.payload.get("serving_operation_attempt")
                event_time = attempt.get("reserved_at") if isinstance(attempt, Mapping) else None
                observed = (_latest_historical_event_time([event_time])
                    if isinstance(event_time, str) else None)
            elif fact.subject.subject_kind == "chat_process_runtime_generation_observation" and isinstance(fact.payload, Mapping):
                runtime_observation = fact.payload.get("chat_process_runtime_observation")
                event_time = runtime_observation.get("observed_at") if isinstance(
                    runtime_observation, Mapping) else None
                observed = (_latest_historical_event_time([event_time])
                    if isinstance(event_time, str) else None)
            elif fact.subject.subject_kind == "chat_process_recovery_transition" and isinstance(fact.payload, Mapping):
                phase_times = fact.payload.get("phase_event_times")
                values = ([phase_times.get(key) for key in (
                    "attempt_started_at", "readiness_observed_at", "snapshot_advanced_at")
                    if phase_times.get(key) is not None] if isinstance(phase_times, Mapping) else [])
                normalized_values = [value for value in values if isinstance(value, str)]
                observed = (_latest_historical_event_time(normalized_values)
                    if values and len(normalized_values) == len(values) else None)
            elif fact.subject.subject_kind in {"resident_model_transition",
                    "software_generation_transition"} and isinstance(fact.payload, Mapping):
                event_time = fact.payload.get("event_time")
                observed = (_latest_historical_event_time([event_time])
                    if isinstance(event_time, str) else None)
            elif fact.subject.subject_kind == "observed_running_software_generation" and isinstance(fact.payload, Mapping):
                event_time = fact.payload.get("startup_timestamp")
                observed = (_latest_historical_event_time([event_time])
                    if isinstance(event_time, str) else None)
            elif fact.subject.subject_kind == "observed_running_model":
                # This is the serving owner's point observation time, not the
                # model-load event time. Reject session records without it.
                observed = (_latest_historical_event_time([fact.observed_at])
                    if verified_current_running_model_observation
                    and isinstance(fact.observed_at, str) else None)
            elif fact.subject.subject_kind in {"resident_model_transition_recovery",
                    "software_generation_transition_recovery"}:
                # Journal reconstruction time is not a transition event.
                observed = None
        if (fact.source.kind == "embodiment"
                and fact.subject.subject_kind == "developmental_model_replacement_experiment"
                and isinstance(fact.payload, Mapping)):
            observations = fact.payload.get("observations")
            if isinstance(observations, (list, tuple)):
                event_times = [item.get("inference_event_time") for item in observations
                    if isinstance(item, Mapping) and isinstance(item.get("inference_event_time"), str)]
                malformed_time = any(isinstance(item, Mapping)
                    and item.get("inference_event_time") is not None
                    and not isinstance(item.get("inference_event_time"), str) for item in observations)
                observed = (None if malformed_time else
                    _latest_historical_event_time(event_times) if event_times else None)
        if historical_resource_introspection and isinstance(fact.payload, Mapping):
            observations = fact.payload.get("observations", ())
            if not isinstance(observations, (list, tuple)):
                observations = ()
            def unique_observation_value(key: str) -> Any:
                matches = [item.get("value") for item in observations
                    if isinstance(item, Mapping) and item.get("key") == key]
                return matches[0] if len(matches) == 1 else None

            latest_event = unique_observation_value("latest_consumption_event_at")
            if latest_event:
                observed = (_latest_historical_event_time([latest_event])
                    if isinstance(latest_event, str) else None)
            else:
                observed = None
            retained = unique_observation_value("ledger_digest")
            installation = unique_observation_value("installation_identity")
            provisioning = unique_observation_value("provisioning_id")
            manifest_digest = unique_observation_value("manifest_digest")
            if all(isinstance(value, str) and value for value in (
                    retained, installation, provisioning, manifest_digest)):
                stable_identity = {"installation_identity": installation,
                    "provisioning_id": provisioning, "manifest_digest": manifest_digest,
                    "ledger_digest": retained}
                stable_source_digest = "sha256:" + hashlib.sha256(json.dumps(stable_identity,
                    sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
                artifact_id = "resource-introspection:" + hashlib.sha256(json.dumps(stable_identity,
                    sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()[:32]
        if (not isinstance(observed, str)
                or _latest_historical_event_time([observed]) is None):
            observed = None
        if unverified_current_software_observation:
            # A malformed currentness claim cannot supply a source event time.
            observed = None
        if source_integrity_conflict:
            # Keep malformed producer records visible as context, but do not
            # let a failed source binding provide an event time or support.
            observed = None
        # A snapshot's reconstruction clock is not a source event time. Preserve
        # missing event time as a stable semantic value for every source kind.
        missing_source_time = observed is None
        observed = observed or "undated"
        provenance_values: dict[str, Any] = {"snapshot_id": snapshot.snapshot_id, "snapshot_digest": snapshot.digest,
            "fact_id": fact.fact_id, "source_id": fact.source.source_id, "source_kind": fact.source.kind,
            "rule_id": rule.rule_id, "proposition_id": rule.proposition_id,
            "proposition_digest": rule.proposition_digest, "adapter_id": ADAPTER_ID,
            "event_time_posture": "owner_verified_current_software_point_observation"
                if verified_current_software_observation
                else "verified_serving_session_observation_time_not_model_load_time"
                if verified_current_running_model_observation
                else "unverified_running_model_context_time_unknown"
                if unverified_current_running_model_observation
                else "unverified_current_software_context_time_unknown"
                if unverified_current_software_observation
                else "software_launch_time_not_current_liveness"
                if historical_software_launch_observation
                else "parent_lifecycle_receipt_time_not_reconstruction_time"
                if historical_parent_lifecycle
                else "runtime_owner_observation_time_not_current_liveness"
                if historical_chat_runtime_observation else "chat_recovery_phase_time_not_process_liveness_or_inference_time"
                if historical_chat_recovery_event else "transition_stage_time_not_cognition_event_time"
                if historical_transition_observation else "historical_transition_stage_event_time"
                if historical_transition_event else "historical_or_unknown"
                if historical_resource_fact or historical_resource_introspection
                or historical_undated_consequence or historical_unverified_owner_record
                or historical_introspection_recovery_failure
                or historical_introspection_diagnostics
                or historical_strategy_proposal or historical_strategy_review
                or source_integrity_conflict
                else "source_time_unverified" if unverified_embodiment_observation
                else "source_time_missing" if missing_source_time
                else "source_observed"}
        if historical_unverified_owner_record and isinstance(fact.payload, Mapping):
            provenance_values["post_adoption_campaign_time_claim"] = {
                "declared_completed_at": fact.payload.get("declared_completed_at"),
                "event_time_posture": fact.payload.get("event_time_posture"),
                "source_issuer_posture": fact.payload.get("source_issuer_posture"),
            }
        if historical_introspection_diagnostics and isinstance(fact.payload, Mapping):
            def diagnostic_rows(key: str, fields: tuple[str, ...]) -> list[dict[str, Any]]:
                rows = fact.payload.get(key)
                if not isinstance(rows, (list, tuple)):
                    return []
                retained: list[dict[str, Any]] = []
                for row in rows[:16]:
                    if not isinstance(row, Mapping):
                        continue
                    selected = {field: row.get(field) for field in fields}
                    if all(isinstance(value, str) and value and len(value) <= 512
                            for value in selected.values()):
                        retained.append(selected)
                return retained

            conflict_rows: list[dict[str, Any]] = []
            raw_conflicts = fact.payload.get("conflicts")
            if isinstance(raw_conflicts, (list, tuple)):
                for row in raw_conflicts[:16]:
                    if (isinstance(row, Mapping)
                            and isinstance(row.get("observation_key"), str)
                            and isinstance(row.get("projection_ids"), (list, tuple))
                            and all(isinstance(item, str) and item
                                for item in row["projection_ids"][:64])):
                        conflict_rows.append({"observation_key": row["observation_key"][:512],
                            "projection_ids": list(row["projection_ids"][:64])})
            provenance_values["causal_introspection_snapshot_diagnostics"] = {
                "snapshot_completion_posture": fact.payload.get("snapshot_completion_posture"),
                "conflict_count": fact.payload.get("conflict_count"),
                "conflict_posture": fact.payload.get("conflict_posture"),
                "omitted_conflict_count": fact.payload.get("omitted_conflict_count"),
                "capture_findings": diagnostic_rows("capture_findings",
                    ("owner_id", "domain", "error_code", "error_class")),
                "conflicts": conflict_rows,
                "omitted_capture_finding_count": fact.payload.get("omitted_capture_finding_count"),
            }
        introspection_lineage_fields = (
            "introspection_snapshot_id", "introspection_snapshot_digest",
            "introspection_snapshot_generation", "introspection_snapshot_predecessor_digest",
            "introspection_capture_tick", "introspection_snapshot_completion_posture")
        if (fact.source.kind == "owner_introspection" and isinstance(fact.payload, Mapping)
                and all(key in fact.payload for key in introspection_lineage_fields)):
            provenance_values["causal_introspection_snapshot_lineage"] = {
                key: fact.payload[key] for key in introspection_lineage_fields}
        if (fact.source.kind == "operator_input"
                and fact.source.schema_version == "sentientos.local_operator_feedback:v5"
                and isinstance(fact.payload, Mapping)):
            provenance_values["operator_assertion_digest"] = fact.payload.get(
                "assertion_digest")
        provenance = json.dumps(provenance_values, sort_keys=True, separators=(",", ":"))
        proof = make_epistemic_evidence_source_proof(source_artifact_id=artifact_id,
            source_digest=stable_source_digest, source_schema=fact.source.schema_version,
            source_class=fact.source.kind, recorded_at=observed, adapter_id=ADAPTER_ID,
            provenance_id=provenance)
        # Source freshness is evidence metadata, not an adapter default.  A
        # degraded or undated snapshot must remain unknown; only a fresh,
        # healthy source may be represented as current.
        source_staleness = str(fact.source.staleness or "unknown").lower()
        if (not historical_resource_fact and not historical_resource_introspection
                and not historical_introspection_diagnostics
                and not historical_parent_lifecycle
                and not historical_undated_consequence and not historical_unverified_owner_record
                and not historical_transition_event and not historical_chat_recovery_event
                and not historical_chat_runtime_observation
                and not historical_software_launch_observation
                and not historical_strategy_proposal and not historical_strategy_review
                and not unverified_embodiment_observation
                and not unverified_current_software_observation
                and not unverified_current_running_model_observation
                and source_staleness == "fresh" and fact.source.finding == "ok" and not snapshot.degraded):
            freshness = "current"
        elif source_staleness in {"aging", "stale", "expired"}:
            freshness = "stale"
        else:
            freshness = "unknown"
        binding = make_evidence_binding(proposition_id=rule.proposition_id,
            source_artifact_id=artifact_id, source_digest=stable_source_digest,
            source_schema=fact.source.schema_version, source_class=fact.source.kind,
            observation_time=observed,
            evidence_relation="contextualizes" if (unverified_source_context
                or historical_transition_event or quarantine_custody_context
                or quarantine_incident_custody_context
                or attestation_snapshot_verification_context
                or integrity_controller_context) else rule.evidence_relation,
            dependency_kind=("unknown_dependency" if (unverified_source_context
                or historical_transition_event or quarantine_custody_context
                or quarantine_incident_custody_context
                or attestation_snapshot_verification_context
                or integrity_controller_context)
                else rule.dependency_kind),
            dependency_group=(rule.independence_basis if rule.dependency_kind == "independently_sourced_observation"
                and not unverified_source_context and not historical_transition_event
                and not quarantine_custody_context
                and not quarantine_incident_custody_context
                and not attestation_snapshot_verification_context
                and not integrity_controller_context else None),
            upstream_binding_ids=(), freshness=freshness,
            reliability_posture=("qualified_historical_transition_owner_observation"
                if qualified_transition_observation
                else "unqualified_transition_observation_context" if historical_transition_observation
                else "historical_transition_event_context" if historical_transition_event
                else "historical_launch_provenance_context" if historical_software_launch_observation
                else "unverified_running_model_context_only" if unverified_current_running_model_observation
                else "proposal_source_not_world_truth" if historical_strategy_proposal
                else "unverified_review_context_only" if historical_strategy_review
                else "resource_lineage_incomplete_context_only" if incomplete_resource_lineage
                else "quarantine_custody_status_context_only" if quarantine_custody_context
                else "quarantine_incident_custody_context_only" if quarantine_incident_custody_context
                else "attestation_signature_verifier_result_context_only" if attestation_snapshot_verification_context
                else "integrity_controller_verification_context_only" if integrity_controller_context
                else "operator_assertion_unverified_context_only" if fact.source.kind == "operator_input"
                else "unverified_source_context_only" if unverified_source_context
                else rule.reliability_posture),
            **({"schema_version": BINDING_SCHEMA_V2,
                "unverified_context_text": fact.payload["assertion_text"]}
                if (fact.source.kind == "operator_input"
                    and fact.source.schema_version ==
                        "sentientos.local_operator_feedback:v5"
                    and isinstance(fact.payload, Mapping)
                    and isinstance(fact.payload.get("assertion_text"), str)) else {}))
        return proof, binding

    def _issue(self, *, admission_id: str, effects: tuple[str, ...], subject_id: str,
               configuration_digest: str, provenance: str) -> Any:
        definition = RESIDENT_EPISTEMIC_STATE_MUTATION_DEFINITION
        return self.authority.issue_next(admission_id_for_sequence=lambda _sequence: admission_id,
            capability_id=RESIDENT_EPISTEMIC_STATE_MUTATION, definition_version=1,
            subsystem_kind="epistemics", principal_id=PRINCIPAL, principal_kind=PRINCIPAL,
            effects=effects, subject_id=subject_id,
            request_configuration_digest=configuration_digest, provenance=provenance,
            affirmative_preconditions=definition.approval_requirements)

    def process_verified_task_family_run(self, *, experiment_store: Any,
            run_id: str, expected_run_digest: str, rule_id: str, tick: int,
            recorded_at: str, advance_state: bool = True,
            allow_new_binding: bool = True,
            expected_cohort_id: str | None = None,
            expected_cohort_digest: str | None = None
            ) -> EpistemicDevelopmentFeedback:
        """Admit a recovered scored run through the ordinary mutation controller.

        The run owner determines the evidence relation from its frozen scores.
        A configured rule binds the exact family proposition; its generic
        relation cannot substitute for the run owner's evaluated outcome.
        """
        rules = [rule for rule in self.config.rules if rule.rule_id == rule_id]
        if (not self.config.enabled or len(rules) != 1
                or rules[0].selector != {"source_kind": "embodiment",
                    "subject_kind": "developmental_history_intervention_experiment"}):
            raise EpistemicDevelopmentError("task_family_outcome_rule_invalid")
        if type(advance_state) is not bool or type(allow_new_binding) is not bool:
            raise EpistemicDevelopmentError("task_family_processing_options_invalid")
        rule = rules[0]
        run = experiment_store.load_run(run_id)
        protocol = run.get("protocol")
        descriptor = (protocol.get("objective_task_descriptor")
            if isinstance(protocol, Mapping) else None)
        family = descriptor.get("task_family_id") if isinstance(descriptor, Mapping) else None
        proposition = self.owner.proposition(rule.proposition_id)
        if (not isinstance(family, str) or not family
                or proposition.subject != "task_family:" + family
                or proposition.predicate != "history_effect"
                or proposition.context_scope.get("task_family_id") != family
                or proposition.proposition_class != "causal_hypothesis"):
            raise EpistemicDevelopmentError("task_family_proposition_binding_invalid")
        if "active_model_identity_digest" in proposition.context_scope:
            expected_model_digest = proposition.context_scope.get(
                "active_model_identity_digest")
            model_identity = (protocol.get("active_model_identity")
                if isinstance(protocol, Mapping) else None)
            observed_model_digest = (protocol.get("active_model_identity_digest")
                if isinstance(protocol, Mapping) else None)
            if (not isinstance(expected_model_digest, str)
                    or len(expected_model_digest) != 71
                    or not expected_model_digest.startswith("sha256:")
                    or any(character not in "0123456789abcdef"
                        for character in expected_model_digest[7:])
                    or not isinstance(model_identity, Mapping) or not model_identity
                    or not isinstance(observed_model_digest, str)
                    or observed_model_digest != digest(dict(model_identity))):
                raise EpistemicDevelopmentError(
                    "task_family_model_identity_unverified")
            if expected_model_digest != observed_model_digest:
                raise EpistemicDevelopmentError(
                    "task_family_model_identity_mismatch")
        if protocol.get("schema_version") in {
                "sentientos.developmental_history_intervention_protocol:v11",
                "sentientos.developmental_history_intervention_protocol:v13"}:
            binding = experiment_store.objective_task_family_evidence_binding(
                run_id=run_id, expected_run_digest=expected_run_digest,
                proposition_id=rule.proposition_id,
                expected_cohort_id=expected_cohort_id,
                expected_cohort_digest=expected_cohort_digest)
        else:
            binding = experiment_store.objective_task_family_evidence_binding(
                run_id=run_id, expected_run_digest=expected_run_digest,
                proposition_id=rule.proposition_id)
        proof = make_epistemic_evidence_source_proof(
            source_artifact_id=binding.source_artifact_id,
            source_digest=binding.source_digest, source_schema=binding.source_schema,
            source_class=binding.source_class, recorded_at=binding.observation_time,
            adapter_id="sentientos.verified_task_family_outcome_adapter:v1",
            provenance_id=f"developmental-history-run:{run_id}:{expected_run_digest}")
        recovery = self.controller.verify_receipts()
        if recovery.get("status") == "incomplete":
            raise EpistemicDevelopmentError("epistemic_mutation_recovery_incomplete")
        existing = {item.binding_id: item for item in self.owner.bindings(rule.proposition_id)}
        evidence_receipts: tuple[str, ...] = ()
        if binding.binding_id in existing:
            if existing[binding.binding_id] != binding:
                raise EpistemicDevelopmentError("task_family_evidence_identity_collision")
        else:
            if not allow_new_binding:
                return EpistemicDevelopmentFeedback(
                    "binding_limit_reached", run_id, 1, 0, 0, 0,
                    (), (), (), ())
            operation = f"{tick}:{rule_id}:{run_id}:evidence"
            configuration = self.controller.evidence_configuration_digest(
                binding=binding, proposition_digest=rule.proposition_digest,
                operation_id=operation)
            admission = self._issue(
                admission_id=f"epistemic-E-{tick}-{binding.binding_id}",
                effects=EVIDENCE_BINDING_EFFECTS, subject_id=binding.binding_id,
                configuration_digest=configuration, provenance=proof.provenance_id)
            evidence_receipt = self.controller.append_evidence_binding(
                binding=binding, source_proof=proof, admission=admission,
                operation_id=operation, correlation_id=f"tick:{tick}:{rule_id}:{run_id}")
            evidence_receipts = (evidence_receipt.receipt_id,)
        if not advance_state:
            return EpistemicDevelopmentFeedback(
                "evidence_appended" if evidence_receipts else "already_applied",
                run_id, 1, 1, len(evidence_receipts), 0,
                evidence_receipts, (), (), ())
        feedback = self.advance_task_family_proposition(
            proposition_id=rule.proposition_id, rule_id=rule_id,
            tick=tick, recorded_at=recorded_at)
        return EpistemicDevelopmentFeedback(**{
            **asdict(feedback), "snapshot_id": run_id,
            "matched_fact_count": 1,
            "new_binding_count": len(evidence_receipts),
            "evidence_receipt_ids": evidence_receipts,
        })

    def process_verified_task_family_cohort(self, *, experiment_store: Any,
            cohort_id: str, expected_cohort_digest: str, rule_id: str,
            tick: int, recorded_at: str, advance_state: bool = True,
            allow_new_binding: bool = True,
            binding_budget_remaining: int | None = None
            ) -> EpistemicDevelopmentFeedback:
        """Admit a recovered balanced cohort through the mutation controller."""
        rules = [rule for rule in self.config.rules if rule.rule_id == rule_id]
        if (not self.config.enabled or len(rules) != 1
                or rules[0].selector != {"source_kind": "embodiment",
                    "subject_kind": "developmental_history_intervention_experiment"}):
            raise EpistemicDevelopmentError("task_family_outcome_rule_invalid")
        if (type(advance_state) is not bool or type(allow_new_binding) is not bool
                or (binding_budget_remaining is not None
                    and (type(binding_budget_remaining) is not int
                        or binding_budget_remaining < 0))):
            raise EpistemicDevelopmentError("task_family_processing_options_invalid")
        remaining_budget = (self.config.max_new_bindings_per_tick
            if binding_budget_remaining is None else binding_budget_remaining)
        rule = rules[0]
        cohort = experiment_store.load_objective_cohort_summary(cohort_id)
        if cohort.get("cohort_digest") != expected_cohort_digest:
            raise EpistemicDevelopmentError("task_family_cohort_digest_mismatch")
        run_ids = cohort.get("run_ids")
        run_digests = cohort.get("run_digests")
        if (not isinstance(run_ids, list) or len(run_ids) != 6
                or not isinstance(run_digests, list) or len(run_digests) != 6):
            raise EpistemicDevelopmentError("task_family_cohort_run_set_invalid")
        run = experiment_store.load_run(run_ids[0])
        protocol = run.get("protocol")
        descriptor = (protocol.get("objective_task_descriptor")
            if isinstance(protocol, Mapping) else None)
        family = descriptor.get("task_family_id") if isinstance(descriptor, Mapping) else None
        proposition = self.owner.proposition(rule.proposition_id)
        if (not isinstance(family, str) or not family
                or proposition.subject != "task_family:" + family
                or proposition.predicate != "history_effect"
                or proposition.context_scope.get("task_family_id") != family
                or proposition.proposition_class != "causal_hypothesis"):
            raise EpistemicDevelopmentError("task_family_proposition_binding_invalid")
        if "active_model_identity_digest" in proposition.context_scope:
            expected_model_digest = proposition.context_scope.get(
                "active_model_identity_digest")
            model_identity = protocol.get("active_model_identity")
            observed_model_digest = protocol.get("active_model_identity_digest")
            if (not isinstance(expected_model_digest, str)
                    or len(expected_model_digest) != 71
                    or not expected_model_digest.startswith("sha256:")
                    or any(character not in "0123456789abcdef"
                        for character in expected_model_digest[7:])
                    or not isinstance(model_identity, Mapping) or not model_identity
                    or not isinstance(observed_model_digest, str)
                    or observed_model_digest != digest(dict(model_identity))):
                raise EpistemicDevelopmentError(
                    "task_family_model_identity_unverified")
            if expected_model_digest != observed_model_digest:
                raise EpistemicDevelopmentError(
                    "task_family_model_identity_mismatch")
        evidence_receipts: list[str] = []
        for run_id, run_digest in zip(run_ids, run_digests):
            outcome = self.process_verified_task_family_run(
                experiment_store=experiment_store, run_id=run_id,
                expected_run_digest=run_digest, rule_id=rule_id, tick=tick,
                recorded_at=recorded_at, advance_state=False,
                allow_new_binding=(allow_new_binding and remaining_budget > 0),
                expected_cohort_id=cohort_id,
                expected_cohort_digest=expected_cohort_digest)
            if outcome.status == "binding_limit_reached":
                return EpistemicDevelopmentFeedback(
                    "binding_limit_reached", cohort_id, 1, 6,
                    len(evidence_receipts), 0, tuple(evidence_receipts),
                    (), (), ())
            evidence_receipts.extend(outcome.evidence_receipt_ids)
            remaining_budget -= outcome.new_binding_count
        if not advance_state:
            return EpistemicDevelopmentFeedback(
                "evidence_appended" if evidence_receipts else "already_applied",
                cohort_id, 1, 6, len(evidence_receipts), 0,
                tuple(evidence_receipts), (), (), ())
        feedback = self.advance_task_family_proposition(
            proposition_id=rule.proposition_id, rule_id=rule_id,
            tick=tick, recorded_at=recorded_at)
        return EpistemicDevelopmentFeedback(**{
            **asdict(feedback), "snapshot_id": cohort_id,
            "matched_fact_count": 6,
            "new_binding_count": len(evidence_receipts),
            "evidence_receipt_ids": tuple(evidence_receipts),
        })

    def advance_task_family_proposition(self, *, proposition_id: str,
            rule_id: str, tick: int, recorded_at: str
            ) -> EpistemicDevelopmentFeedback:
        """Commit one state update from all task-family evidence admitted this tick."""
        rules = [rule for rule in self.config.rules
            if rule.rule_id == rule_id and rule.proposition_id == proposition_id]
        if not self.config.enabled or len(rules) != 1:
            raise EpistemicDevelopmentError("task_family_outcome_rule_invalid")
        rule = rules[0]
        proposition = self.owner.proposition(proposition_id)
        if proposition.proposition_digest != rule.proposition_digest:
            raise EpistemicDevelopmentError("proposition_digest_mismatch")
        recovery = self.controller.verify_receipts()
        if recovery.get("status") == "incomplete":
            raise EpistemicDevelopmentError("epistemic_mutation_recovery_incomplete")
        bindings = self._effective_bindings(proposition_id)
        if len(bindings) > MAX_ACTIVE_EVIDENCE:
            raise EpistemicDevelopmentError("active_evidence_bound_exceeded")
        active_ids = tuple(sorted(item.binding_id for item in bindings))
        prior = self.owner.current_state(proposition_id)
        prior_active_ids = self.owner.active_binding_ids(proposition_id)
        all_records = self.owner.bindings(proposition_id)
        if prior is not None and set(active_ids) == set(prior_active_ids):
            return EpistemicDevelopmentFeedback(
                "already_applied", proposition_id, 1, 0, 0, 0,
                (), (), (), ())
        newly_active = set(active_ids) - set(prior_active_ids)
        if (prior is not None and newly_active
                and all(item.evidence_relation == "contextualizes"
                    for item in bindings if item.binding_id in newly_active)):
            # Context evidence is retained without refreshing an unchanged
            # epistemic stance.
            return EpistemicDevelopmentFeedback("evidence_appended",
                proposition_id, 1, len(newly_active), 0, 0, (), (), (), ())
        posture = evidence_posture(bindings,
            dependency_catalog=all_records)
        stance = {"support_only": "provisionally_supported",
            "contradiction_only": "provisionally_contradicted", "mixed": "contested",
            "all_evidence_stale": "suspended"}.get(str(posture["posture"]))
        if stance is None:
            # A scored tie is contextual evidence. It does not justify a
            # directional state update, but its admitted binding remains.
            return EpistemicDevelopmentFeedback(
                "evidence_appended" if newly_active else "already_applied",
                proposition_id, 1, len(newly_active), 0, 0,
                (), (), (), ())
        new_relations = {item.evidence_relation for item in bindings
            if item.binding_id in newly_active}
        candidate = make_epistemic_update_candidate(
            proposition_id=proposition_id,
            predecessor_state_digest=prior.state_digest if prior else None,
            proposed_stance=stance, evidence_binding_ids=active_ids,
            reason=("source_reliability_revision" if self._freshness_revision(
                rule.proposition_id, bindings, prior_active_ids, all_records)
                else "contradiction_arrival" if "contradicts" in new_relations
                else "new_evidence"),
            rationale=f"{QUALITATIVE_RULE}:{posture['posture']}; fixture scope preserved",
            uncertainty=_uncertainty_from_evidence_posture(posture),
            model_id=None, proposer_kind="deterministic_rule", proposer_id=rule_id)
        operation = f"{tick}:{rule_id}:{candidate.candidate_id}:state"
        configuration = self.controller.state_configuration_digest(
            candidate=candidate, operation_id=operation)
        admission = self._issue(
            admission_id=f"epistemic-S-{tick}-{candidate.candidate_id}",
            effects=STATE_UPDATE_EFFECTS, subject_id=candidate.candidate_id,
            configuration_digest=configuration,
            provenance=(f"task-family:{proposition_id};new-evidence-set:"
                + digest(sorted(newly_active))))
        state_receipt = self.controller.commit_update_candidate(candidate=candidate,
            admission=admission, operation_id=operation,
            correlation_id=f"tick:{tick}:{rule_id}:{proposition_id}", tick=tick,
            recorded_at=recorded_at)
        return EpistemicDevelopmentFeedback("state_advanced", proposition_id, 1,
            len(newly_active), 0, 1, (), (state_receipt.receipt_id,),
            (state_receipt.successor_state_id,), (state_receipt.generation,))

    def _prepare_calibration_review(self, *, calibration_id: str,
            expected_calibration_digest: str, rule_id: str, tick: int,
            recorded_at: str) -> _CalibrationReviewPreparation:
        rules = [rule for rule in self.config.rules if rule.rule_id == rule_id]
        if not self.config.enabled or len(rules) != 1:
            raise EpistemicDevelopmentError("calibration_review_rule_invalid")
        rule = rules[0]
        proposition = self.owner.proposition(rule.proposition_id)
        if proposition.proposition_digest != rule.proposition_digest:
            raise EpistemicDevelopmentError("proposition_digest_mismatch")
        try:
            self.owner.validate_update_timestamp(tick=tick, recorded_at=recorded_at)
        except EpistemicStateError as exc:
            raise EpistemicDevelopmentError(
                "calibration_event_chronology_invalid") from exc
        try:
            self.owner.verify()
            recovery = self.controller.verify_receipts()
        except (EpistemicStateError, ValueError) as exc:
            raise EpistemicDevelopmentError(
                "calibration_review_custody_unverified") from exc
        if recovery.get("status") != "verified":
            raise EpistemicDevelopmentError(
                "epistemic_mutation_recovery_incomplete")
        events = [item for item in self.owner.calibration_events(
            rule.proposition_id) if item.calibration_id == calibration_id]
        if len(events) != 1:
            raise EpistemicDevelopmentError(
                "calibration_event_missing_or_ambiguous")
        calibration = events[0]
        if calibration.calibration_digest != expected_calibration_digest:
            raise EpistemicDevelopmentError("calibration_event_digest_mismatch")
        forecast = self.owner.state_by_digest(calibration.forecast_state_digest)
        current = self.owner.current_state(rule.proposition_id)
        if (forecast is None or current is None
                or forecast.proposition_id != rule.proposition_id
                or forecast.generation >= current.generation):
            raise EpistemicDevelopmentError(
                "calibration_forecast_not_superseded_by_outcome_state")
        try:
            event_time = _aware_instant(calibration.resolved_at)
            update_time = _aware_instant(recorded_at)
            if event_time >= update_time:
                raise ValueError("calibration_event_not_before_update")
        except (EpistemicStateError, OverflowError, OSError, ValueError) as exc:
            raise EpistemicDevelopmentError(
                "calibration_event_chronology_invalid") from exc

        binding_by_id = {item.binding_id: item for item in
            self.owner.bindings(rule.proposition_id)}
        active_ids = self.owner.active_binding_ids(rule.proposition_id)
        if (not calibration.source_binding_ids
                or any(binding_id not in binding_by_id
                    or binding_id not in active_ids
                    for binding_id in calibration.source_binding_ids)):
            raise EpistemicDevelopmentError(
                "calibration_outcome_binding_not_active")
        outcome_bindings = {binding_id: binding_by_id[binding_id]
            for binding_id in calibration.source_binding_ids}
        consistency = _calibration_evidence_consistency(
            asdict(calibration), outcome_bindings)
        base = {"schema": "sentientos.epistemic_calibration_review_preview:v1",
            "calibration_id": calibration.calibration_id,
            "calibration_digest": calibration.calibration_digest,
            "proposition_id": rule.proposition_id,
            "proposition_digest": proposition.proposition_digest,
            "forecast_state_digest": forecast.state_digest,
            "current_state_digest": current.state_digest,
            "source_binding_ids": list(calibration.source_binding_ids),
            "source_binding_digests": [binding_by_id[item].binding_digest
                for item in calibration.source_binding_ids],
            "active_binding_ids": list(active_ids),
            "evidence_consistency": consistency,
            "receipt_recovery_status": recovery.get("status"),
            "authority": False, "truth": False,
            "runtime_admission_issued": False,
            "epistemic_state_mutation_performed": False,
            "proposed_update": None}
        if consistency != "consistent_with_bound_current_evidence":
            return _CalibrationReviewPreparation({**base,
                "status": "unresolved", "review_request": None,
                "review_request_digest": None, "proposed_stance": None,
                "evidence_posture": None}, rule, calibration, forecast,
                current, binding_by_id, active_ids, None, None, recovery)
        correlation_id = calibration_review_correlation_id(
            calibration.calibration_id, calibration.calibration_digest)
        if any(event.reason == "calibration_outcome"
                and event.correlation_id == correlation_id
                for event in self.owner.update_events(rule.proposition_id)):
            return _CalibrationReviewPreparation({**base,
                "status": "already_applied", "review_request": None,
                "review_request_digest": None, "proposed_stance": None,
                "evidence_posture": None}, rule, calibration, forecast,
                current, binding_by_id, active_ids, None, None, recovery)
        active_bindings = tuple(binding_by_id[item] for item in active_ids)
        if len(active_bindings) > MAX_ACTIVE_EVIDENCE:
            raise EpistemicDevelopmentError("active_evidence_bound_exceeded")
        posture = evidence_posture(active_bindings,
            dependency_catalog=tuple(binding_by_id.values()))
        stance = {"support_only": "provisionally_supported",
            "contradiction_only": "provisionally_contradicted",
            "mixed": "contested", "all_evidence_stale": "suspended"}.get(
                str(posture["posture"]))
        if stance is None:
            return _CalibrationReviewPreparation({**base,
                "status": "unresolved", "review_request": None,
                "review_request_digest": None, "proposed_stance": None,
                "evidence_posture": dict(posture)}, rule, calibration,
                forecast, current, binding_by_id, active_ids, posture,
                None, recovery)
        proposed_update = {
            "stance": stance,
            "evidence_binding_ids": list(active_ids),
            "reason": "calibration_outcome",
            "uncertainty": _uncertainty_from_evidence_posture(posture),
            "model_id": None,
            "proposer_kind": "deterministic_rule",
            "proposer_id": rule.rule_id,
        }
        review_request = {
            "calibration_id": calibration.calibration_id,
            "calibration_digest": calibration.calibration_digest,
            "proposition_id": rule.proposition_id,
            "proposition_digest": proposition.proposition_digest,
            "forecast_state_digest": forecast.state_digest,
            "current_state_digest": current.state_digest,
            "source_binding_ids": list(calibration.source_binding_ids),
            "source_binding_digests": [binding_by_id[item].binding_digest
                for item in calibration.source_binding_ids],
            "active_binding_ids": list(active_ids),
            "proposed_stance": stance,
            "proposed_update": proposed_update,
            "evidence_consistency": consistency,
            "update_tick": tick,
            "update_recorded_at": recorded_at,
        }
        request_digest = digest(review_request)
        return _CalibrationReviewPreparation({**base,
            "status": "reviewable", "review_request": review_request,
            "review_request_digest": request_digest,
            "proposed_stance": stance,
            "evidence_posture": dict(posture),
            "proposed_update": proposed_update}, rule, calibration,
            forecast, current, binding_by_id, active_ids, posture, stance,
            recovery)

    def preview_calibration_event_review(self, *, calibration_id: str,
            expected_calibration_digest: str, rule_id: str, tick: int,
            recorded_at: str) -> dict[str, Any]:
        """Inspect exact calibration review inputs without issuing authority or mutating state."""
        prepared = self._prepare_calibration_review(calibration_id=calibration_id,
            expected_calibration_digest=expected_calibration_digest,
            rule_id=rule_id, tick=tick, recorded_at=recorded_at)
        report = dict(prepared.report)
        report["preview_digest"] = digest(report)
        if not verify_epistemic_calibration_review_preview(report):
            raise EpistemicDevelopmentError(
                "calibration_review_preview_integrity_failed")
        return report

    def process_calibration_event(self, *, calibration_id: str,
            expected_calibration_digest: str, rule_id: str, tick: int,
            recorded_at: str) -> EpistemicDevelopmentFeedback:
        """Review one exact calibration, then separately admit its state update.

        The calibration review definition is intentionally absent from the
        canonical authority catalog pending operator registration. Production
        calls therefore fail closed until that exact capability is registered
        and supplied to both the issuer and verifier.
        """
        rules = [rule for rule in self.config.rules if rule.rule_id == rule_id]
        if not self.config.enabled or len(rules) != 1:
            raise EpistemicDevelopmentError("calibration_review_rule_invalid")
        if self.calibration_review_verifier is None:
            raise EpistemicDevelopmentError(
                "calibration_review_authority_unregistered")
        prepared = self._prepare_calibration_review(
            calibration_id=calibration_id,
            expected_calibration_digest=expected_calibration_digest,
            rule_id=rule_id, tick=tick, recorded_at=recorded_at)
        rule, calibration = prepared.rule, prepared.calibration
        forecast, current = prepared.forecast, prepared.current
        binding_by_id, active_ids = prepared.binding_by_id, prepared.active_ids
        posture, stance, recovery = (prepared.posture, prepared.stance,
            prepared.recovery)
        if prepared.report["status"] == "unresolved":
            return EpistemicDevelopmentFeedback(
                "calibration_unresolved", calibration.calibration_id,
                1, 1, 0, 0, (), (), (), (),
                recovery_status=str(recovery.get("status", "verified")))
        if prepared.report["status"] == "already_applied":
            return EpistemicDevelopmentFeedback(
                "already_applied", calibration.calibration_id, 1, 1,
                0, 0, (), (), (), (),
                recovery_status=str(recovery.get("status", "verified")))
        if (prepared.report["status"] != "reviewable"
                or posture is None or stance is None
                or current is None or forecast is None):
            raise EpistemicDevelopmentError(
                "calibration_review_preparation_invalid")
        correlation_id = calibration_review_correlation_id(
            calibration.calibration_id, calibration.calibration_digest)
        review_request = prepared.report["review_request"]
        configuration_digest = prepared.report["review_request_digest"]
        try:
            review_admission = self.authority.issue_next(
                admission_id_for_sequence=lambda sequence:
                    f"epistemic-calibration-review-{tick}-{sequence}",
                capability_id=RESIDENT_EPISTEMIC_CALIBRATION_REVIEW,
                definition_version=1, subsystem_kind="epistemics",
                principal_id=RESIDENT_EPISTEMIC_CALIBRATION_REVIEW_PRINCIPAL,
                principal_kind=RESIDENT_EPISTEMIC_CALIBRATION_REVIEW_PRINCIPAL,
                effects=CALIBRATION_REVIEW_EFFECTS,
                subject_id=calibration.calibration_id,
                request_configuration_digest=configuration_digest,
                provenance=calibration.calibration_digest,
                affirmative_preconditions=(
                    RESIDENT_EPISTEMIC_CALIBRATION_REVIEW_DEFINITION
                    .approval_requirements))
        except AdmissionError as exc:
            raise EpistemicDevelopmentError(
                "calibration_review_authority_unregistered") from exc
        admissions, revocations = self.ledger.load()
        current_sequence = max([item.issued_sequence for item in admissions]
            + [item.sequence for item in revocations], default=1)
        for effect in CALIBRATION_REVIEW_EFFECTS:
            self.calibration_review_verifier.verify(review_admission,
                current_sequence=current_sequence,
                capability_id=RESIDENT_EPISTEMIC_CALIBRATION_REVIEW,
                principal_id=RESIDENT_EPISTEMIC_CALIBRATION_REVIEW_PRINCIPAL,
                effect=effect, subject_id=calibration.calibration_id,
                request_configuration_digest=configuration_digest)

        proposed_update = prepared.report["proposed_update"]
        candidate = make_epistemic_update_candidate(
            proposition_id=rule.proposition_id,
            predecessor_state_digest=current.state_digest,
            proposed_stance=proposed_update["stance"],
            evidence_binding_ids=proposed_update["evidence_binding_ids"],
            reason=proposed_update["reason"],
            rationale=(f"Admitted calibration review {review_admission.admission_id} "
                f"{calibration.calibration_id} is consistent with its exact current "
                "outcome bindings; stance derives from the complete active evidence "
                f"posture {posture['posture']} and remains provisional."),
            uncertainty=proposed_update["uncertainty"],
            model_id=proposed_update["model_id"],
            proposer_kind=proposed_update["proposer_kind"],
            proposer_id=proposed_update["proposer_id"])
        operation = f"{tick}:{rule_id}:{calibration.calibration_id}:state"
        state_configuration = self.controller.state_configuration_digest(
            candidate=candidate, operation_id=operation)
        state_admission = self._issue(
            admission_id=f"epistemic-calibration-state-{tick}-{candidate.candidate_id}",
            effects=STATE_UPDATE_EFFECTS, subject_id=candidate.candidate_id,
            configuration_digest=state_configuration,
            provenance=correlation_id)
        receipt = self.controller.commit_update_candidate(
            candidate=candidate, admission=state_admission,
            operation_id=operation, correlation_id=correlation_id,
            tick=tick, recorded_at=recorded_at)
        return EpistemicDevelopmentFeedback(
            "state_advanced", calibration.calibration_id, 1, 1, 0, 1,
            (), (receipt.receipt_id,), (receipt.successor_state_id,),
            (receipt.generation,), recovery_status=str(
                self.controller.recovery_status.get("status", "verified")))

    def process_snapshot(self, snapshot: WorldStateSnapshot, *, tick: int,
                         recorded_at: str,
                         excluded_fact_ids: frozenset[str] = frozenset()) -> EpistemicDevelopmentFeedback:
        if not self.config.enabled:
            return EpistemicDevelopmentFeedback("disabled", snapshot.snapshot_id, len(self.config.rules), 0, 0, 0, (), (), (), ())
        validation = validate_snapshot(snapshot)
        if not validation.valid:
            raise EpistemicDevelopmentError("world_state_snapshot_invalid")
        if (not isinstance(excluded_fact_ids, frozenset)
                or any(not isinstance(item, str) or not item for item in excluded_fact_ids)):
            raise EpistemicDevelopmentError("excluded_world_state_fact_selection_invalid")
        matches: list[tuple[EpistemicDevelopmentRule, WorldStateFact]] = []
        for fact in snapshot.facts:
            if fact.fact_id in excluded_fact_ids:
                continue
            targeted = self._operator_correction_propositions(fact)
            configured_matches = [rule for rule in self.config.rules
                if self._matches(rule, fact)
                and (targeted is None or rule.proposition_id in targeted)]
            matches.extend((rule, fact) for rule in configured_matches)
            if targeted is None:
                continue
            # A verified state identity already supplies an exact proposition
            # join. Do not require a duplicate static operator_input selector
            # to retain the report as context. The synthesized rule can only
            # contextualize this unverified source; _adapt enforces that
            # posture, while all receipts still flow through ordinary
            # mutation admissions below.
            matched_propositions = {rule.proposition_id for rule in configured_matches}
            for proposition_id in sorted(targeted - matched_propositions):
                proposition = self.owner.proposition(proposition_id)
                if proposition.namespace not in self.config.allowed_namespaces:
                    continue
                rule_identity = hashlib.sha256(
                    f"{fact.fact_id}:{proposition_id}".encode("utf-8")).hexdigest()[:24]
                matches.append((EpistemicDevelopmentRule(
                    rule_id=f"operator-correction-citation:{rule_identity}",
                    proposition_id=proposition_id,
                    proposition_digest=proposition.proposition_digest,
                    selector={"source_kind": "operator_input",
                        "source_id": fact.source.source_id},
                    evidence_relation="supports",
                    dependency_kind="unknown_dependency",
                    reliability_posture="operator_assertion_unverified_context_only"),
                    fact))
        matches.sort(key=lambda pair: (pair[0].rule_id, pair[1].fact_id))
        recovery = self.controller.verify_receipts()
        if recovery.get("status") == "incomplete":
            return EpistemicDevelopmentFeedback("degraded", snapshot.snapshot_id,
                len(self.config.rules), len(matches), 0, 0, (), (), (), (),
                recovery_status="incomplete",
                pending_evidence_intent_count=int(recovery.get("pending_evidence_intent_count", 0)),
                pending_state_intent_count=int(recovery.get("pending_state_intent_count", 0)),
                pending_transaction_count=int(recovery.get("pending_transaction_count", 0)),
                recovered_receipt_count=int(recovery.get("recovered_receipt_count", 0)))
        # Resolve durable identities before applying the per-tick admission
        # bound. Otherwise already admitted, lexically early observations can
        # occupy every slot on every snapshot and starve later evidence.
        existing_by_proposition = {}
        for proposition_id in {rule.proposition_id for rule, _fact in matches}:
            existing_by_proposition[proposition_id] = {
                item.binding_id: item
                for item in self.owner.bindings(proposition_id)
            }
        touched: set[str] = {rule.proposition_id for rule, _fact in matches}
        candidates: dict[str, tuple[EpistemicDevelopmentRule, WorldStateFact,
                                   Any, EvidenceBinding]] = {}
        for rule, fact in matches:
            proof, binding = self._adapt(snapshot, fact, rule)
            existing = existing_by_proposition[rule.proposition_id].get(binding.binding_id)
            if existing is not None:
                if existing != binding:
                    raise EpistemicDevelopmentError("evidence_identity_collision")
                continue
            prior_candidate = candidates.get(binding.binding_id)
            prepared_candidate = (rule, fact, proof, binding)
            if prior_candidate is not None and prior_candidate[3] != binding:
                raise EpistemicDevelopmentError("evidence_identity_collision")
            candidates.setdefault(binding.binding_id, prepared_candidate)
        ordered_candidates = sorted(candidates.values(), key=lambda item: (
            item[0].rule_id, item[1].fact_id, item[3].binding_id))
        bounded = ordered_candidates[:self.config.max_new_bindings_per_tick]
        omitted_binding_ids = tuple(sorted(
            item[3].binding_id for item in ordered_candidates[
                self.config.max_new_bindings_per_tick:]))
        evidence_receipts: list[str] = []; new_count = 0
        for rule, fact, proof, binding in bounded:
            operation = f"{tick}:{rule.rule_id}:evidence"
            configuration = self.controller.evidence_configuration_digest(binding=binding,
                proposition_digest=rule.proposition_digest, operation_id=operation)
            admission = self._issue(admission_id=f"epistemic-E-{tick}-{new_count}-{binding.binding_id}",
                effects=EVIDENCE_BINDING_EFFECTS, subject_id=binding.binding_id,
                configuration_digest=configuration, provenance=proof.provenance_id)
            evidence_receipt = self.controller.append_evidence_binding(binding=binding, source_proof=proof,
                admission=admission, operation_id=operation, correlation_id=f"tick:{tick}:{rule.rule_id}")
            evidence_receipts.append(evidence_receipt.receipt_id); new_count += 1
        state_candidates: list[tuple[str, tuple[EvidenceBinding, ...], Any,
            tuple[str, ...], set[str], Mapping[str, Any], str]] = []
        for proposition_id in sorted(touched):
            bindings = self._effective_bindings(proposition_id)
            if len(bindings) > MAX_ACTIVE_EVIDENCE:
                raise EpistemicDevelopmentError("active_evidence_bound_exceeded")
            active_ids = tuple(sorted(item.binding_id for item in bindings))
            prior = self.owner.current_state(proposition_id)
            prior_active_ids = set(self.owner.active_binding_ids(proposition_id))
            if prior and set(active_ids) == prior_active_ids:
                continue
            newly_active_ids = set(active_ids) - prior_active_ids
            newly_active_relations = {item.evidence_relation for item in bindings
                if item.binding_id in newly_active_ids}
            if (prior is not None and newly_active_ids
                    and newly_active_relations == {"contextualizes"}):
                # Context can accompany a proposition without becoming a
                # state-generation trigger. Keep its evidence receipt, but do
                # not rewrite an unchanged epistemic posture because context
                # was appended.
                continue
            all_records = self.owner.bindings(proposition_id)
            posture = evidence_posture(bindings,
                dependency_catalog=all_records)
            posture_name = posture["posture"]
            stance = {"support_only": "provisionally_supported", "contradiction_only": "provisionally_contradicted",
                "mixed": "contested", "all_evidence_stale": "suspended"}.get(str(posture_name))
            if stance is None: continue
            state_candidates.append((proposition_id, bindings, prior, active_ids,
                prior_active_ids, posture, stance))
        # Generations are durable per-proposition service counts. Scheduling
        # the least-advanced pending state first prevents a repeatedly refreshed
        # proposition from monopolizing the bound, even when daemon events share
        # a second-level tick or history is reconstructed after restart.
        state_candidates.sort(key=lambda item: (
            item[2].generation if item[2] is not None else -1, item[0]))
        bounded_state_candidates = state_candidates[
            :self.config.max_updated_propositions_per_tick]
        omitted_proposition_ids = tuple(sorted(item[0] for item in
            state_candidates[self.config.max_updated_propositions_per_tick:]))
        state_receipts: list[str] = []; states: list[str] = []; generations: list[int] = []
        for (proposition_id, bindings, prior, active_ids, prior_active_ids,
                posture, stance) in bounded_state_candidates:
            new_relations = {item.evidence_relation for item in bindings
                if not prior or item.binding_id not in prior_active_ids}
            reason = ("source_reliability_revision" if self._freshness_revision(
                proposition_id, bindings, tuple(prior_active_ids),
                all_records) else
                "contradiction_arrival" if "contradicts" in new_relations else "new_evidence")
            rules = sorted(rule.rule_id for rule in self.config.rules if rule.proposition_id == proposition_id)
            candidate = make_epistemic_update_candidate(proposition_id=proposition_id,
                predecessor_state_digest=prior.state_digest if prior else None, proposed_stance=stance,
                evidence_binding_ids=active_ids, reason=reason,
                rationale=f"{QUALITATIVE_RULE}:{posture['posture']}; dependency posture preserved",
                uncertainty=_uncertainty_from_evidence_posture(posture),
                model_id=None, proposer_kind="deterministic_rule", proposer_id="+".join(rules))
            operation = f"{tick}:{proposition_id}:state"
            configuration = self.controller.state_configuration_digest(candidate=candidate, operation_id=operation)
            admission = self._issue(admission_id=f"epistemic-S-{tick}-{candidate.candidate_id}",
                effects=STATE_UPDATE_EFFECTS, subject_id=candidate.candidate_id,
                configuration_digest=configuration,
                provenance=f"tick:{tick};snapshot:{snapshot.snapshot_id};rules:{'+'.join(rules)}")
            state_receipt = self.controller.commit_update_candidate(candidate=candidate, admission=admission,
                operation_id=operation, correlation_id=f"tick:{tick}:epistemic-development",
                tick=tick, recorded_at=recorded_at)
            state_receipts.append(state_receipt.receipt_id); states.append(state_receipt.successor_state_id); generations.append(state_receipt.generation)
        partial = bool(omitted_binding_ids or omitted_proposition_ids)
        status = "bounded_partial" if partial else "state_advanced" if state_receipts else "evidence_appended" if evidence_receipts else "no_matching_evidence"
        recovery = self.controller.recovery_status
        return EpistemicDevelopmentFeedback(status, snapshot.snapshot_id, len(self.config.rules), len(matches),
            new_count, len(state_receipts), tuple(evidence_receipts), tuple(state_receipts), tuple(states), tuple(generations),
            recovery_status=str(recovery.get("status", "unknown")),
            pending_evidence_intent_count=int(recovery.get("pending_evidence_intent_count", 0)),
            pending_state_intent_count=int(recovery.get("pending_state_intent_count", 0)),
            pending_transaction_count=int(recovery.get("pending_transaction_count", 0)),
            recovered_receipt_count=int(recovery.get("recovered_receipt_count", 0)),
            omitted_binding_ids=omitted_binding_ids,
            omitted_proposition_ids=omitted_proposition_ids)


__all__ = ["ResidentEpistemicDevelopmentRuntime", "EpistemicDevelopmentConfig",
    "EpistemicDevelopmentRule", "EpistemicDevelopmentFeedback", "EpistemicDevelopmentError",
    "load_epistemic_development_config", "CONFIG_ENV"]
