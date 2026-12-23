"""Read-only evidence preflight for experimental cross-context lesson exposure."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Mapping, Sequence
from typing import Any


_SCHEMA = "sentientos.durable_learning_cross_context_transfer_preflight:v1"
_CANDIDATE_PACKET_SCHEMA = (
    "sentientos.durable_learning_cross_context_transfer_candidate_packet:v1"
)
_CANDIDATE_PROJECTION_SCHEMA = (
    "sentientos.durable_learning_cross_context_transfer_candidate_projection:v1"
)
_SHA256 = re.compile(r"sha256:[0-9a-f]{64}\Z")
_CONTEXT_ID = re.compile(r"ctx_[0-9a-f]{64}\Z")
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")
_EVIDENCE_TYPES = {
    "source_record",
    "source_qualification",
    "target_task",
    "model_identity",
    "target_probe_set",
    "prior_probe_exposure",
    "prompt_projection",
    "implementation_revision",
    "source_to_target_transfer",
    "transfer_candidate_projection",
}

_FORBIDDEN_PROJECTION_FIELDS = frozenset({
    "answerkey", "answervalues", "targetanswer", "targetanswers",
    "targetoutput", "targetoutputs", "expectedoutput", "heldoutanswer",
    "heldoutanswers", "heldoutoutput", "heldoutoutputs", "rawresponse",
    "rawcompletion",
})


def _canonical(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False,
    ).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _is_digest(value: Any) -> bool:
    return isinstance(value, str) and _SHA256.fullmatch(value) is not None


def _is_identifier(value: Any) -> bool:
    return isinstance(value, str) and _IDENTIFIER.fullmatch(value) is not None


def _verify_ref(
    reference: Mapping[str, Any],
    *,
    expected_type: str,
    expected_bindings: Mapping[str, Any],
    evidence_verifier: Callable[..., Mapping[str, Any]],
) -> dict[str, str]:
    fields = {"evidence_id", "evidence_digest", "evidence_type"}
    if (
        not isinstance(reference, Mapping)
        or set(reference) != fields
        or reference.get("evidence_type") != expected_type
        or expected_type not in _EVIDENCE_TYPES
        or not _is_identifier(reference.get("evidence_id"))
        or not _is_digest(reference.get("evidence_digest"))
    ):
        raise ValueError("cross_context_transfer_evidence_reference_invalid")
    proof = evidence_verifier(
        evidence_ref=dict(reference),
        expected_bindings=dict(expected_bindings),
    )
    if (
        not isinstance(proof, Mapping)
        or set(proof) != {"evidence_id", "evidence_digest", "verified", "bindings"}
        or proof.get("evidence_id") != reference["evidence_id"]
        or proof.get("evidence_digest") != reference["evidence_digest"]
        or proof.get("verified") is not True
        or proof.get("bindings") != dict(expected_bindings)
    ):
        raise ValueError("cross_context_transfer_evidence_unverified")
    return dict(reference)


def make_durable_learning_cross_context_transfer_preflight(
    *,
    source_record: Mapping[str, Any],
    target_task: Mapping[str, Any],
    source_qualification_refs: Sequence[Mapping[str, Any]],
    source_to_target_transfer_ref: Mapping[str, Any] | None,
    model_identity_ref: Mapping[str, Any],
    target_probe_set: Mapping[str, Any],
    prior_probe_exposure: Mapping[str, Any],
    prompt_projection_digest: str,
    prompt_projection_ref: Mapping[str, Any],
    implementation_revision_digest: str,
    implementation_revision_ref: Mapping[str, Any],
    evidence_verifier: Callable[..., Mapping[str, Any]],
) -> dict[str, Any]:
    """Bind a source lesson and fresh target as an answer-free candidate.

    The callback must independently verify each referenced artifact and return
    its exact expected bindings. This function neither qualifies transfer nor
    makes the candidate visible to ordinary retrieval.
    """
    source_fields = {
        "record_id", "record_digest", "source_task_digest", "task_family_id",
        "recurrence_context_id", "recurrence_context_status",
        "active_model_identity_digest", "evidence_ref",
    }
    target_fields = {
        "task_digest", "task_family_id", "recurrence_context_id",
        "recurrence_context_status", "active_model_identity_digest",
        "evidence_ref",
    }
    if (
        not isinstance(source_record, Mapping)
        or set(source_record) != source_fields
        or not isinstance(target_task, Mapping)
        or set(target_task) != target_fields
        or not isinstance(source_qualification_refs, Sequence)
        or isinstance(source_qualification_refs, (str, bytes))
        or not source_qualification_refs
        or not callable(evidence_verifier)
        or not isinstance(target_probe_set, Mapping)
        or set(target_probe_set) != {"input_digests", "commitment_digest", "evidence_ref"}
        or not isinstance(prior_probe_exposure, Mapping)
        or set(prior_probe_exposure) != {"input_digests", "inventory_digest", "evidence_ref"}
        or not _is_digest(prompt_projection_digest)
        or not _is_digest(implementation_revision_digest)
    ):
        raise ValueError("cross_context_transfer_preflight_input_invalid")

    source = dict(source_record)
    target = dict(target_task)
    for key in ("record_digest", "source_task_digest", "active_model_identity_digest"):
        if not _is_digest(source[key]):
            raise ValueError("cross_context_transfer_source_record_invalid")
    if (
        not _is_identifier(source["record_id"])
        or not _is_identifier(source["task_family_id"])
        or not isinstance(source["recurrence_context_id"], str)
        or _CONTEXT_ID.fullmatch(source["recurrence_context_id"]) is None
        or source["recurrence_context_status"] != "stable"
    ):
        raise ValueError("cross_context_transfer_source_record_invalid")
    for key in ("task_digest", "active_model_identity_digest"):
        if not _is_digest(target[key]):
            raise ValueError("cross_context_transfer_target_task_invalid")
    if (
        not _is_identifier(target["task_family_id"])
        or not isinstance(target["recurrence_context_id"], str)
        or _CONTEXT_ID.fullmatch(target["recurrence_context_id"]) is None
        or target["recurrence_context_status"] != "stable"
    ):
        raise ValueError("cross_context_transfer_target_task_invalid")
    if source["recurrence_context_id"] == target["recurrence_context_id"]:
        raise ValueError("cross_context_transfer_contexts_not_distinct")
    if source["source_task_digest"] == target["task_digest"]:
        raise ValueError("cross_context_transfer_target_not_fresh")
    if source["active_model_identity_digest"] != target["active_model_identity_digest"]:
        raise ValueError("cross_context_transfer_model_identity_drift")
    model_digest = source["active_model_identity_digest"]

    source_ref = _verify_ref(
        source["evidence_ref"], expected_type="source_record",
        expected_bindings={
            "record_id": source["record_id"],
            "record_digest": source["record_digest"],
            "source_task_digest": source["source_task_digest"],
            "task_family_id": source["task_family_id"],
            "recurrence_context_id": source["recurrence_context_id"],
            "active_model_identity_digest": model_digest,
        },
        evidence_verifier=evidence_verifier,
    )
    qualification_refs = []
    qualification_ids = set()
    for ref in source_qualification_refs:
        verified = _verify_ref(
            ref, expected_type="source_qualification",
            expected_bindings={
                "record_id": source["record_id"],
                "record_digest": source["record_digest"],
                "source_task_digest": source["source_task_digest"],
                "task_family_id": source["task_family_id"],
                "recurrence_context_id": source["recurrence_context_id"],
                "active_model_identity_digest": model_digest,
            },
            evidence_verifier=evidence_verifier,
        )
        identity = (verified["evidence_id"], verified["evidence_digest"])
        if identity in qualification_ids:
            raise ValueError("cross_context_transfer_qualification_duplicate")
        qualification_ids.add(identity)
        qualification_refs.append(verified)
    target_ref = _verify_ref(
        target["evidence_ref"], expected_type="target_task",
        expected_bindings={
            "task_digest": target["task_digest"],
            "task_family_id": target["task_family_id"],
            "recurrence_context_id": target["recurrence_context_id"],
            "active_model_identity_digest": model_digest,
        },
        evidence_verifier=evidence_verifier,
    )
    model_ref = _verify_ref(
        model_identity_ref, expected_type="model_identity",
        expected_bindings={"active_model_identity_digest": model_digest},
        evidence_verifier=evidence_verifier,
    )

    target_digests = target_probe_set["input_digests"]
    prior_digests = prior_probe_exposure["input_digests"]
    if (
        not isinstance(target_digests, Sequence)
        or isinstance(target_digests, (str, bytes))
        or not 1 <= len(target_digests) <= 100_000
        or any(not _is_digest(item) for item in target_digests)
        or len(set(target_digests)) != len(target_digests)
        or not isinstance(prior_digests, Sequence)
        or isinstance(prior_digests, (str, bytes))
        or not 1 <= len(prior_digests) <= 1_000_000
        or any(not _is_digest(item) for item in prior_digests)
        or len(set(prior_digests)) != len(prior_digests)
    ):
        raise ValueError("cross_context_transfer_probe_inventory_invalid")
    target_digests = list(target_digests)
    prior_digests = list(prior_digests)
    target_commitment = _digest(target_digests)
    prior_inventory_digest = _digest(prior_digests)
    if (
        target_probe_set["commitment_digest"] != target_commitment
        or prior_probe_exposure["inventory_digest"] != prior_inventory_digest
    ):
        raise ValueError("cross_context_transfer_probe_commitment_mismatch")
    if source["source_task_digest"] not in prior_digests:
        raise ValueError("cross_context_transfer_prior_source_missing")
    if target["task_digest"] in prior_digests:
        raise ValueError("cross_context_transfer_target_previously_exposed")
    if source["source_task_digest"] in target_digests or set(target_digests) & set(prior_digests):
        raise ValueError("cross_context_transfer_probe_overlap")

    target_probe_ref = _verify_ref(
        target_probe_set["evidence_ref"], expected_type="target_probe_set",
        expected_bindings={
            "target_task_digest": target["task_digest"],
            "target_task_family_id": target["task_family_id"],
            "target_recurrence_context_id": target["recurrence_context_id"],
            "target_probe_commitment_digest": target_commitment,
            "target_probe_count": len(target_digests),
        },
        evidence_verifier=evidence_verifier,
    )
    prior_ref = _verify_ref(
        prior_probe_exposure["evidence_ref"], expected_type="prior_probe_exposure",
        expected_bindings={
            "prior_inventory_digest": prior_inventory_digest,
            "prior_probe_count": len(prior_digests),
        },
        evidence_verifier=evidence_verifier,
    )
    projection_ref = _verify_ref(
        prompt_projection_ref, expected_type="prompt_projection",
        expected_bindings={
            "projection_digest": prompt_projection_digest,
            "target_task_digest": target["task_digest"],
            "active_model_identity_digest": model_digest,
        },
        evidence_verifier=evidence_verifier,
    )
    revision_ref = _verify_ref(
        implementation_revision_ref, expected_type="implementation_revision",
        expected_bindings={"implementation_revision_digest": implementation_revision_digest},
        evidence_verifier=evidence_verifier,
    )

    transfer_ref = None
    if source["task_family_id"] != target["task_family_id"] and source_to_target_transfer_ref is None:
        raise ValueError("cross_context_transfer_family_evidence_missing")
    if source_to_target_transfer_ref is not None:
        transfer_ref = _verify_ref(
            source_to_target_transfer_ref, expected_type="source_to_target_transfer",
            expected_bindings={
                "source_record_digest": source["record_digest"],
                "source_task_family_id": source["task_family_id"],
                "target_task_digest": target["task_digest"],
                "target_task_family_id": target["task_family_id"],
                "source_recurrence_context_id": source["recurrence_context_id"],
                "target_recurrence_context_id": target["recurrence_context_id"],
                "active_model_identity_digest": model_digest,
                "independent_score_required": True,
                "answer_key_sealed": True,
            },
            evidence_verifier=evidence_verifier,
        )

    semantic = {
        "schema_version": _SCHEMA,
        "source_record_ref": source_ref,
        "source_task_digest": source["source_task_digest"],
        "source_task_family_id": source["task_family_id"],
        "source_recurrence_context_id": source["recurrence_context_id"],
        "source_recurrence_context_status": source["recurrence_context_status"],
        "source_qualification_refs": qualification_refs,
        "target_task_ref": target_ref,
        "target_task_digest": target["task_digest"],
        "target_task_family_id": target["task_family_id"],
        "target_recurrence_context_id": target["recurrence_context_id"],
        "target_recurrence_context_status": target["recurrence_context_status"],
        "active_model_identity_digest": model_digest,
        "active_model_identity_ref": model_ref,
        "source_to_target_transfer_ref": transfer_ref,
        "target_probe_input_digests": target_digests,
        "target_probe_commitment_digest": target_commitment,
        "prior_probe_exposure_ref": prior_ref,
        "prior_probe_exposure_inventory_digest": prior_inventory_digest,
        "input_overlap_verified": True,
        "prompt_projection_digest": prompt_projection_digest,
        "prompt_projection_ref": projection_ref,
        "implementation_revision_digest": implementation_revision_digest,
        "implementation_revision_ref": revision_ref,
        "historical_candidate_only": True,
        "current_truth": False,
        "authority": False,
        "does_not_qualify_transfer": True,
        "model_invocation_performed": False,
        "ordinary_memory_writeback_performed": False,
        "answer_values_included": False,
    }
    preflight_digest = _digest(semantic)
    preflight_id = "devexp-cross-context-transfer-preflight-" + preflight_digest[7:31]
    return {**semantic, "preflight_id": preflight_id, "preflight_digest": preflight_digest}


def verify_durable_learning_cross_context_transfer_preflight(
    *,
    preflight: Mapping[str, Any],
    source_record: Mapping[str, Any],
    target_task: Mapping[str, Any],
    source_qualification_refs: Sequence[Mapping[str, Any]],
    source_to_target_transfer_ref: Mapping[str, Any] | None,
    model_identity_ref: Mapping[str, Any],
    target_probe_set: Mapping[str, Any],
    prior_probe_exposure: Mapping[str, Any],
    prompt_projection_digest: str,
    prompt_projection_ref: Mapping[str, Any],
    implementation_revision_digest: str,
    implementation_revision_ref: Mapping[str, Any],
    evidence_verifier: Callable[..., Mapping[str, Any]],
) -> dict[str, Any]:
    expected = make_durable_learning_cross_context_transfer_preflight(
        source_record=source_record,
        target_task=target_task,
        source_qualification_refs=source_qualification_refs,
        source_to_target_transfer_ref=source_to_target_transfer_ref,
        model_identity_ref=model_identity_ref,
        target_probe_set=target_probe_set,
        prior_probe_exposure=prior_probe_exposure,
        prompt_projection_digest=prompt_projection_digest,
        prompt_projection_ref=prompt_projection_ref,
        implementation_revision_digest=implementation_revision_digest,
        implementation_revision_ref=implementation_revision_ref,
        evidence_verifier=evidence_verifier,
    )
    if not isinstance(preflight, Mapping) or dict(preflight) != expected:
        raise ValueError("cross_context_transfer_preflight_mismatch")
    return {
        "schema_version": (
            "sentientos.durable_learning_cross_context_transfer_preflight_verification:v1"
        ),
        "preflight_id": expected["preflight_id"],
        "preflight_digest": expected["preflight_digest"],
        "external_evidence_reverified": True,
        "model_invocation_performed": False,
        "ordinary_memory_writeback_performed": False,
        "answer_key_accessed": False,
        "authority": False,
    }


def _contains_forbidden_projection_field(value: Any) -> bool:
    if isinstance(value, Mapping):
        for key, item in value.items():
            if (
                isinstance(key, str)
                and "".join(character for character in key.casefold()
                    if character.isalnum()) in _FORBIDDEN_PROJECTION_FIELDS
            ) or _contains_forbidden_projection_field(item):
                return True
    elif isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        return any(_contains_forbidden_projection_field(item) for item in value)
    return False


def make_durable_learning_cross_context_transfer_candidate_packet(
    *,
    preflight: Mapping[str, Any],
    source_record: Mapping[str, Any],
    target_task: Mapping[str, Any],
    source_qualification_refs: Sequence[Mapping[str, Any]],
    model_identity_ref: Mapping[str, Any],
    target_probe_set: Mapping[str, Any],
    prior_probe_exposure: Mapping[str, Any],
    candidate_projection: Mapping[str, Any],
    candidate_projection_ref: Mapping[str, Any],
    evidence_verifier: Callable[..., Mapping[str, Any]],
) -> dict[str, Any]:
    """Build a non-authoritative packet for a separately reviewed transfer trial.

    The source projection must be bound to the exact source record and target
    by a distinct evidence receipt. This creates data only: it does not expose
    the packet through ordinary retrieval, invoke a model, qualify transfer,
    persist memory, or grant execution authority.
    """
    projection_fields = {
        "schema_version",
        "source_record_digest",
        "source_task_digest",
        "source_task_family_id",
        "source_recurrence_context_id",
        "candidate_content",
    }
    if (
        not isinstance(preflight, Mapping)
        or not isinstance(source_record, Mapping)
        or not isinstance(target_task, Mapping)
        or not isinstance(candidate_projection, Mapping)
        or set(candidate_projection) != projection_fields
        or candidate_projection.get("schema_version")
        != _CANDIDATE_PROJECTION_SCHEMA
    ):
        raise ValueError("cross_context_transfer_candidate_projection_invalid")

    projection = dict(candidate_projection)
    content = projection["candidate_content"]
    if (
        projection["source_record_digest"] != source_record.get("record_digest")
        or projection["source_task_digest"] != source_record.get("source_task_digest")
        or projection["source_task_family_id"] != source_record.get("task_family_id")
        or projection["source_recurrence_context_id"]
        != source_record.get("recurrence_context_id")
        or not isinstance(content, (Mapping, str))
    ):
        raise ValueError("cross_context_transfer_candidate_projection_invalid")

    try:
        projection_bytes = _canonical(projection)
    except (TypeError, ValueError, RecursionError) as exc:
        raise ValueError(
            "cross_context_transfer_candidate_projection_invalid"
        ) from exc
    if (
        not projection_bytes
        or len(projection_bytes) > 32_768
        or _contains_forbidden_projection_field(content)
    ):
        raise ValueError("cross_context_transfer_candidate_projection_invalid")
    projection_digest = "sha256:" + hashlib.sha256(projection_bytes).hexdigest()

    transfer_ref = preflight.get("source_to_target_transfer_ref")
    prompt_ref = preflight.get("prompt_projection_ref")
    revision_digest = preflight.get("implementation_revision_digest")
    revision_ref = preflight.get("implementation_revision_ref")
    if (
        (transfer_ref is not None and not isinstance(transfer_ref, Mapping))
        or not isinstance(prompt_ref, Mapping)
        or not isinstance(revision_digest, str)
        or not isinstance(revision_ref, Mapping)
    ):
        raise ValueError("cross_context_transfer_candidate_projection_invalid")

    verified_preflight = verify_durable_learning_cross_context_transfer_preflight(
        preflight=preflight,
        source_record=source_record,
        target_task=target_task,
        source_qualification_refs=source_qualification_refs,
        source_to_target_transfer_ref=transfer_ref,
        model_identity_ref=model_identity_ref,
        target_probe_set=target_probe_set,
        prior_probe_exposure=prior_probe_exposure,
        prompt_projection_digest=projection_digest,
        prompt_projection_ref=prompt_ref,
        implementation_revision_digest=revision_digest,
        implementation_revision_ref=revision_ref,
        evidence_verifier=evidence_verifier,
    )

    target_digest = target_task.get("task_digest")
    target_family = target_task.get("task_family_id")
    target_context = target_task.get("recurrence_context_id")
    model_digest = source_record.get("active_model_identity_digest")
    projection_ref = _verify_ref(
        candidate_projection_ref,
        expected_type="transfer_candidate_projection",
        expected_bindings={
            "projection_digest": projection_digest,
            "source_record_digest": source_record["record_digest"],
            "source_task_digest": source_record["source_task_digest"],
            "source_task_family_id": source_record["task_family_id"],
            "source_recurrence_context_id": source_record[
                "recurrence_context_id"
            ],
            "target_task_digest": target_digest,
            "target_task_family_id": target_family,
            "target_recurrence_context_id": target_context,
            "active_model_identity_digest": model_digest,
            "source_projection_verified": True,
            "answer_values_included": False,
        },
        evidence_verifier=evidence_verifier,
    )

    semantic = {
        "schema_version": _CANDIDATE_PACKET_SCHEMA,
        "preflight_id": verified_preflight["preflight_id"],
        "preflight_digest": verified_preflight["preflight_digest"],
        "candidate_projection_ref": projection_ref,
        "candidate_projection": projection,
        "source_record_digest": source_record["record_digest"],
        "source_task_digest": source_record["source_task_digest"],
        "source_task_family_id": source_record["task_family_id"],
        "source_recurrence_context_id": source_record[
            "recurrence_context_id"
        ],
        "target_task_digest": target_digest,
        "target_task_family_id": target_family,
        "target_recurrence_context_id": target_context,
        "active_model_identity_digest": model_digest,
        "candidate_only": True,
        "does_not_qualify_transfer": True,
        "current_truth": False,
        "authority": False,
        "model_invocation_performed": False,
        "ordinary_memory_writeback_performed": False,
        "answer_values_included": False,
    }
    packet_digest = _digest(semantic)
    packet_id = "devexp-transfer-candidate-packet-" + packet_digest[7:31]
    return {
        **semantic,
        "packet_id": packet_id,
        "packet_digest": packet_digest,
    }


def verify_durable_learning_cross_context_transfer_candidate_packet(
    *,
    packet: Mapping[str, Any],
    preflight: Mapping[str, Any],
    source_record: Mapping[str, Any],
    target_task: Mapping[str, Any],
    source_qualification_refs: Sequence[Mapping[str, Any]],
    model_identity_ref: Mapping[str, Any],
    target_probe_set: Mapping[str, Any],
    prior_probe_exposure: Mapping[str, Any],
    evidence_verifier: Callable[..., Mapping[str, Any]],
) -> dict[str, Any]:
    """Rebuild and verify a candidate packet against its preflight inputs."""
    if not isinstance(packet, Mapping):
        raise ValueError("cross_context_transfer_candidate_packet_invalid")
    candidate_projection = packet.get("candidate_projection")
    candidate_projection_ref = packet.get("candidate_projection_ref")
    if (
        not isinstance(candidate_projection, Mapping)
        or not isinstance(candidate_projection_ref, Mapping)
    ):
        raise ValueError("cross_context_transfer_candidate_packet_invalid")
    expected = make_durable_learning_cross_context_transfer_candidate_packet(
        preflight=preflight,
        source_record=source_record,
        target_task=target_task,
        source_qualification_refs=source_qualification_refs,
        model_identity_ref=model_identity_ref,
        target_probe_set=target_probe_set,
        prior_probe_exposure=prior_probe_exposure,
        candidate_projection=candidate_projection,
        candidate_projection_ref=candidate_projection_ref,
        evidence_verifier=evidence_verifier,
    )
    if dict(packet) != expected:
        raise ValueError("cross_context_transfer_candidate_packet_mismatch")
    return {
        "schema_version": (
            "sentientos.durable_learning_cross_context_transfer_candidate_packet_verification:v1"
        ),
        "packet_id": expected["packet_id"],
        "packet_digest": expected["packet_digest"],
        "preflight_id": expected["preflight_id"],
        "preflight_digest": expected["preflight_digest"],
        "external_evidence_reverified": True,
        "model_invocation_performed": False,
        "ordinary_memory_writeback_performed": False,
        "answer_key_accessed": False,
        "authority": False,
    }
