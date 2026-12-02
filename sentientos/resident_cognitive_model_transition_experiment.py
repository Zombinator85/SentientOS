"""Bounded, journal-authoritative A -> B -> A resident transition runner.

The runner coordinates owners; it never acquires activation, serving, inference, or
writeback authority.  In particular, an operator transition approval is only a
stage-order approval and cannot be presented to any subordinate authority owner.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import threading
import time
from contextlib import contextmanager
from dataclasses import asdict, dataclass, is_dataclass
from datetime import datetime, timezone
from pathlib import Path
from types import MappingProxyType
from typing import Any, Callable, Iterator, Mapping, Protocol, Sequence, cast
from .resident_developmental_writeback import DevelopmentalWritebackError
from .windows_handle_custody import WindowsHandleCustodyError, read_explicit_file
from .local_runtime_provisioning import semantic_digest

SCHEMA = "sentientos.resident_cognitive_model_transition_protocol:v1"
SCHEMA_V2 = "sentientos.resident_cognitive_model_transition_protocol:v2"
LEGACY_BINDING_SCHEMA = "sentientos.resident_cognitive_transition_stage_serving_binding:v2"
BINDING_SCHEMA = "sentientos.resident_cognitive_transition_stage_serving_binding:v3"
APPROVAL_SCHEMA = "sentientos.resident_cognitive_transition_stage_operator_approval:v2"
_STAGE_APPROVAL_FIELDS = frozenset({
    "schema_version", "approval_status", "capability", "principal", "protocol_id",
    "protocol_digest", "transition_id", "requested_stage", "prior_phase",
    "journal_head_digest", "installation_identity", "predecessor_identity",
    "successor_identity", "restored_identity", "current_activation", "current_session",
    "current_boundary", "correlation_id", "operation_identity", "approval_issuer_identity",
    "not_before", "expires_at", "synthetic_test_approval", "grants_activation", "grants_model_serving",
    "grants_inference",
})
_STAGE_APPROVAL_ENVELOPE_FIELDS = _STAGE_APPROVAL_FIELDS | {"approval_digest"}
JOURNAL_SCHEMA = "sentientos.resident_cognitive_model_transition_journal_entry:v1"
CAPABILITY = "resident_cognitive_model_transition_experiment"
PRINCIPAL = "deterministic_resident_cognitive_model_transition_controller"
PHASES = ("predecessor_a_epoch_current", "a_to_b_transition_requested", "a_quiesced",
 "b_activation_committed", "b_serving_bound", "b_epoch_resumed", "b_epoch_observed",
 "b_to_a_restoration_requested", "b_quiesced", "a_restoration_activation_committed",
 "restored_a_serving_bound", "restored_a_epoch_resumed", "post_restoration_observed",
 "experiment_complete")
EFFECTFUL = frozenset({"b_activation_committed", "b_serving_bound",
                       "a_restoration_activation_committed", "restored_a_serving_bound"})
MAX_TRANSITION_JOURNAL_ENTRIES = 4096
MAX_TRANSITION_JOURNAL_BYTES = 16_777_216
MAX_TRANSITION_JOURNAL_ENTRY_BYTES = 262_144
MAX_TRANSITION_STAGE_CONTEXT_NESTING = 64


class TransitionError(RuntimeError):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def recovered_quiescence_token(evidence: Any) -> Mapping[str, Any] | None:
    """Extract only a gate capability from a completed journal evidence row.

    Operator linkage is journal provenance. Validate its narrow shape, but do
    not include it in the process-local capability compared by the gate.
    """
    token_fields = {"schema_version", "generation", "no_inflight", "observation", "token",
                    "observation_digest"}
    if (not isinstance(evidence, Mapping) or not token_fields.issubset(evidence)
            or set(evidence) - token_fields - {"operator_request"}):
        return None
    if "operator_request" in evidence:
        request_link = evidence.get("operator_request")
        if (not isinstance(request_link, Mapping)
                or set(request_link) != {"request_id", "request_digest"}
                or any(not isinstance(request_link.get(key), str) or not request_link.get(key)
                    for key in ("request_id", "request_digest"))):
            return None
    body = {key: evidence[key] for key in (
        "schema_version", "generation", "no_inflight", "observation")}
    if (body["schema_version"] != "sentientos.resident_cognition_quiescence:v1"
            or type(body["generation"]) is not int or body["generation"] < 1
            or body["no_inflight"] is not True
            or not isinstance(body["observation"], Mapping)):
        return None
    try:
        body_digest = digest(body)
    except (TypeError, ValueError, UnicodeError, RecursionError):
        return None
    if (evidence.get("token") != "quiescence-" + body_digest[:24]
            or evidence.get("observation_digest") != body_digest):
        return None
    return MappingProxyType({key: evidence[key] for key in token_fields})


def _plain(value: Any) -> Any:
    if is_dataclass(value):
        return asdict(cast(Any, value))
    if isinstance(value, Mapping):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [_plain(v) for v in value]
    return value


def _freeze(value: Any, *, _active: set[int] | None = None, _depth: int = 0) -> Any:
    """Recursively detach and freeze bounded, acyclic approval values."""
    if isinstance(value, (Mapping, list, tuple)):
        if _depth >= MAX_TRANSITION_STAGE_CONTEXT_NESTING:
            raise TransitionError("transition_stage_execution_context_nesting_invalid")
        active = set() if _active is None else _active
        identity = id(value)
        if identity in active:
            raise TransitionError("transition_stage_execution_context_cycle_invalid")
        active.add(identity)
        try:
            if isinstance(value, Mapping):
                items = tuple(value.items())
                if any(type(key) is not str for key, _ in items):
                    raise TransitionError("transition_stage_execution_context_key_invalid")
                return MappingProxyType({
                    key: _freeze(item, _active=active, _depth=_depth + 1)
                    for key, item in items
                })
            return tuple(_freeze(item, _active=active, _depth=_depth + 1) for item in value)
        finally:
            active.remove(identity)
    if value is None or type(value) in {str, bool, int}:
        return value
    if type(value) is float and math.isfinite(value):
        return value
    raise TransitionError("transition_stage_execution_context_value_invalid")


def digest(value: Mapping[str, Any]) -> str:
    return hashlib.sha256((json.dumps(_plain(value), sort_keys=True,
                                      separators=(",", ":")) + "\n").encode()).hexdigest()


def history_boundary(records: Sequence[Mapping[str, Any]],
        writeback_receipts: Sequence[Mapping[str, Any]] | None = None) -> Mapping[str, Any]:
    """Build a deterministic boundary; omitted receipts are test-only fixtures."""
    exact = [_plain(x) for x in records]
    if writeback_receipts is None:
        receipts = [{"receipt_id": "test-writeback-" + str(record.get("record_id", "unknown")),
            "receipt_digest": "sha256:" + digest({"test_receipt_for": record.get("record_id"),
                "record_digest": record.get("record_digest")}),
            "record_id": record.get("record_id"),
            "record_digest": record.get("record_digest")} for record in exact]
    else:
        receipts = [_plain(x) for x in writeback_receipts]
        if (len(receipts) != len(exact)
                or any(not isinstance(record, Mapping)
                    or not isinstance(receipt, Mapping)
                    for record, receipt in zip(exact, receipts))):
            raise TransitionError("developmental_history_boundary_pairs_invalid")
        record_ids: set[str] = set()
        receipt_ids: set[str] = set()
        for record, receipt in zip(exact, receipts):
            record_id = record.get("record_id")
            record_digest = record.get("record_digest")
            receipt_id = receipt.get("receipt_id")
            receipt_digest = receipt.get("receipt_digest")
            if (not isinstance(record_id, str) or not record_id
                    or record_id in record_ids
                    or not isinstance(record_digest, str)
                    or re.fullmatch(r"sha256:[0-9a-f]{64}", record_digest) is None
                    or not isinstance(receipt_id, str) or not receipt_id
                    or receipt_id in receipt_ids
                    or not isinstance(receipt_digest, str)
                    or re.fullmatch(r"sha256:[0-9a-f]{64}", receipt_digest) is None
                    or receipt.get("record_id") != record_id
                    or receipt.get("record_digest") != record_digest):
                raise TransitionError(
                    "developmental_history_boundary_receipt_binding_invalid")
            record_ids.add(record_id)
            receipt_ids.add(receipt_id)
    body = {"schema_version": "sentientos.developmental_history_boundary:v3", "records": exact,
            "record_ids": [x.get("record_id") for x in exact],
            "record_digests": [x.get("record_digest") for x in exact],
            "writeback_receipt_ids": [x.get("receipt_id") for x in receipts],
            "writeback_receipt_digests": [x.get("receipt_digest") for x in receipts],
            "writeback_receipt_record_ids": [x.get("record_id") for x in receipts],
            "writeback_receipt_record_digests": [x.get("record_digest") for x in receipts]}
    body["record_set_digest"] = digest({"record_ids": body["record_ids"],
                                         "record_digests": body["record_digests"]})
    return MappingProxyType({**body, "boundary_digest": digest(body)})


def developmental_history_boundary(*, writeback: Any, composition_state_path: Path,
                                   activation: Mapping[str, Any], session: Any) -> Mapping[str, Any]:
    """Verify and bind the complete durable developmental history boundary."""
    try:
        completed_pairs = writeback.inspect_completed_records()
    except (DevelopmentalWritebackError, OSError, TypeError, ValueError) as exc:
        raise TransitionError("developmental_history_writeback_pair_verification_failed") from exc
    records = [asdict(record) for record, _receipt in completed_pairs]
    receipts = [asdict(receipt) for _record, receipt in completed_pairs]
    try:
        state_bytes = read_explicit_file(composition_state_path, max_bytes=16_777_216)
    except WindowsHandleCustodyError as exc:
        if str(exc) != "explicit_file_missing":
            raise TransitionError("composition_state_safe_read_failed") from exc
        state_bytes = None
    if state_bytes is not None:
        state = json.loads(state_bytes.decode("utf-8"))
        if (not isinstance(state, dict)
                or json.dumps(state, indent=2, sort_keys=True).encode("utf-8") + b"\n" != state_bytes):
            raise TransitionError("composition_state_noncanonical")
        claimed = state.get("state_digest")
        semantic = {k: v for k, v in state.items() if k != "state_digest"}
        from .local_model_authority import digest_payload
        if claimed != "sha256:" + digest_payload(semantic):
            raise TransitionError("composition_state_tamper")
    else:
        state = {"schema": "absent", "completed_ticks": [], "state_digest": digest({"state": "absent"})}
    boundary = dict(history_boundary(records, receipts))
    body = {**boundary,
            "writeback_receipt_ids": [x["receipt_id"] for x in receipts],
            "writeback_receipt_digests": [x["receipt_digest"] for x in receipts],
            "resident_composition_state_digest": state["state_digest"],
            "last_completed_tick": (state.get("completed_ticks") or [None])[-1],
            "current_activation": _plain(activation),
            "current_resident_serving_session": _plain(session.to_dict() if hasattr(session, "to_dict") else session)}
    body.pop("boundary_digest", None)
    return MappingProxyType({**body, "boundary_digest": digest(body)})


def verify_transition_history_projection(observation: Mapping[str, Any], *,
        initial_boundary: Mapping[str, Any], stage: str,
        additional_records: Sequence[tuple[str, str]] = ()) -> None:
    """Require a transition epoch to retrieve only history in its frozen boundary."""
    if (not isinstance(observation, Mapping)
            or not isinstance(initial_boundary, Mapping)
            or stage not in {"b_epoch_observed", "post_restoration_observed"}):
        raise TransitionError("transition_history_projection_stage_invalid")
    boundary_ids = initial_boundary.get("record_ids")
    boundary_digests = initial_boundary.get("record_digests")
    if (not isinstance(boundary_ids, (list, tuple))
            or not isinstance(boundary_digests, (list, tuple))
            or len(boundary_ids) != len(boundary_digests)
            or any(not isinstance(record_id, str) or not record_id
                or not isinstance(record_digest, str)
                or re.fullmatch(r"sha256:[0-9a-f]{64}", record_digest) is None
                for record_id, record_digest in zip(
                    boundary_ids, boundary_digests, strict=True))):
        raise TransitionError("transition_initial_history_boundary_invalid")
    if len(set(boundary_ids)) != len(boundary_ids):
        raise TransitionError("transition_initial_history_boundary_invalid")
    permitted = dict(zip(boundary_ids, boundary_digests, strict=True))
    for record_id, record_digest in additional_records:
        if (not isinstance(record_id, str) or not record_id
                or not isinstance(record_digest, str)
                or re.fullmatch(r"sha256:[0-9a-f]{64}", record_digest) is None
                or (record_id in permitted
                    and permitted[record_id] != record_digest)):
            raise TransitionError("transition_additional_history_binding_invalid")
        permitted[record_id] = record_digest
    retrieved_ids = observation.get("retrieved_record_ids")
    retrieved_digests = observation.get("retrieved_record_digests")
    if (not isinstance(retrieved_ids, (list, tuple))
            or not isinstance(retrieved_digests, (list, tuple))
            or len(retrieved_ids) != len(retrieved_digests)
            or any(not isinstance(record_id, str)
                or permitted.get(record_id) != record_digest
                for record_id, record_digest in zip(
                    retrieved_ids, retrieved_digests, strict=True))):
        raise TransitionError("transition_observed_history_outside_frozen_boundary")
    if len(set(retrieved_ids)) != len(retrieved_ids):
        raise TransitionError("transition_observed_history_outside_frozen_boundary")


@dataclass(frozen=True)
class TransitionProtocol:
    value: Mapping[str, Any]

    @classmethod
    def create(cls, *, installation_identity: str, predecessor: Mapping[str, Any],
               successor: Mapping[str, Any], initial_activation: Mapping[str, Any],
               initial_session: Mapping[str, Any], initial_boundary: Mapping[str, Any],
               b_operation_id: str, restored_a_operation_id: str,
               model_replacement_protocol_references: Mapping[str, Mapping[str, str]] | None = None) -> "TransitionProtocol":
        if model_replacement_protocol_references is not None and not isinstance(model_replacement_protocol_references, Mapping):
            raise TransitionError("model_provenance_protocol_reference_invalid")
        references = _plain(model_replacement_protocol_references or {})
        if references:
            expected_roles = {"predecessor_a": "model_a", "successor_b": "model_b"}
            if not isinstance(references, dict) or set(references) != set(expected_roles):
                raise TransitionError("model_provenance_protocol_reference_invalid")
            for transition_role, reference in references.items():
                if (not isinstance(reference, dict)
                        or set(reference) != {"protocol_id", "protocol_digest", "model_role"}
                        or reference.get("model_role") != expected_roles[transition_role]
                        or not isinstance(reference.get("protocol_id"), str)
                        or not reference["protocol_id"].startswith("model-replacement-protocol-")
                        or not isinstance(reference.get("protocol_digest"), str)
                        or len(reference["protocol_digest"]) != 71
                        or not reference["protocol_digest"].startswith("sha256:")
                        or any(c not in "0123456789abcdef" for c in reference["protocol_digest"][7:])):
                    raise TransitionError("model_provenance_protocol_reference_invalid")
        body = {"schema_version": SCHEMA_V2 if references else SCHEMA,
                "installation_identity": installation_identity,
                "predecessor_a": _plain(predecessor), "successor_b": _plain(successor),
                "restored_a": _plain(predecessor), "initial_activation": _plain(initial_activation),
                "initial_resident_session": _plain(initial_session),
                "initial_history_boundary": _plain(initial_boundary), "phase_order": list(PHASES),
                "transitions": ["A->B", "B->A"], "b_serving_operation_id": b_operation_id,
                "restored_a_serving_operation_id": restored_a_operation_id,
                "failure_policy": "interrupt_no_retry_no_rollback", "grants_authority": False,
                "nonclaims": ["personal_identity", "consciousness_continuity", "selfhood_continuity",
                              "learning", "improvement"]}
        if references:
            body["model_replacement_protocol_references"] = references
        pd = digest(body)
        return cls(MappingProxyType({**body, "protocol_id": "resident-transition-protocol-" + pd[:24],
                                     "protocol_digest": pd, "transition_id": "transition-" + pd[:24]}))

    def verify(self) -> None:
        value = dict(self.value)
        claimed = value.pop("protocol_digest", None)
        protocol_id = value.pop("protocol_id", None)
        transition_id = value.pop("transition_id", None)
        schema = value.get("schema_version")
        references = value.get("model_replacement_protocol_references")
        expected_roles = {"predecessor_a": "model_a", "successor_b": "model_b"}
        if ((schema == SCHEMA and references is not None)
                or (schema == SCHEMA_V2 and (not isinstance(references, Mapping)
                    or set(references) != set(expected_roles)))
                or schema not in {SCHEMA, SCHEMA_V2}
                or value.get("phase_order") != list(PHASES)
                or digest(value) != claimed or protocol_id != "resident-transition-protocol-" + str(claimed)[:24]
                or transition_id != "transition-" + str(claimed)[:24]):
            raise TransitionError("protocol_tamper")
        if schema == SCHEMA_V2:
            if not isinstance(references, Mapping):
                raise TransitionError("protocol_tamper")
            for transition_role, reference in references.items():
                if (not isinstance(reference, Mapping)
                        or set(reference) != {"protocol_id", "protocol_digest", "model_role"}
                        or reference.get("model_role") != expected_roles[transition_role]
                        or not isinstance(reference.get("protocol_id"), str)
                        or not reference["protocol_id"].startswith("model-replacement-protocol-")
                        or not isinstance(reference.get("protocol_digest"), str)
                        or len(reference["protocol_digest"]) != 71
                        or not reference["protocol_digest"].startswith("sha256:")
                        or any(c not in "0123456789abcdef" for c in reference["protocol_digest"][7:])):
                    raise TransitionError("protocol_model_provenance_reference_invalid")


class ResidentCognitionQuiescenceGate:
    def __init__(self) -> None:
        self._condition = threading.Condition()
        self._quiesced = False
        self._inflight = 0
        self._generation = 0
        self._token: Mapping[str, Any] | None = None

    @contextmanager
    def cycle(self) -> Iterator[None]:
        with self._condition:
            if self._quiesced:
                raise TransitionError("resident_cognition_quiesced")
            self._inflight += 1
        try:
            yield
        finally:
            with self._condition:
                self._inflight -= 1
                self._condition.notify_all()

    def quiesce(self, *, timeout_seconds: float, observation: Mapping[str, Any],
                observation_resolver: Callable[[], Mapping[str, Any]] | None = None,
                expected_observation: Mapping[str, Any] | None = None
                ) -> Mapping[str, Any]:
        deadline = time.monotonic() + timeout_seconds
        with self._condition:
            self._quiesced = True
            while self._inflight:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    self._quiesced = False
                    self._condition.notify_all()
                    raise TransitionError("quiescence_timeout")
                self._condition.wait(remaining)
            try:
                resolved_observation: Mapping[str, Any] = {}
                if observation_resolver is not None:
                    resolved = observation_resolver()
                    if not isinstance(resolved, Mapping):
                        raise TransitionError("quiescence_observation_invalid")
                    resolved_observation = _plain(resolved)
                if (expected_observation is not None
                        and (observation_resolver is None
                            or resolved_observation != _plain(expected_observation))):
                    raise TransitionError("initial_history_boundary_mismatch")
                combined_observation = {**_plain(observation),
                    **dict(resolved_observation)}
            except Exception as exc:
                self._quiesced = False
                self._condition.notify_all()
                if isinstance(exc, TransitionError):
                    raise
                raise TransitionError("quiescence_observation_unavailable") from exc
            self._generation += 1
            body = {"schema_version": "sentientos.resident_cognition_quiescence:v1",
                    "generation": self._generation, "no_inflight": True,
                    "observation": combined_observation}
            self._token = MappingProxyType({**body, "token": "quiescence-" + digest(body)[:24],
                                             "observation_digest": digest(body)})
            return self._token

    def verifies(self, token: Mapping[str, Any]) -> bool:
        with self._condition:
            return bool(self._quiesced and self._token is not None and dict(self._token) == dict(token)
                        and token.get("generation") == self._generation)

    def resume(self, token: Mapping[str, Any]) -> None:
        with self._condition:
            if not self.verifies(token):
                raise TransitionError("quiescence_token_mismatch")
            self._quiesced = False
            self._token = None
            self._condition.notify_all()

    @property
    def quiesced(self) -> bool:
        with self._condition:
            return self._quiesced


class QuiescedDevelopmentalCognitionOwner:
    def __init__(self, owner: Any, gate: ResidentCognitionQuiescenceGate):
        self._owner, self.gate = owner, gate

    @property
    def experiments(self) -> "QuiescedDevelopmentalCognitionExperiments":
        return QuiescedDevelopmentalCognitionExperiments(self)

    def run_tick(self, **kwargs: Any) -> Any:
        with self.gate.cycle():
            return self._owner.run_tick(**kwargs)

    def run_objective_intervention_once(self, **kwargs: Any) -> Any:
        """Keep explicit experimental calls inside resident-cognition quiescence."""
        with self.gate.cycle():
            return self._owner.run_objective_intervention_once(**kwargs)

    def objective_request_disposition(self, **kwargs: Any) -> str:
        return cast(str, self._owner.objective_request_disposition(**kwargs))


class QuiescedDevelopmentalCognitionExperiments:
    """Expose immutable run reads while honoring the resident quiescence gate."""

    def __init__(self, owner: QuiescedDevelopmentalCognitionOwner):
        self._owner = owner

    def load_run(self, run_id: str) -> Mapping[str, Any]:
        with self._owner.gate.cycle():
            return self._owner._owner.experiments.load_run(run_id)

    def load_objective_cohort_summary(self, cohort_id: str) -> Mapping[str, Any]:
        with self._owner.gate.cycle():
            return self._owner._owner.experiments.load_objective_cohort_summary(
                cohort_id)

    def objective_task_family_evidence_binding(self, **kwargs: Any) -> Any:
        with self._owner.gate.cycle():
            return self._owner._owner.experiments.objective_task_family_evidence_binding(
                **kwargs)

class TransitionJournal:
    def __init__(self, path: Path):
        self.path = path

    def entries(self) -> list[dict[str, Any]]:
        try:
            raw = read_explicit_file(self.path, max_bytes=MAX_TRANSITION_JOURNAL_BYTES)
        except WindowsHandleCustodyError as exc:
            if str(exc) == "explicit_file_missing":
                return []
            raise TransitionError("journal_not_regular") from exc
        out: list[dict[str, Any]] = []
        prior = "GENESIS"
        # The canonical writer terminates every immutable journal entry with
        # exactly one LF. Keep that byte during verification so the reader can
        # distinguish canonical records from truncated or CRLF-rewritten tails.
        lines = raw.splitlines(keepends=True)
        if len(lines) > MAX_TRANSITION_JOURNAL_ENTRIES or any(
                not line or len(line) > MAX_TRANSITION_JOURNAL_ENTRY_BYTES for line in lines):
            raise TransitionError("journal_retention_limit_exceeded")
        for number, line in enumerate(lines, 1):
            try:
                item = json.loads(line.decode("utf-8"))
                claimed = item.pop("entry_digest")
            except (TypeError, ValueError, KeyError, AttributeError, UnicodeError) as exc:
                raise TransitionError("journal_tamper") from exc
            legacy_keys = {"schema_version", "sequence", "prior_digest", "phase", "status", "evidence"}
            timestamped_keys = legacy_keys | {"event_time"}
            if (not isinstance(item, dict) or item.get("schema_version") != JOURNAL_SCHEMA or item.get("sequence") != number
                    or item.get("prior_digest") != prior or digest(item) != claimed
                    or frozenset(item) not in {frozenset(legacy_keys), frozenset(timestamped_keys)}
                    or item.get("phase") not in PHASES or not isinstance(item.get("evidence"), Mapping)
                    or ("event_time" in item and not isinstance(item["event_time"], str))
                    or item.get("status") not in {"attempted", "effected", "completed", "failed", "interrupted"}):
                raise TransitionError("journal_tamper")
            if json.dumps({**item, "entry_digest": claimed}, sort_keys=True,
                    separators=(",", ":")).encode("utf-8") + b"\n" != line:
                raise TransitionError("journal_noncanonical")
            if number > MAX_TRANSITION_JOURNAL_ENTRIES:
                raise TransitionError("journal_retention_limit_exceeded")
            item["entry_digest"] = claimed
            out.append(item)
            prior = claimed
        return out

    def append(self, phase: str, evidence: Mapping[str, Any], *, status: str = "completed") -> Mapping[str, Any]:
        if os.name != "posix":
            raise TransitionError("journal_publication_unsupported_platform")
        entries = self.entries()
        if (len(entries) >= MAX_TRANSITION_JOURNAL_ENTRIES or phase not in PHASES
                or status not in {"attempted", "effected", "completed", "failed", "interrupted"}):
            raise TransitionError("journal_retention_limit_or_phase_invalid")
        body = {"schema_version": JOURNAL_SCHEMA, "sequence": len(entries) + 1,
                "prior_digest": entries[-1]["entry_digest"] if entries else "GENESIS",
                "phase": phase, "status": status, "event_time": datetime.now(timezone.utc).isoformat(),
                "evidence": _plain(evidence)}
        item = {**body, "entry_digest": digest(body)}
        encoded = (json.dumps(item, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
        existing_size = self.path.stat().st_size if self.path.exists() else 0
        if (len(encoded) > MAX_TRANSITION_JOURNAL_ENTRY_BYTES
                or existing_size + len(encoded) > MAX_TRANSITION_JOURNAL_BYTES):
            raise TransitionError("journal_retention_limit_exceeded")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(self.path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
        with os.fdopen(descriptor, "ab") as stream:
            stream.write(encoded); stream.flush(); os.fsync(stream.fileno())
        return MappingProxyType(item)


def stage_serving_binding(*, protocol: TransitionProtocol, stage: str,
                          activation: Mapping[str, Any], expected_identity: Mapping[str, Any],
                          operation_id: str) -> Mapping[str, Any]:
    protocol.verify()
    if stage not in {"b_serving_bound", "restored_a_serving_bound"}:
        raise TransitionError("serving_binding_stage_invalid")
    receipt_digest = activation.get("receipt_semantic_digest", activation.get("activation_receipt_semantic_digest"))
    predecessor_digest = activation.get("activation_predecessor_state_digest")
    if predecessor_digest is not None and (
            not isinstance(predecessor_digest, str) or len(predecessor_digest) != 64
            or any(character not in "0123456789abcdef" for character in predecessor_digest)
            or activation.get("activation_predecessor_posture") != "verified_predecessor_state"):
        raise TransitionError("serving_binding_activation_predecessor_invalid")
    # Keep v2 for authentic historical callers that cannot provide the explicit
    # predecessor edge. Production transition composition supplies it from the
    # verified activation history and therefore writes v3.
    binding_schema = BINDING_SCHEMA if predecessor_digest is not None else LEGACY_BINDING_SCHEMA
    body = {"schema_version": binding_schema, "protocol_id": protocol.value["protocol_id"],
            "protocol_digest": protocol.value["protocol_digest"],
            "transition_id": protocol.value["transition_id"], "stage": stage,
            "installation_identity": protocol.value["installation_identity"],
            "activation_state_digest": activation["state_semantic_digest"],
            "activation_generation": activation["generation"],
            "activation_receipt_id": activation["receipt_id"],
            "activation_receipt_digest": receipt_digest,
            "activation_history_digest": activation["activation_history_digest"],
            **({"activation_predecessor_state_digest": predecessor_digest,
                "activation_predecessor_posture": activation.get("activation_predecessor_posture")}
               if binding_schema == BINDING_SCHEMA else {}),
            "expected_model_identity": _plain(expected_identity), "serving_operation_id": operation_id,
            "resident_serving_capability_id": "resident_cognitive_model_serving",
            "grants_activation": False, "grants_model_serving": False, "grants_inference": False}
    return MappingProxyType({**body, "binding_digest": digest(body)})


def verify_stage_serving_binding(binding: Mapping[str, Any], *, protocol: TransitionProtocol,
                                 stage: str, session: Any) -> None:
    value = dict(binding)
    claimed = value.pop("binding_digest", None)
    observed = _plain(session.binding.get("observed_loaded_model_identity"))
    binding_schema = value.get("schema_version")
    if (binding_schema not in {LEGACY_BINDING_SCHEMA, BINDING_SCHEMA} or digest(value) != claimed
            or value.get("protocol_id") != protocol.value["protocol_id"]
            or value.get("protocol_digest") != protocol.value["protocol_digest"]
            or value.get("transition_id") != protocol.value["transition_id"]
            or value.get("stage") != stage or value.get("serving_operation_id") != session.binding.get("serving_operation_id")
            or value.get("activation_state_digest") != session.binding.get("activation_state_semantic_digest")
            or value.get("activation_generation") != session.binding.get("activation_generation")
            or value.get("activation_receipt_id") != session.binding.get("activation_receipt_id")
            or value.get("activation_receipt_digest") != session.binding.get("activation_receipt_semantic_digest")
            or value.get("activation_history_digest") != session.binding.get("activation_history_digest")
            or (binding_schema == BINDING_SCHEMA
                and (value.get("activation_predecessor_state_digest")
                     != session.binding.get("activation_predecessor_state_digest")
                     or value.get("activation_predecessor_posture")
                     != session.binding.get("activation_predecessor_posture")
                     or not isinstance(value.get("activation_predecessor_state_digest"), str)))
            or value.get("expected_model_identity") != observed
            or any(value.get(key) is not False for key in ("grants_activation", "grants_model_serving", "grants_inference"))):
        raise TransitionError("transition_stage_serving_binding_mismatch")


class TransitionStageOperations(Protocol):
    def verify_historical_activation(self, activation: Mapping[str, Any]) -> Mapping[str, Any]: ...
    def verify_historical_serving_session(self, session: Mapping[str, Any]) -> Mapping[str, Any]: ...
    def verify_transition_observation(self, stage: str, evidence: Mapping[str, Any]) -> None: ...
    def activate_successor(self, context: "TransitionStageExecutionContext | None" = None) -> Mapping[str, Any]: ...
    def serve_successor(self, activation: Mapping[str, Any]) -> Mapping[str, Any]: ...
    def activate_restored_predecessor(self, context: "TransitionStageExecutionContext | None" = None) -> Mapping[str, Any]: ...
    def serve_restored_predecessor(self, activation: Mapping[str, Any]) -> Mapping[str, Any]: ...


@dataclass(frozen=True)
class TransitionStageExecutionContext:
    """Immutable, request-local custody for subordinate approval artifacts."""

    requested_stage: str
    subordinate_approvals: tuple[Mapping[str, Any], ...]

    def __post_init__(self) -> None:
        if type(self.requested_stage) is not str:
            raise TransitionError("transition_stage_execution_context_stage_invalid")
        if type(self.subordinate_approvals) not in {tuple, list}:
            raise TransitionError("transition_stage_execution_context_approvals_invalid")
        frozen = tuple(_freeze(item) for item in self.subordinate_approvals)
        if any(not isinstance(item, Mapping) for item in frozen):
            raise TransitionError("transition_stage_execution_context_approval_invalid")
        object.__setattr__(self, "subordinate_approvals", frozen)

    @classmethod
    def create(cls, requested_stage: str,
               approvals: Sequence[Mapping[str, Any]]) -> "TransitionStageExecutionContext":
        return cls(requested_stage=requested_stage, subordinate_approvals=tuple(approvals))

    def exact_activation_approval(self) -> Mapping[str, Any]:
        if self.requested_stage not in {"b_activation_committed", "a_restoration_activation_committed"}:
            raise TransitionError("activation_approval_requested_for_wrong_stage")
        if len(self.subordinate_approvals) != 1:
            raise TransitionError("exact_external_activation_approval_required")
        approval = self.subordinate_approvals[0]
        if not approval.get("approval_evidence_id") or not approval.get("approval_semantic_digest"):
            raise TransitionError("exact_external_activation_approval_required")
        return approval


def make_stage_approval(*, protocol: TransitionProtocol, requested_stage: str, prior_phase: str,
                        journal_head_digest: str, correlation_id: str,
                        approval_issuer_identity: str,
                        current_activation: Mapping[str, Any] | None,
                        current_session: Mapping[str, Any] | None,
                        current_boundary: Mapping[str, Any] | None,
                        synthetic_test_approval: bool, not_before: str, expires_at: str) -> Mapping[str, Any]:
    body = {"schema_version": APPROVAL_SCHEMA, "approval_status": "approved", "capability": CAPABILITY,
            "principal": PRINCIPAL, "protocol_id": protocol.value["protocol_id"],
            "protocol_digest": protocol.value["protocol_digest"], "transition_id": protocol.value["transition_id"],
            "requested_stage": requested_stage, "prior_phase": prior_phase,
            "journal_head_digest": journal_head_digest,
            "installation_identity": protocol.value["installation_identity"],
            "predecessor_identity": _plain(protocol.value["predecessor_a"]),
            "successor_identity": _plain(protocol.value["successor_b"]),
            "restored_identity": _plain(protocol.value["restored_a"]),
            "current_activation": _plain(current_activation), "current_session": _plain(current_session),
            "current_boundary": _plain(current_boundary), "correlation_id": correlation_id,
            "approval_issuer_identity": approval_issuer_identity,
            "operation_identity": (protocol.value["b_serving_operation_id"] if requested_stage == "b_serving_bound"
                                   else protocol.value["restored_a_serving_operation_id"]
                                   if requested_stage == "restored_a_serving_bound" else correlation_id),
            "not_before": not_before, "expires_at": expires_at,
            "synthetic_test_approval": synthetic_test_approval,
            "grants_activation": False, "grants_model_serving": False, "grants_inference": False}
    return MappingProxyType({**body, "approval_digest": digest(body)})


def verify_stage_approval(approval: Mapping[str, Any], *, expected: Mapping[str, Any],
                          observation_time: datetime, allow_synthetic_for_tests: bool) -> None:
    if not isinstance(approval, Mapping):
        raise TransitionError("stage_approval_invalid")
    if type(allow_synthetic_for_tests) is not bool:
        raise TransitionError("stage_approval_test_policy_invalid")
    value = dict(approval)
    claimed = value.pop("approval_digest", None)
    if (not isinstance(claimed, str) or value.get("schema_version") != APPROVAL_SCHEMA
            or digest(value) != claimed):
        raise TransitionError("stage_approval_tamper")
    if set(approval) != _STAGE_APPROVAL_ENVELOPE_FIELDS:
        raise TransitionError("stage_approval_schema_invalid")
    if value.get("approval_status") != "approved":
        raise TransitionError("stage_approval_status_invalid")
    if (not isinstance(value.get("approval_issuer_identity"), str)
            or not value["approval_issuer_identity"]):
        raise TransitionError("stage_approval_issuer_invalid")
    if type(value.get("synthetic_test_approval")) is not bool:
        raise TransitionError("stage_approval_synthetic_flag_invalid")
    for key, expected_value in expected.items():
        if value.get(key) != _plain(expected_value):
            raise TransitionError("stage_approval_binding_mismatch")
    try:
        start = _stage_approval_timestamp(value["not_before"])
        end = _stage_approval_timestamp(value["expires_at"])
    except (KeyError, ValueError, TypeError) as exc:
        raise TransitionError("stage_approval_validity_invalid") from exc
    if start > end:
        raise TransitionError("stage_approval_validity_invalid")
    if not isinstance(observation_time, datetime) or observation_time.tzinfo is None:
        raise TransitionError("stage_approval_observation_time_invalid")
    try:
        offset = observation_time.utcoffset()
        if offset is None:
            raise TransitionError("stage_approval_observation_time_invalid")
        now = (observation_time.replace(tzinfo=None) - offset).replace(tzinfo=timezone.utc)
    except TransitionError:
        raise
    except (OverflowError, TypeError, ValueError) as exc:
        raise TransitionError("stage_approval_observation_time_invalid") from exc
    if not start <= now <= end:
        raise TransitionError("stage_approval_not_current")
    if value["synthetic_test_approval"] and not allow_synthetic_for_tests:
        raise TransitionError("synthetic_stage_approval_forbidden")
    if any(value.get(key) is not False for key in ("grants_activation", "grants_model_serving", "grants_inference")):
        raise TransitionError("stage_approval_grants_subordinate_authority")


def _stage_approval_timestamp(value: object) -> datetime:
    """Parse one explicit-offset stage validity timestamp as UTC."""
    if not isinstance(value, str) or not value:
        raise ValueError("stage_approval_timestamp_must_be_text")
    # RFC 3339 assigns -00:00 the meaning "offset unknown". Python's
    # fromisoformat treats it as UTC, which would make an uncertain approval
    # window appear comparable to the controller's clock.
    if value.endswith("-00:00"):
        raise ValueError("stage_approval_timestamp_offset_unknown")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("stage_approval_timestamp_must_include_timezone")
    try:
        return parsed.astimezone(timezone.utc)
    except (OverflowError, TypeError, ValueError) as exc:
        raise ValueError("stage_approval_timestamp_invalid") from exc


@dataclass(frozen=True)
class _Reconstructed:
    phase: str
    blocked: bool
    reason: str | None
    outstanding_stage: str | None
    token: Mapping[str, Any] | None
    semantically_verified_stage_entry_digests: tuple[str, ...] = ()


class ResidentCognitiveModelTransitionController:
    """Advance one approved stage through exact subordinate operation methods."""
    def __init__(self, *, protocol: TransitionProtocol, journal: TransitionJournal,
                 gate: ResidentCognitionQuiescenceGate, slot: Any,
                 history_snapshot: Any, operations: TransitionStageOperations | None = None,
                 allow_synthetic_approval_for_tests: bool = False,
                 clock: Any = lambda: datetime.now(timezone.utc)):
        protocol.verify()
        self.protocol, self.journal, self.gate, self.slot = protocol, journal, gate, slot
        self.history_snapshot, self.operations = history_snapshot, operations
        self.allow_synthetic_approval_for_tests, self.clock = allow_synthetic_approval_for_tests, clock
        self._state = self._reconstruct()

    def _completed_stage_evidence_error(self, stage: str, evidence: Mapping[str, Any],
            prior_activation: Mapping[str, Any] | None,
            prior_quiescence_observation: Mapping[str, Any] | None = None
            ) -> str | None:
        activation_stages = {"b_activation_committed": ("successor_b", "A->B"),
                             "a_restoration_activation_committed": ("restored_a", "B->A")}
        serving_stages = {"b_serving_bound": ("successor_b", "b_serving_operation_id"),
                          "restored_a_serving_bound": ("restored_a", "restored_a_serving_operation_id")}
        if stage in activation_stages:
            role, marker = activation_stages[stage]
            activation = evidence.get("activation")
            expected = self.protocol.value.get(role)
            if not isinstance(activation, Mapping) or not isinstance(expected, Mapping):
                return "activation_stage_evidence_missing"
            quiesced_boundary_digest = (prior_quiescence_observation.get(
                "boundary_digest") if isinstance(
                    prior_quiescence_observation, Mapping) else None)
            if (not isinstance(quiesced_boundary_digest, str)
                    or evidence.get("pre_activation_history_boundary_digest")
                        != quiesced_boundary_digest):
                return "activation_history_boundary_mismatch"
            if (evidence.get("activation_transition_stage") != marker
                    or activation.get("model_loaded") is not False
                    or activation.get("serving_started") is not False
                    or activation.get("inference_performed") is not False
                    or not isinstance(activation.get("state_semantic_digest"), str)
                    or not isinstance(activation.get("receipt_id"), str)
                    or not isinstance(activation.get("receipt_semantic_digest"), str)
                    or not isinstance(activation.get("activation_history_digest"), str)
                    or activation.get("commissioning_active_model_identity") != expected):
                return "activation_stage_identity_mismatch"
            verifier = getattr(self.operations, "verify_historical_activation", None)
            if not callable(verifier):
                return "activation_history_verifier_unavailable"
            try:
                verified_identity = verifier(activation)
            except Exception:
                return "activation_history_lineage_unverified"
            if not isinstance(verified_identity, Mapping) or dict(verified_identity) != dict(expected):
                return "activation_commissioning_identity_mismatch"
            return None
        if stage in serving_stages:
            if not isinstance(prior_activation, Mapping):
                return "serving_stage_activation_predecessor_missing"
            role, operation_key = serving_stages[stage]
            expected = self.protocol.value.get(role)
            binding, session = evidence.get("stage_binding"), evidence.get("session")
            if not isinstance(expected, Mapping) or not isinstance(binding, Mapping) or not isinstance(session, Mapping):
                return "serving_stage_evidence_missing"
            binding_body = dict(binding)
            claimed_binding_digest = binding_body.pop("binding_digest", None)
            binding_schema = binding.get("schema_version")
            if (binding_schema not in {LEGACY_BINDING_SCHEMA, BINDING_SCHEMA}
                    or digest(binding_body) != claimed_binding_digest
                    or binding.get("protocol_id") != self.protocol.value.get("protocol_id")
                    or binding.get("protocol_digest") != self.protocol.value.get("protocol_digest")
                    or binding.get("transition_id") != self.protocol.value.get("transition_id")
                    or binding.get("stage") != stage
                    or binding.get("installation_identity") != self.protocol.value.get("installation_identity")
                    or binding.get("expected_model_identity") != _plain(expected)
                    or binding.get("serving_operation_id") != self.protocol.value.get(operation_key)
                    or binding.get("activation_state_digest") != prior_activation.get("state_semantic_digest")
                    or binding.get("activation_generation") != prior_activation.get("generation")
                    or binding.get("activation_receipt_id") != prior_activation.get("receipt_id")
                    or binding.get("activation_receipt_digest") != prior_activation.get("receipt_semantic_digest")
                    or binding.get("activation_history_digest") != prior_activation.get("activation_history_digest")
                    or (binding_schema == BINDING_SCHEMA
                        and (binding.get("activation_predecessor_state_digest")
                             != prior_activation.get("activation_predecessor_state_digest")
                             or binding.get("activation_predecessor_posture")
                             != prior_activation.get("activation_predecessor_posture")))
                    or any(binding.get(key) is not False for key in ("grants_activation", "grants_model_serving", "grants_inference"))):
                return "serving_stage_binding_mismatch"
            session_id, session_binding = session.get("session_id"), session.get("binding")
            if not isinstance(session_binding, Mapping):
                return "serving_stage_session_binding_missing"
            receipt_verifier = getattr(self.operations, "verify_historical_serving_session", None)
            if not callable(receipt_verifier):
                return "serving_receipt_verifier_unavailable"
            try:
                serving_receipt = receipt_verifier(session)
            except Exception:
                return "serving_receipt_unverified"
            if (serving_receipt.get("receipt_id") != evidence.get("serving_receipt_id")
                    or serving_receipt.get("receipt_semantic_digest")
                    != evidence.get("serving_receipt_semantic_digest")):
                return "serving_receipt_binding_mismatch"
            activation_state = {key: value for key, value in prior_activation.items()
                if key not in {"receipt_id", "receipt_semantic_digest", "activation_history_digest",
                               "activation_predecessor_state_digest", "activation_predecessor_posture",
                               "commissioning_active_model_identity", "activation_transition_stage"}}
            if (session_id != "resident-serving-session-" + semantic_digest(dict(session_binding))[:24]
                    or session.get("status") != "production_current"
                    or session_binding.get("installation_identity") != binding.get("installation_identity")
                    or session_binding.get("serving_operation_id") != binding.get("serving_operation_id")
                    or session_binding.get("activation_state_semantic_digest") != prior_activation.get("state_semantic_digest")
                    or session_binding.get("activation_generation") != prior_activation.get("generation")
                    or session_binding.get("activation_receipt_id") != prior_activation.get("receipt_id")
                    or session_binding.get("activation_receipt_semantic_digest") != prior_activation.get("receipt_semantic_digest")
                    or session_binding.get("activation_history_digest") != prior_activation.get("activation_history_digest")
                    or (binding_schema == BINDING_SCHEMA
                        and (session_binding.get("activation_predecessor_state_digest")
                             != prior_activation.get("activation_predecessor_state_digest")
                             or session_binding.get("activation_predecessor_posture")
                             != prior_activation.get("activation_predecessor_posture")))
                    or session_binding.get("activation_state") != activation_state
                    or session_binding.get("observed_loaded_model_identity") != expected
                    or session_binding.get("model_serving_admission_ref") != evidence.get("serving_admission")):
                return "serving_stage_session_mismatch"
            return None
        if stage in {"b_epoch_observed", "post_restoration_observed"}:
            verifier = getattr(self.operations, "verify_transition_observation", None)
            if not callable(verifier):
                return "transition_observation_verifier_unavailable"
            try:
                verifier(stage, evidence)
            except Exception:
                return "transition_observation_lineage_unverified"
            return None
        if stage == "a_quiesced":
            token = recovered_quiescence_token(evidence)
            observation = token.get("observation") if token is not None else None
            initial_boundary = self.protocol.value.get(
                "initial_history_boundary")
            if (not isinstance(observation, Mapping)
                    or not isinstance(initial_boundary, Mapping)
                    or not set(initial_boundary).issubset(observation)
                    or any(observation.get(key) != value
                        for key, value in initial_boundary.items())):
                return "initial_history_boundary_observation_mismatch"
        return None

    def _verify_pre_activation_history_boundary(self, *,
            required_quiescence_phase: str) -> str:
        entries = self.journal.entries()
        quiescence_entries = [entry for entry in entries
            if entry.get("status") == "completed"
                and entry.get("phase") == required_quiescence_phase]
        if len(quiescence_entries) != 1:
            raise TransitionError("activation_quiescence_predecessor_invalid")
        token = recovered_quiescence_token(
            quiescence_entries[0].get("evidence"))
        observation = token.get("observation") if token is not None else None
        boundary = self.history_snapshot()
        if not isinstance(observation, Mapping) or not isinstance(boundary, Mapping):
            raise TransitionError("activation_history_boundary_unavailable")
        boundary_digest = boundary.get("boundary_digest")
        if (not isinstance(boundary_digest, str)
                or re.fullmatch(r"[0-9a-f]{64}", boundary_digest) is None
                or observation.get("boundary_digest") != boundary_digest
                or not set(boundary).issubset(observation)
                or any(observation.get(key) != value
                    for key, value in boundary.items())):
            raise TransitionError("activation_history_changed_while_quiesced")
        return boundary_digest

    def _reconstruct(self, journal_entries: Sequence[Mapping[str, Any]] | None = None) -> _Reconstructed:
        phase, outstanding, token = PHASES[0], None, None
        blocked, reason = False, None
        semantically_verified: list[str] = []
        latest_activation: Mapping[str, Any] | None = None
        latest_serving_session_id: str | None = None
        entries = journal_entries if journal_entries is not None else self.journal.entries()
        for entry in entries:
            status, entry_phase, evidence = entry["status"], entry["phase"], entry["evidence"]
            if status == "attempted":
                if blocked or outstanding or entry_phase != phase or evidence.get("attempted_stage") != PHASES[PHASES.index(phase)+1]:
                    raise TransitionError("journal_stage_order_invalid")
                outstanding = str(evidence["attempted_stage"])
            elif status == "completed":
                expected = PHASES[PHASES.index(phase)+1] if phase != PHASES[-1] else None
                if entry_phase != expected or (outstanding is not None and outstanding != entry_phase):
                    raise TransitionError("journal_stage_order_invalid")
                failure = self._completed_stage_evidence_error(entry_phase,
                    evidence, latest_activation,
                    token.get("observation") if isinstance(token, Mapping) else None)
                if failure is not None:
                    return _Reconstructed(entry_phase, True, failure, entry_phase, token,
                        tuple(semantically_verified[-128:]))
                semantically_verified.append(str(entry.get("entry_digest")))
                if entry_phase in {"b_activation_committed", "a_restoration_activation_committed"}:
                    latest_activation = evidence.get("activation")
                    latest_serving_session_id = None
                elif entry_phase in {"b_serving_bound", "restored_a_serving_bound"}:
                    session_value = evidence.get("session")
                    latest_serving_session_id = (session_value.get("session_id")
                        if isinstance(session_value, Mapping) and isinstance(session_value.get("session_id"), str) else None)
                elif entry_phase in {"b_epoch_resumed", "restored_a_epoch_resumed"}:
                    if (latest_serving_session_id is None
                            or evidence.get("verified_session_id") != latest_serving_session_id):
                        return _Reconstructed(entry_phase, True, "resumed_session_binding_mismatch", entry_phase, token,
                            tuple(semantically_verified[-128:]))
                phase, outstanding = entry_phase, None
                if entry_phase in {"a_quiesced", "b_quiesced"}:
                    recovered_token = recovered_quiescence_token(evidence)
                    if recovered_token is None:
                        return _Reconstructed(entry_phase, True, "quiescence_token_evidence_invalid",
                                              entry_phase, token,
                                              tuple(semantically_verified[-128:]))
                    # Operator ingress metadata is journal provenance, not part
                    # of the process-local quiescence capability. Reconstruct
                    # only the exact token originally issued by the gate.
                    token = recovered_token
                elif entry_phase in {"b_epoch_resumed", "restored_a_epoch_resumed"}:
                    token = None
            elif status == "effected":
                if outstanding != entry_phase or entry_phase not in EFFECTFUL or not evidence.get("subordinate_custody_verified"):
                    raise TransitionError("journal_effect_custody_invalid")
                phase, blocked, reason = entry_phase, True, "effected_completion_evidence_missing"
                outstanding = entry_phase
            elif status in {"failed", "interrupted"}:
                if evidence.get("failed_stage") != outstanding and evidence.get("interrupted_stage") != outstanding:
                    raise TransitionError("journal_failure_binding_invalid")
                blocked, reason = True, status
            else:
                raise TransitionError("journal_tamper")
        if outstanding is not None:
            blocked, reason = True, reason or "unresolved_attempt"
        if token is not None and not self.gate.verifies(token):
            blocked, reason = True, "live_quiescence_custody_mismatch"
        return _Reconstructed(phase, blocked, reason, outstanding, token,
            tuple(semantically_verified[-128:]))

    @property
    def phase(self) -> str:
        return self._state.phase

    def _approval_expected(self, target: str, approval: Mapping[str, Any], *,
                           prior_phase: str | None = None,
                           journal_entries: Sequence[Mapping[str, Any]] | None = None,
                           boundary_snapshot: Mapping[str, Any] | None = None,
                           ) -> Mapping[str, Any]:
        boundary = _plain(boundary_snapshot if boundary_snapshot is not None else self.history_snapshot())
        entries = list(journal_entries) if journal_entries is not None else self.journal.entries()
        return {"capability": CAPABILITY, "principal": PRINCIPAL,
                "protocol_id": self.protocol.value["protocol_id"],
                "protocol_digest": self.protocol.value["protocol_digest"],
                "transition_id": self.protocol.value["transition_id"], "requested_stage": target,
                "prior_phase": prior_phase if prior_phase is not None else self.phase,
                "journal_head_digest": entries[-1]["entry_digest"] if entries else "GENESIS",
                "installation_identity": self.protocol.value["installation_identity"],
                "predecessor_identity": self.protocol.value["predecessor_a"],
                "successor_identity": self.protocol.value["successor_b"],
                "restored_identity": self.protocol.value["restored_a"],
                "current_activation": boundary.get("current_activation"),
                "current_session": boundary.get("current_resident_serving_session"),
                "current_boundary": boundary,
                "correlation_id": approval.get("correlation_id"),
                "operation_identity": approval.get("operation_identity")}

    def plan_stage_admission(self, approval: Mapping[str, Any]) -> Mapping[str, Any]:
        """Inspect one supplied stage approval without selecting or admitting it.

        The approval digest is unkeyed.  A successful result means only that
        the supplied bytes are digest-consistent, current, and bound to the
        observed transition state; it does not authenticate the operator or
        authorize a transition effect.
        """
        supplied_stage = approval.get("requested_stage") if isinstance(approval, Mapping) else None
        supplied_digest = approval.get("approval_digest") if isinstance(approval, Mapping) else None
        base: dict[str, Any] = {
            "schema_version": "sentientos.resident_cognitive_transition_stage_admission_plan:v1",
            "effect_performed": False, "execution_allowed": False,
            "grants_authority": False, "approval_selected": False,
            "approval_minted": False, "operator_origin_authenticated": False,
            "operator_origin_posture": "not_authenticated_by_unkeyed_digest",
            "exact_operator_approval_evidence_read": False,
            "live_owner_revalidation_required": True, "read_only": True,
        }
        try:
            if not isinstance(approval, Mapping):
                raise TransitionError("stage_approval_invalid")
            self.protocol.verify()
            entries = self.journal.entries()
            reconstructed = self._reconstruct(entries)
            head = entries[-1]["entry_digest"] if entries else "GENESIS"
            base.update({"current_phase": reconstructed.phase, "journal_head_digest": head,
                         "requested_stage": supplied_stage, "approval_digest": supplied_digest})
            if reconstructed.blocked:
                raise TransitionError(reconstructed.reason or "transition_stage_admission_blocked")
            if reconstructed.phase == PHASES[-1]:
                raise TransitionError("experiment_already_complete")
            target = PHASES[PHASES.index(reconstructed.phase) + 1]
            if supplied_stage != target:
                raise TransitionError("stage_approval_binding_mismatch")
            boundary = _plain(self.history_snapshot())
            verify_stage_approval(
                approval,
                expected=self._approval_expected(target, approval,
                    prior_phase=reconstructed.phase, journal_entries=entries,
                    boundary_snapshot=boundary),
                observation_time=self.clock(),
                allow_synthetic_for_tests=self.allow_synthetic_approval_for_tests,
            )
            if (self.journal.entries() != list(entries)
                    or _plain(self.history_snapshot()) != boundary):
                raise TransitionError("transition_state_changed_during_stage_inspection")
        except TransitionError as exc:
            base.update({"status": "stage_admission_plan_unavailable", "reason": exc.code})
            return MappingProxyType(base)
        except Exception:
            base.update({"status": "stage_admission_plan_unavailable",
                         "reason": "transition_stage_inspection_failed"})
            return MappingProxyType(base)
        base.update({"status": "stage_approval_candidate_state_bound",
                     "approval_posture": "caller_supplied_digest_and_state_binding_valid",
                     "operator_origin_authenticated": False})
        return MappingProxyType(base)

    def advance(self, *, approval: Mapping[str, Any], evidence: Mapping[str, Any] | None = None,
                stage_execution_context: TransitionStageExecutionContext | None = None,
                operation_context: Mapping[str, Any] | None = None) -> Mapping[str, Any]:
        if os.name != "posix":
            raise TransitionError("model_transition_unsupported_platform")
        self.protocol.verify()
        self._state = self._reconstruct()
        if self._state.blocked:
            raise TransitionError("failed_or_unresolved_stage_replay_forbidden")
        if self.phase == PHASES[-1]:
            raise TransitionError("experiment_already_complete")
        current = self.phase
        target = PHASES[PHASES.index(current) + 1]
        verify_stage_approval(approval, expected=self._approval_expected(target, approval),
                              observation_time=self.clock(), allow_synthetic_for_tests=self.allow_synthetic_approval_for_tests)
        supplied = dict(evidence or {})
        context = dict(operation_context or {})
        if context and (set(context) != {"request_id", "request_digest"}
                        or not all(isinstance(value, str) and value for value in context.values())):
            raise TransitionError("transition_operation_context_invalid")
        # Publish an attempt before any stage can mutate runtime state. This
        # makes a crash between a non-effectful handoff and its completion
        # distinguishable from a request that was never admitted.
        self.journal.append(current, {"attempted_stage": target,
                                      "approval_digest": approval["approval_digest"],
                                      **({"operator_request": context} if context else {})}, status="attempted")
        completion_published = False
        try:
            if target in {"a_quiesced", "b_quiesced"}:
                timeout_seconds = float(supplied.pop("timeout_seconds", 5))
                initial_boundary = (self.protocol.value[
                    "initial_history_boundary"] if current == PHASES[0]
                    and target == "a_quiesced" else None)
                supplied = dict(self.gate.quiesce(
                    timeout_seconds=timeout_seconds,
                    observation=supplied,
                    observation_resolver=self.history_snapshot,
                    expected_observation=initial_boundary))
            elif target in {"b_epoch_resumed", "restored_a_epoch_resumed"}:
                if self._state.token is None or not self.gate.verifies(self._state.token):
                    raise TransitionError("resume_without_verified_live_quiescence")
                expected_identity = (self.protocol.value["successor_b"] if target == "b_epoch_resumed"
                                     else self.protocol.value["restored_a"])
                session = self.slot.current_controller.current_session()
                if session is None or _plain(session.binding["observed_loaded_model_identity"]) != _plain(expected_identity):
                    raise TransitionError("resume_serving_identity_mismatch")
                self.gate.resume(self._state.token)
                supplied.update({"verified_session_id": session.session_id})
            elif target == "b_activation_committed":
                if self.operations is None: raise TransitionError("transition_operations_required")
                boundary_digest = self._verify_pre_activation_history_boundary(
                    required_quiescence_phase="a_quiesced")
                supplied.update(_plain(self.operations.activate_successor(stage_execution_context)))
                supplied["pre_activation_history_boundary_digest"] = boundary_digest
            elif target == "b_serving_bound":
                if self.operations is None: raise TransitionError("transition_operations_required")
                activation = next(entry["evidence"]["activation"] for entry in reversed(self.journal.entries())
                                  if entry["status"] == "completed" and entry["phase"] == "b_activation_committed")
                supplied.update(_plain(self.operations.serve_successor(activation)))
            elif target == "a_restoration_activation_committed":
                if self.operations is None: raise TransitionError("transition_operations_required")
                boundary_digest = self._verify_pre_activation_history_boundary(
                    required_quiescence_phase="b_quiesced")
                supplied.update(_plain(self.operations.activate_restored_predecessor(stage_execution_context)))
                supplied["pre_activation_history_boundary_digest"] = boundary_digest
            elif target == "restored_a_serving_bound":
                if self.operations is None: raise TransitionError("transition_operations_required")
                activation = next(entry["evidence"]["activation"] for entry in reversed(self.journal.entries())
                                  if entry["status"] == "completed" and entry["phase"] == "a_restoration_activation_committed")
                supplied.update(_plain(self.operations.serve_restored_predecessor(activation)))
            if target in {"b_epoch_observed", "post_restoration_observed"}:
                verifier = getattr(self.operations, "verify_transition_observation", None)
                if not callable(verifier):
                    raise TransitionError("transition_observation_verifier_unavailable")
                verifier(target, supplied)
            if context:
                supplied["operator_request"] = context
            entry = self.journal.append(target, supplied)
            completion_published = True
            self._state = self._reconstruct()
            return MappingProxyType({"prior_phase": current, "phase": target,
                                     "journal_head": entry["entry_digest"], "advanced_one_stage": True})
        except Exception as exc:
            # A completed journal row is the durable commit point. Do not
            # append a contradictory failure if a later in-memory refresh
            # fails; restart recovery will reconstruct from that completion.
            if not completion_published:
                self.journal.append(current, {"failed_stage": target,
                                              "error": getattr(exc, "code", type(exc).__name__),
                                              **({"operator_request": context} if context else {})}, status="failed")
                self._state = self._reconstruct()
            raise

    def health(self) -> Mapping[str, Any]:
        self._state = self._reconstruct()
        entries = self.journal.entries()
        status = "interrupted" if self._state.blocked else "complete" if self.phase == PHASES[-1] else "in_progress"
        return MappingProxyType({"schema_version": "sentientos.resident_cognitive_model_transition_health:v1",
                                 "status": status, "phase": self.phase, "reason": self._state.reason,
                                 "outstanding_stage": self._state.outstanding_stage,
                                 "replay_forbidden": self._state.blocked,
                                 "quiesced": self.gate.quiesced,
                                 "journal_head": entries[-1]["entry_digest"] if entries else "GENESIS",
                                 "semantically_verified_stage_entry_digests": list(
                                     self._state.semantically_verified_stage_entry_digests),
                                 "read_only": True})
