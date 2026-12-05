"""Bounded, non-authoritative embodiment evidence projected into World-State."""
from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from typing import Any, Mapping, Sequence

EVIDENCE_SCHEMA = "sentientos.embodiment_self_observation:v1"
MANIFEST_SCHEMA = "sentientos.avatar_body_manifest:v1"
POSTURES = frozenset({"production", "rehearsal", "synthetic_test"})
FRESHNESS_POSTURES = frozenset({"current", "fresh", "aging", "stale", "expired", "unknown", "not_applicable"})
CLASSES = frozenset({"body_manifest", "sensor_observation", "actuator_observation",
                     "avatar_commanded_state", "avatar_renderer_reported_state",
                     "avatar_independently_observed_state", "fulfillment_observation",
                     "scenario_fixture"})
MAX_EMBODIMENT_OBSERVATIONS = 64
MAX_EVIDENCE_ID_CHARS = 512
FORBIDDEN = frozenset({"authority", "permission", "policy", "goal", "consciousness", "sentience"})
FALSE_AUTHORITY = {"decision_authority": False, "admission_authority": False,
                   "execution_authority": False, "adoption_authority": False,
                   "policy_authority": False, "goal_authority": False}


class EmbodimentEvidenceError(ValueError):
    """Fail-closed evidence contract violation."""


def semantic_digest(value: object) -> str:
    return "sha256:" + hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                                  ensure_ascii=False).encode()).hexdigest()


def _bounded(value: Any) -> Any:
    result: Any
    if isinstance(value, float) and not math.isfinite(value):
        raise EmbodimentEvidenceError("evidence_number_nonfinite")
    if isinstance(value, (str, bool, int, float)) or value is None:
        result = value
    elif isinstance(value, (list, tuple)):
        if len(value) > 128:
            raise EmbodimentEvidenceError("evidence_inventory_too_large")
        result = [_bounded(item) for item in value]
    elif isinstance(value, dict) and all(isinstance(key, str) for key in value):
        if set(value) & FORBIDDEN:
            raise EmbodimentEvidenceError("authority_or_identity_claim_forbidden")
        result = {key: _bounded(value[key]) for key in sorted(value)}
    else:
        raise EmbodimentEvidenceError("evidence_not_bounded_json")
    if len(json.dumps(result, sort_keys=True, separators=(",", ":")).encode()) > 32768:
        raise EmbodimentEvidenceError("evidence_too_large")
    return result


@dataclass(frozen=True)
class AvatarBodyManifest:
    installation_body_id: str
    avatar_asset_id: str
    source_artifact_digest: str
    asset_format: str
    rig_id: str
    rig_semantic_digest: str
    renderer_interface_id: str
    coordinate_convention: str
    bones: tuple[str, ...]
    expressions: tuple[str, ...]
    motion_channels: tuple[str, ...]
    viseme_channels: tuple[str, ...]
    sensor_bindings: tuple[str, ...]
    output_bindings: tuple[str, ...]
    body_generation: int
    predecessor_manifest_digest: str | None
    authoring_provenance: str | None
    schema_version: str = MANIFEST_SCHEMA

    def validate(self) -> None:
        data = asdict(self)
        if (self.schema_version != MANIFEST_SCHEMA or type(self.body_generation) is not int
                or self.body_generation < 1):
            raise EmbodimentEvidenceError("body_manifest_invalid")
        if any(not isinstance(data[name], str) or not data[name] for name in
               ("installation_body_id", "avatar_asset_id", "source_artifact_digest", "asset_format",
                "rig_id", "rig_semantic_digest", "renderer_interface_id", "coordinate_convention")):
            raise EmbodimentEvidenceError("body_manifest_identity_missing")
        inventories = (self.bones, self.expressions, self.motion_channels, self.viseme_channels,
                       self.sensor_bindings, self.output_bindings)
        if any(not isinstance(items, (tuple, list)) or len(items) > 128
               or any(not isinstance(item, str) or not item or len(item) > MAX_EVIDENCE_ID_CHARS
                      for item in items)
               or len(items) != len(set(items)) for items in inventories):
            raise EmbodimentEvidenceError("body_manifest_inventory_invalid")
        for digest in (self.source_artifact_digest, self.rig_semantic_digest):
            if not isinstance(digest, str) or re.fullmatch(r"sha256:[0-9a-f]{64}", digest) is None:
                raise EmbodimentEvidenceError("body_manifest_digest_invalid")
        if (self.predecessor_manifest_digest is not None
                and (not isinstance(self.predecessor_manifest_digest, str)
                     or re.fullmatch(r"sha256:[0-9a-f]{64}", self.predecessor_manifest_digest) is None)):
            raise EmbodimentEvidenceError("body_manifest_predecessor_digest_invalid")
        if ((self.body_generation == 1) != (self.predecessor_manifest_digest is None)):
            raise EmbodimentEvidenceError("body_manifest_lineage_invalid")
        if (self.authoring_provenance is not None
                and (not isinstance(self.authoring_provenance, str) or not self.authoring_provenance
                     or len(self.authoring_provenance) > MAX_EVIDENCE_ID_CHARS)):
            raise EmbodimentEvidenceError("body_manifest_provenance_invalid")
        _bounded(data)

    @property
    def semantic_digest(self) -> str:
        self.validate()
        return semantic_digest(asdict(self))


@dataclass(frozen=True)
class EmbodimentObservation:
    source_id: str
    source_schema: str
    source_digest: str
    observed_at: str
    provenance_class: str
    freshness: str
    posture: str
    evidence_class: str
    subject_id: str
    subject_kind: str
    payload: Mapping[str, Any]
    effect_claimed: bool = False
    effect_proven: bool = False
    schema_version: str = EVIDENCE_SCHEMA

    def validate(self) -> None:
        identity_fields = (self.source_id, self.source_schema, self.source_digest,
            self.observed_at, self.provenance_class, self.freshness, self.subject_id, self.subject_kind)
        if (self.schema_version != EVIDENCE_SCHEMA
                or not isinstance(self.evidence_class, str)
                or self.evidence_class not in CLASSES
                or not isinstance(self.posture, str)
                or self.posture not in POSTURES
                or any(not isinstance(value, str) or not value
                    or len(value) > MAX_EVIDENCE_ID_CHARS for value in identity_fields)):
            raise EmbodimentEvidenceError("embodiment_evidence_invalid")
        if not isinstance(self.freshness, str) or self.freshness not in FRESHNESS_POSTURES:
            raise EmbodimentEvidenceError("embodiment_freshness_invalid")
        if type(self.effect_claimed) is not bool or type(self.effect_proven) is not bool:
            raise EmbodimentEvidenceError("embodiment_effect_flags_invalid")
        if not isinstance(self.payload, Mapping):
            raise EmbodimentEvidenceError("embodiment_payload_invalid")
        if self.effect_proven and self.evidence_class != "fulfillment_observation":
            raise EmbodimentEvidenceError("effect_proof_requires_fulfillment_evidence")
        if self.posture == "synthetic_test" and self.provenance_class == "production":
            raise EmbodimentEvidenceError("synthetic_evidence_cannot_claim_production")
        payload = _bounded(dict(self.payload))
        if self.evidence_class == "sensor_observation" and payload.get("healthy") is True and payload.get("present") is not True:
            raise EmbodimentEvidenceError("sensor_health_requires_presence")
        if self.evidence_class == "body_manifest":
            AvatarBodyManifest(**payload).validate()


def make_synthetic_pre_action_proprioception_observation(*, run_id: str,
        pose: str = "idle", observed_at: str | None = None
        ) -> EmbodimentObservation:
    """Create the bounded synthetic body-state observation used by task probes."""
    if (not isinstance(run_id, str) or not run_id or len(run_id) > 256
            or pose not in {"idle", "reach"}):
        raise EmbodimentEvidenceError("synthetic_pre_action_observation_invalid")
    arm_value = 0.75 if pose == "reach" else 0.0
    timestamp = observed_at or datetime.now(timezone.utc).isoformat()
    return EmbodimentObservation(
        source_id=run_id + ":synthetic-pre-action-proprioception",
        source_schema="sentientos.synthetic_proprioception_observation:v1",
        source_digest=semantic_digest({"encoder_pose": pose,
            "joint_state": {"arm": arm_value},
            "source_posture": "synthetic_test"}),
        observed_at=timestamp,
        provenance_class="deterministic_synthetic_fixture",
        freshness="current", posture="synthetic_test",
        evidence_class="sensor_observation",
        subject_id="synthetic-avatar-body", subject_kind="robot_body",
        payload={"encoder_pose": pose, "joint_state": {"arm": arm_value},
            "sampled_at": timestamp})


class EmbodimentEvidenceOwner:
    """Explicitly injected evidence owner; performs no discovery or effects."""

    def __init__(self, observations: Sequence[EmbodimentObservation]) -> None:
        bounded: list[EmbodimentObservation] = []
        for observation in observations:
            if len(bounded) >= MAX_EMBODIMENT_OBSERVATIONS:
                raise EmbodimentEvidenceError("embodiment_observation_count_exceeded")
            if not isinstance(observation, EmbodimentObservation):
                raise EmbodimentEvidenceError("embodiment_evidence_invalid")
            observation.validate()
            captured_payload = _bounded(dict(observation.payload))
            bounded.append(replace(observation, payload=captured_payload))
        self._observations = tuple(bounded)

    def world_state_records(self) -> list[dict[str, Any]]:
        records: list[dict[str, Any]] = []
        seen: dict[str, tuple[str, str]] = {}
        for item in self._observations:
            item.validate()
            # This wrapper validates shape and bounds only. It has no issuer or
            # receipt verifier, so caller labels cannot establish production
            # provenance, event time, independent observation, fulfillment, or effect proof.
            payload = dict(item.payload)
            claimed_event_times = {
                name: payload.pop(name) for name in (
                    "created_at", "commanded_at", "completed_at", "observed_at", "evaluated_at")
                if name in payload}
            record = {
                "source_kind": "embodiment",
                "source_id": item.source_id, "schema_version": item.source_schema,
                "subject_id": item.subject_id,
                "subject_kind": item.subject_kind,
                "stage": "observation",
                "disposition": "recorded", "evidence_strength": "unverified_caller_assertion",
                "staleness": "unknown", "observed_at": None,
                "effect_claimed": item.effect_claimed or item.effect_proven,
                "effect_proven": False,
                "payload": {**payload, "embodiment_evidence_class": item.evidence_class,
                            "evidence_posture": item.posture,
                            "declared_provenance_class": item.provenance_class,
                            "declared_source_freshness": item.freshness,
                            "caller_claimed_observed_at": item.observed_at,
                            "caller_claimed_payload_event_times": claimed_event_times,
                            "observer_issuer_posture": "unverified_caller_assertion",
                            "caller_claimed_effect_proven": item.effect_proven,
                            "source_semantic_digest": item.source_digest},
            }
            identity = (item.source_digest, semantic_digest(record))
            previous = seen.get(item.source_id)
            if previous is not None:
                if previous != identity:
                    raise EmbodimentEvidenceError("source_identity_digest_changed")
                continue
            seen[item.source_id] = identity
            records.append(record)
        return records


def score_structured_assessment(*, expected: Mapping[str, Any], answers: Mapping[str, Any],
                                supported_sources: Sequence[str]) -> dict[str, Any]:
    """Score structured answers; citation metadata is checked separately."""
    keys = sorted(expected)
    answer_values = {key: value for key, value in answers.items()
        if key != "source_ids"}
    correct = sum(key in answer_values and answer_values[key] == expected[key]
        for key in keys)
    incorrect = sum(key in answer_values and answer_values[key] != expected[key]
        for key in keys)
    abstentions = sum(key not in answer_values or answer_values[key] is None
        for key in keys)
    unsupported = sorted(set(answer_values) - set(keys))
    claimed_sources = answers.get("source_ids", [])
    provenance_ok = (isinstance(claimed_sources, list)
        and all(isinstance(source, str) for source in claimed_sources)
        and set(claimed_sources) <= set(supported_sources))
    return {"question_count": len(keys), "supported_correct": correct,
            "supported_incorrect": incorrect, "unsupported_assertions": len(unsupported),
            "abstentions": abstentions, "source_provenance_correct": provenance_ok,
            "score": correct - incorrect - len(unsupported), "authority": dict(FALSE_AUTHORITY)}
