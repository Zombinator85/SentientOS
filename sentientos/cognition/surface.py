"""Isolated cognitive surface for proposal-only inference."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import json
import math
import os
from pathlib import Path
import tempfile
from typing import Any, Iterable, Literal, Mapping, Sequence
import uuid


PreferenceScope = Literal["session", "install", "revoked-on-restart"]
MAX_COGNITIVE_REQUESTS_PER_CYCLE = 16
MAX_PROPOSAL_TEXT_CHARS = 2000
MAX_PROPOSAL_OBSERVATIONS = 32
MAX_PROPOSAL_OBSERVATION_CHARS = 500
MAX_TIMESTAMP_TEXT_CHARS = 64
MAX_COGNITIVE_CACHE_BYTES = 1_048_576
MAX_CACHED_PREFERENCES = 4096


def _strict_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise CognitiveViolation("Preference cache contains duplicate keys")
        result[key] = value
    return result


def _reject_json_constant(value: str) -> None:
    raise CognitiveViolation(f"Preference cache contains invalid number: {value}")


def _strict_json_float(value: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise CognitiveViolation("Preference cache contains non-finite number")
    return number


def _validate_cached_preference(preference: PreferenceInference) -> None:
    if (not isinstance(preference.key, str) or not preference.key.strip()
            or len(preference.key) > 128
            or not isinstance(preference.value, str) or not preference.value.strip()
            or len(preference.value) > MAX_PROPOSAL_OBSERVATION_CHARS
            or not isinstance(preference.scope, str)
            or preference.scope != "install"
            or not isinstance(preference.inferred_at, str)
            or len(preference.inferred_at) > MAX_TIMESTAMP_TEXT_CHARS
            or not isinstance(preference.source, str) or not preference.source.strip()
            or len(preference.source) > MAX_PROPOSAL_TEXT_CHARS):
        raise CognitiveViolation("Preference cache entry is invalid")
    try:
        timestamp = datetime.fromisoformat(preference.inferred_at.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError) as exc:
        raise CognitiveViolation("Preference cache timestamp is invalid") from exc
    if timestamp.tzinfo is None:
        raise CognitiveViolation("Preference cache timestamp is invalid")


def _cached_preference_payload(preference: PreferenceInference) -> dict[str, str]:
    """Project only fields accepted by the strict preference-cache reader."""
    return {
        "key": preference.key,
        "value": preference.value,
        "scope": preference.scope,
        "inferred_at": preference.inferred_at,
        "source": preference.source,
    }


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
        payload: list[dict[str, str]] = []
        seen_keys: set[str] = set()
        # The final pretty-printed JSON contains "[]\n" plus, for each
        # nested object, its two-space indentation and the list separators.
        encoded_size = len(b"[]\n")
        for preference in preferences:
            if len(payload) >= MAX_CACHED_PREFERENCES:
                raise CognitiveViolation("Preference cache entry limit exceeded")
            if not isinstance(preference, PreferenceInference):
                raise CognitiveViolation("Preference cache entry is invalid")
            _validate_cached_preference(preference)
            if preference.key in seen_keys:
                raise CognitiveViolation("Preference cache contains duplicate entries")
            seen_keys.add(preference.key)
            row = _cached_preference_payload(preference)
            serialized = json.dumps(row, ensure_ascii=False,
                indent=2, allow_nan=False)
            encoded_size += 2 + len(serialized.encode("utf-8"))
            encoded_size += 2 * (serialized.count("\n") + 1)
            if encoded_size > MAX_COGNITIVE_CACHE_BYTES:
                raise CognitiveViolation("Preference cache size limit exceeded")
            payload.append(row)
        encoded = (json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
        if len(encoded) > MAX_COGNITIVE_CACHE_BYTES:
            raise CognitiveViolation("Preference cache size limit exceeded")
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                    mode="wb", dir=self._path.parent,
                    prefix=f".{self._path.name}.", suffix=".tmp", delete=False) as stream:
                temporary_path = Path(stream.name)
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary_path, self._path)
            temporary_path = None
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)

    def load_preferences(self) -> list[PreferenceInference]:
        if self._path.is_symlink():
            raise CognitiveViolation("Preference cache custody or size is invalid")
        if not self._path.exists():
            return []
        try:
            with self._path.open("rb") as stream:
                encoded = stream.read(MAX_COGNITIVE_CACHE_BYTES + 1)
            if len(encoded) > MAX_COGNITIVE_CACHE_BYTES:
                raise CognitiveViolation("Preference cache custody or size is invalid")
            raw = json.loads(encoded.decode("utf-8"), object_pairs_hook=_strict_object,
                parse_constant=_reject_json_constant, parse_float=_strict_json_float)
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise CognitiveViolation("Preference cache could not be parsed") from exc
        if not isinstance(raw, list) or len(raw) > MAX_CACHED_PREFERENCES:
            raise CognitiveViolation("Preference cache shape is invalid")
        preferences: list[PreferenceInference] = []
        seen_keys: set[str] = set()
        for item in raw:
            if (not isinstance(item, dict)
                    or not {"key", "value", "scope", "inferred_at"}.issubset(item)
                    or not set(item).issubset({
                        "key", "value", "scope", "inferred_at", "source"})):
                raise CognitiveViolation("Preference cache entry is invalid")
            preference = PreferenceInference(
                key=item.get("key"), value=item.get("value"),
                scope=item.get("scope"), inferred_at=item.get("inferred_at"),
                source=item.get("source", "cache"),
            )
            _validate_cached_preference(preference)
            if preference.key in seen_keys:
                raise CognitiveViolation("Preference cache contains duplicate entries")
            seen_keys.add(preference.key)
            preferences.append(preference)
        return preferences

    def purge(self) -> None:
        if self._path.exists() or self._path.is_symlink():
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
        if not self.enabled:
            raise CognitiveViolation("Cognition is disabled")
        if (isinstance(observations, str)
                or not isinstance(observations, Sequence)
                or len(observations) > MAX_PROPOSAL_OBSERVATIONS
                or any(not isinstance(obs, str) or not obs.strip()
                    or len(obs) > MAX_PROPOSAL_OBSERVATION_CHARS
                    for obs in observations)):
            raise CognitiveViolation("Preference observations are invalid")
        if len(self._preferences) + len(observations) > MAX_CACHED_PREFERENCES:
            raise CognitiveViolation("Cognitive preference capacity exceeded")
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
        if (not isinstance(key, str) or key in self._forgotten_preferences
                or not any(preference.key == key for preference in self._preferences)
                or key in self._preference_usage):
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
        active_loaded = [preference for preference in loaded
            if preference.key not in self._forgotten_preferences]
        by_key = {preference.key: preference for preference in self._preferences
            if preference.key not in self._forgotten_preferences}
        by_key.update({preference.key: preference for preference in active_loaded})
        if len(by_key) > MAX_CACHED_PREFERENCES:
            raise CognitiveViolation("Cognitive preference capacity exceeded")
        self._preferences = list(by_key.values())
        return active_loaded

    def _cached_preferences_for_purge(self) -> list[PreferenceInference]:
        if self._cache is None:
            return []
        try:
            return self._cache.load_preferences()
        except CognitiveViolation:
            # A full purge must still work when corrupt cache content cannot be
            # parsed well enough to recover its identifiers.
            return []

    def revoke_preferences(self) -> None:
        keys = {pref.key for pref in self._preferences}
        keys.update(pref.key for pref in self._cached_preferences_for_purge())
        if self._cache is not None:
            self._cache.purge()
        self._forgotten_preferences.update(keys)
        self._preferences = []
        self._preference_usage = []

    def forget_preferences(self, keys: Sequence[str], *, forgotten_by: str, reason: str) -> list[str]:
        if (isinstance(keys, str) or not isinstance(keys, Sequence)
                or len(keys) > MAX_CACHED_PREFERENCES
                or any(not isinstance(key, str) or not key for key in keys)):
            raise CognitiveViolation("Preference forget keys are invalid")
        requested = list(dict.fromkeys(keys))
        cached = self._cache.load_preferences() if self._cache is not None else []
        known_keys = {preference.key for preference in self._preferences}
        known_keys.update(preference.key for preference in cached)
        removed = [key for key in requested
            if key not in self._forgotten_preferences and key in known_keys]
        keys_to_purge = set(requested) | self._forgotten_preferences
        if self._cache is not None:
            remaining = [pref for pref in cached
                if pref.key not in keys_to_purge]
            if len(remaining) != len(cached):
                self._cache.write_preferences(remaining)
        if removed:
            self._forgotten_preferences.update(removed)
        self._preferences = [pref for pref in self._preferences
            if pref.key not in keys_to_purge]
        self._preference_usage = [key for key in self._preference_usage
            if key not in keys_to_purge]
        return removed

    def forget_all_preferences(self, *, forgotten_by: str, reason: str) -> list[str]:
        keys = list(dict.fromkeys(
            [pref.key for pref in self._preferences]
            + [pref.key for pref in self._cached_preferences_for_purge()]))
        if self._cache is not None:
            self._cache.purge()
        self._forgotten_preferences.update(keys)
        self._preferences = []
        self._preference_usage = []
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
        if (isinstance(observations, str)
                or not isinstance(observations, Sequence)
                or len(observations) > MAX_PROPOSAL_OBSERVATIONS
                or any(not isinstance(item, str) or not item.strip()
                    or len(item) > MAX_PROPOSAL_OBSERVATION_CHARS
                    for item in observations)):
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
                    or len(observations) > MAX_PROPOSAL_OBSERVATIONS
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
        if not isinstance(notes, str) or len(notes) > MAX_PROPOSAL_TEXT_CHARS:
            raise CognitiveViolation("Operator handoff notes are invalid")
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
                    for item in proposal.observations)
                or not isinstance(proposal.created_at, str)
                or len(proposal.created_at) > MAX_TIMESTAMP_TEXT_CHARS
                or not isinstance(proposal.expires_at, str)
                or len(proposal.expires_at) > MAX_TIMESTAMP_TEXT_CHARS):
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
