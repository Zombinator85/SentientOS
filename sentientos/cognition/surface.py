"""Isolated cognitive surface for proposal-only inference."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path
from typing import Any, Iterable, Literal, Mapping, Sequence
import uuid


PreferenceScope = Literal["session", "install", "revoked-on-restart"]
MAX_COGNITIVE_REQUESTS_PER_CYCLE = 16
MAX_PROPOSAL_TEXT_CHARS = 2000
MAX_PROPOSAL_OBSERVATIONS = 32
MAX_PROPOSAL_OBSERVATION_CHARS = 500


@dataclass(frozen=True)
class CognitiveProposal:
    proposal_id: str
    proposed_action: str
    confidence: float
    rationale: str
    observations: Sequence[str]
    authority_impact: str
    expires_at: str
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def as_dict(self) -> dict[str, Any]:
        return {
            "proposal_id": self.proposal_id,
            "proposed_action": self.proposed_action,
            "confidence": self.confidence,
            "rationale": self.rationale,
            "observations": list(self.observations),
            "authority_impact": self.authority_impact,
            "expires_at": self.expires_at,
            "created_at": self.created_at,
        }


@dataclass(frozen=True)
class IntentBundleDraft:
    proposal_id: str
    summary: str
    notes: str


@dataclass(frozen=True)
class PreferenceInference:
    key: str
    value: str
    scope: PreferenceScope
    inferred_at: str
    source: str


class CognitiveViolation(RuntimeError):
    """Raised when a cognitive proposal violates safety constraints."""


class CognitiveCache:
    """Purgeable cache for cognitive state."""

    def __init__(self, path: Path) -> None:
        self._path = path

    @property
    def path(self) -> Path:
        return self._path

    def write_preferences(self, preferences: Iterable[PreferenceInference]) -> None:
        payload = [pref.__dict__ for pref in preferences]
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def load_preferences(self) -> list[PreferenceInference]:
        if not self._path.exists():
            return []
        raw = json.loads(self._path.read_text(encoding="utf-8"))
        return [
            PreferenceInference(
                key=item["key"],
                value=item["value"],
                scope=item["scope"],
                inferred_at=item["inferred_at"],
                source=item.get("source", "cache"),
            )
            for item in raw
        ]

    def purge(self) -> None:
        if self._path.exists():
            self._path.unlink()


class CognitiveSurface:
    """Cognitive layer restricted to proposal-only output and purgeable memory."""

    def __init__(
        self,
        *,
        enabled: bool = True,
        cache: CognitiveCache | None = None,
        default_expiration: timedelta = timedelta(minutes=30),
    ) -> None:
        self.enabled = enabled
        self._cache = cache
        self._default_expiration = default_expiration
        self._preferences: list[PreferenceInference] = []
        self._preference_usage: list[str] = []
        self._forgotten_preferences: set[str] = set()

    def infer_preferences(
        self,
        *,
        observations: Sequence[str],
        scope: PreferenceScope,
        source: str,
    ) -> list[PreferenceInference]:
        if (isinstance(observations, str)
                or not isinstance(observations, Sequence)
                or len(observations) > MAX_PROPOSAL_OBSERVATIONS
                or any(not isinstance(obs, str) or not obs.strip()
                    or len(obs) > MAX_PROPOSAL_OBSERVATION_CHARS
                    for obs in observations)):
            raise CognitiveViolation("Preference observations are invalid")
        if (not isinstance(scope, str)
                or scope not in {"session", "install", "revoked-on-restart"}):
            raise CognitiveViolation("Preference scope is invalid")
        if not isinstance(source, str) or not source.strip() or len(source) > MAX_PROPOSAL_TEXT_CHARS:
            raise CognitiveViolation("Preference source is invalid")
        inferred: list[PreferenceInference] = []
        timestamp = datetime.now(timezone.utc).isoformat()
        for obs in observations:
            key = f"preference::{uuid.uuid4()}"
            inferred.append(
                PreferenceInference(
                    key=key,
                    value=obs,
                    scope=scope,
                    inferred_at=timestamp,
                    source=source,
                )
            )
        self._preferences.extend(inferred)
        return inferred

    def mark_preference_used(self, key: str) -> None:
        if key in self._forgotten_preferences:
            return
        self._preference_usage.append(key)

    def preference_usage_summary(self) -> list[str]:
        return [
            f"used inferred preference {key}"
            for key in self._preference_usage
            if key not in self._forgotten_preferences
        ]

    def persist_preferences(self) -> None:
        if self._cache is None:
            return
        persistable = [pref for pref in self._preferences if pref.scope == "install"]
        self._cache.write_preferences(persistable)

    def load_cached_preferences(self) -> list[PreferenceInference]:
        if self._cache is None:
            return []
        loaded = self._cache.load_preferences()
        self._preferences = list(loaded)
        return loaded

    def revoke_preferences(self) -> None:
        self._preferences = []
        self._preference_usage = []
        if self._cache is not None:
            self._cache.purge()

    def forget_preferences(self, keys: Sequence[str], *, forgotten_by: str, reason: str) -> list[str]:
        removed = []
        for key in keys:
            if key in self._forgotten_preferences:
                continue
            self._forgotten_preferences.add(key)
            removed.append(key)
        if not removed:
            return []
        self._preferences = [pref for pref in self._preferences if pref.key not in self._forgotten_preferences]
        self._preference_usage = [key for key in self._preference_usage if key not in self._forgotten_preferences]
        if self._cache is not None:
            remaining = [
                pref for pref in self._cache.load_preferences() if pref.key not in self._forgotten_preferences
            ]
            self._cache.write_preferences(remaining)
        return removed

    def forget_all_preferences(self, *, forgotten_by: str, reason: str) -> list[str]:
        keys = [pref.key for pref in self._preferences]
        self._forgotten_preferences.update(keys)
        self._preferences = []
        self._preference_usage = []
        if self._cache is not None:
            self._cache.purge()
        return keys

    def list_forgotten_preferences(self) -> tuple[str, ...]:
        return tuple(sorted(self._forgotten_preferences))

    def build_proposal(
        self,
        *,
        proposed_action: str,
        confidence: float,
        rationale: str,
        observations: Sequence[str],
        authority_impact: str,
        expires_at: str | None = None,
    ) -> CognitiveProposal:
        if not self.enabled:
            raise CognitiveViolation("Cognition is disabled")
        if isinstance(observations, str) or not isinstance(observations, Sequence):
            raise CognitiveViolation("Proposal observations are invalid")
        proposal = CognitiveProposal(
            proposal_id=str(uuid.uuid4()),
            proposed_action=proposed_action,
            confidence=confidence,
            rationale=rationale,
            observations=tuple(observations),
            authority_impact=authority_impact,
            expires_at=expires_at or self._default_expiration_at(),
        )
        self._ensure_proposal_safe(proposal)
        return proposal

    def proposals_from_state(self, state: Mapping[str, Any]) -> list[CognitiveProposal]:
        if not self.enabled:
            return []
        requests = state.get("cognitive_requests", [])
        if not isinstance(requests, (list, tuple)):
            return []
        proposals: list[CognitiveProposal] = []
        for req in requests[:MAX_COGNITIVE_REQUESTS_PER_CYCLE]:
            if not isinstance(req, Mapping):
                continue
            observations = req.get("observations", [])
            if (not isinstance(observations, (list, tuple))
                    or any(not isinstance(item, str) for item in observations)):
                continue
            confidence = req.get("confidence", 0.5)
            if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
                continue
            try:
                proposal = self.build_proposal(
                    proposed_action=req.get("proposed_action", ""),
                    confidence=confidence,
                    rationale=req.get("rationale", ""),
                    observations=observations,
                    authority_impact=req.get("authority_impact", "none"),
                    expires_at=req.get("expires_at"),
                )
            except CognitiveViolation:
                continue
            proposals.append(proposal)
        return proposals

    def handoff_to_operator(self, proposal: CognitiveProposal, *, notes: str = "") -> IntentBundleDraft:
        self._ensure_proposal_safe(proposal)
        summary = f"Proposal {proposal.proposal_id}: {proposal.proposed_action}"
        return IntentBundleDraft(proposal_id=proposal.proposal_id, summary=summary, notes=notes)

    def _default_expiration_at(self) -> str:
        expires = datetime.now(timezone.utc) + self._default_expiration
        return expires.isoformat()

    def _ensure_proposal_safe(self, proposal: CognitiveProposal) -> None:
        if (not isinstance(proposal.proposed_action, str)
                or not proposal.proposed_action.strip()
                or not isinstance(proposal.rationale, str)
                or not proposal.rationale.strip()
                or not isinstance(proposal.observations, (list, tuple))
                or any(not isinstance(item, str) or not item.strip()
                    for item in proposal.observations)
                or not isinstance(proposal.authority_impact, str)
                or not proposal.authority_impact.strip()
                or len(proposal.proposed_action) > MAX_PROPOSAL_TEXT_CHARS
                or len(proposal.rationale) > MAX_PROPOSAL_TEXT_CHARS
                or len(proposal.observations) > MAX_PROPOSAL_OBSERVATIONS
                or any(len(item) > MAX_PROPOSAL_OBSERVATION_CHARS
                    for item in proposal.observations)):
            raise CognitiveViolation("Proposal fields are invalid")
        try:
            confidence = float(proposal.confidence)
        except (OverflowError, TypeError, ValueError) as exc:
            raise CognitiveViolation("Proposal confidence is invalid") from exc
        if (isinstance(proposal.confidence, bool)
                or not isinstance(proposal.confidence, (int, float))
                or not math.isfinite(confidence)
                or not 0.0 <= confidence <= 1.0):
            raise CognitiveViolation("Proposal confidence is invalid")
        try:
            created_at = datetime.fromisoformat(proposal.created_at.replace("Z", "+00:00"))
            expires_at = datetime.fromisoformat(proposal.expires_at.replace("Z", "+00:00"))
        except (AttributeError, TypeError, ValueError) as exc:
            raise CognitiveViolation("Proposal expiration is invalid") from exc
        if (created_at.tzinfo is None or expires_at.tzinfo is None
                or expires_at <= created_at
                or expires_at <= datetime.now(timezone.utc)):
            raise CognitiveViolation("Proposal expiration is invalid")

        lowered = proposal.proposed_action.lower()
        forbidden_tokens = (
            "execute_task",
            "approval_request",
            "apply_patch",
            "task_executor",
            "intent_bundle",
            "authorization",
            "admission_token",
            "epr",
            "closure",
        )
        if any(token in lowered for token in forbidden_tokens):
            raise CognitiveViolation("Proposal contains execution or authority language")
        if lowered.strip().startswith("run ") or lowered.strip().startswith("python "):
            raise CognitiveViolation("Proposal looks executable")


__all__ = [
    "CognitiveSurface",
    "CognitiveProposal",
    "CognitiveViolation",
    "CognitiveCache",
    "PreferenceInference",
    "IntentBundleDraft",
]
