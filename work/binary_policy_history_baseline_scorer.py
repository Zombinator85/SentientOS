"""Trusted scoring operations for the four-arm binary-policy baseline.

Feedback signing and generation-close signing must run in the isolated oracle
domain. The module still does not create or own an OS boundary; a custodian
must bind each returned packet to authenticated process and runner receipts.
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from tools.score_boolean_procedure_cycle_independent import (
    PROGRAM_RESPONSE_SCHEMA,
    TEXT_MODULO_CANDIDATE_GRAMMAR,
    audit_text_length_modulo_minimum_depth,
    boolean_procedure_task_digest,
    create_boolean_procedure_score_attestation,
    _reference_answer,
    score_boolean_procedure_cycle_program,
    score_boolean_procedure_cycle_qualification,
    score_boolean_procedure_cycle_task,
    verify_boolean_procedure_score_attestation,
)
from sentientos.experimental_binary_feedback_acquisition import (
    QUERY_POLICY_FIRST_SPLIT,
    QUERY_POLICY_MAX_ENTROPY,
    apply_binary_output_match_feedback,
    select_binary_output_match_query,
)
from work.binary_policy_history_selection import (
    binary_policy_procedure_archive_digest,
    select_binary_query_policy_from_verified_history,
    verify_binary_query_policy_history_selection,
)


SCHEMA = "sentientos.binary_policy_history_baseline_score:v4"
ARMS = ("no-history", "static-relevant", "cumulative-relevant",
    "irrelevant-history")
GENERATIONS = 3
TASKS_PER_GENERATION = 6
REQUIRED_DEPTHS = (1, 2, 3)
DEPTHS_PER_GENERATION = 2
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")
CLOSE_SCHEMA = "sentientos.binary_policy_history_baseline_generation_close:v4"
CLOSE_ATTESTATION_SCHEMA = (
    "sentientos.binary_policy_history_baseline_close_attestation:v4")
CLOSE_PACKET_SCHEMA = (
    "sentientos.binary_policy_history_baseline_close_packet:v4")
SOURCE_CLOSE_SCHEMA = (
    "sentientos.binary_policy_history_baseline_source_close:v1")
SOURCE_CLOSE_ATTESTATION_SCHEMA = (
    "sentientos.binary_policy_history_baseline_source_close_attestation:v1")
SOURCE_CLOSE_PACKET_SCHEMA = (
    "sentientos.binary_policy_history_baseline_source_close_packet:v1")
SOURCE_QUERY_POLICIES = (QUERY_POLICY_MAX_ENTROPY,
    QUERY_POLICY_FIRST_SPLIT)
FEEDBACK_RECEIPT_SCHEMA = (
    "sentientos.binary_policy_history_feedback_receipt:v1")
FEEDBACK_ATTESTATION_SCHEMA = (
    "sentientos.binary_policy_history_feedback_attestation:v1")
FEEDBACK_EVIDENCE_TYPE = "binary_output_match_feedback_ledger"
FEEDBACK_BINDING_FIELDS = frozenset({
    "task_digest", "task_family_id", "policy_selection_receipt_digest",
    "procedure_archive_digest", "sequence_index", "query_digest",
    "candidate_digest_set_digest", "probe_pool_digest", "selected_probe_id",
    "selected_probe_input_digest", "target_output_matches_prediction",
    "binary_feedback_label_count", "target_output_value_accessed", "authority",
})

TARGET_FAMILY_BY_GENERATION = (
    ("baseline-target-length-modulo-13-v1", "text_length_modulo", 13),
    ("baseline-target-length-modulo-14-v1", "text_length_modulo", 14),
    ("baseline-target-length-modulo-15-v1", "text_length_modulo", 15),
)
SOURCE_FAMILY_BY_KIND = (
    ("baseline-source-text-length-modulo-16-v1",
        "text_length_modulo", "related_source"),
    ("baseline-source-sequence-second-token-contains-v1",
        "sequence_second_token_contains_literal", "negative_control"),
)
SOURCE_MODULUS_BY_FAMILY = {
    SOURCE_FAMILY_BY_KIND[0][0]: 16,
}
_PRESERVED_TARGET_FAMILY_IDS = {
    "baseline-target-contains-v1", "baseline-target-starts-v1",
    "baseline-target-ends-v1"}
_PRESERVED_SOURCE_FAMILY_IDS = {
    "baseline-source-character-parity-v1",
    "baseline-source-first-token-literal-v1",
    "baseline-source-last-token-literal-v1"}
_FAMILY_WITNESS_LITERAL = "sentientos-family-witness"
_FAMILY_WITNESS_INPUTS = tuple(value for length in range(25)
    for value in ("x" * length, _FAMILY_WITNESS_LITERAL + "x" * length))


class BaselineScoreError(ValueError):
    """The private roster or runner responses violate the scoring contract."""


def baseline_query_task_profile_digest(*, task: Mapping[str, Any]) -> str:
    """Return the planned transferable profile for text Boolean tasks.

    The profile deliberately excludes task-family labels, private programs,
    recurrence nonces, probe contents, and nominal program depth. It binds the
    shared text grammar and acquisition-example count so strategy records from
    source and target tasks have a common, inspectable transfer scope.
    """
    rows = task.get("probe_rows") if isinstance(task, Mapping) else None
    input_type = task.get("input_type") if isinstance(task, Mapping) else None
    if (not isinstance(rows, list)
            or input_type not in {"text", "sequence_text"}
            or sum(isinstance(row, Mapping)
                and row.get("role") == "acquisition" for row in rows) < 1):
        raise BaselineScoreError("baseline_task_profile_input_invalid")
    acquisition_count = sum(isinstance(row, Mapping)
        and row.get("role") == "acquisition" for row in rows)
    return _digest({"schema_version":
            "sentientos.binary_policy_history_query_task_profile:v1",
        "input_domain_class": "text_or_sequence_text",
        "grammar_id": "sentientos.binary_policy_history_query_policy_profile:v2",
        "acquisition_probe_count": acquisition_count})


def build_binary_policy_history_empty_history_selection(*,
        candidates: Sequence[Mapping[str, Any]],
        acquisition_probe_pool: Sequence[Mapping[str, Any]], task: Mapping[str, Any],
        freeze_digest: str, default_strategy_id: str,
        max_program_evaluations: int = 65_536
        ) -> tuple[dict[str, Any], dict[str, Any], Any, Any]:
    """Replay a no-history query selection bound to one frozen baseline.

    This path is for paired source acquisition and the explicit no-history
    arm. It cannot manufacture prior outcomes; nonempty history needs the
    separate sealed history-ledger verifier.
    """
    if (not _is_digest(freeze_digest)
            or default_strategy_id not in {
                QUERY_POLICY_FIRST_SPLIT, QUERY_POLICY_MAX_ENTROPY}
            or type(max_program_evaluations) is not int
            or max_program_evaluations < 1):
        raise BaselineScoreError("baseline_empty_history_selection_invalid")
    profile_digest = baseline_query_task_profile_digest(task=task)
    archive_digest = binary_policy_procedure_archive_digest(candidates)
    empty_history_profile_scope = _digest({"schema_version":
        "sentientos.binary_policy_history_empty_profile_scope:v1",
        "freeze_digest": freeze_digest})
    revisions = {strategy_id: _digest({
        "schema_version":
            "sentientos.binary_policy_history_query_strategy_revision:v1",
        "strategy_id": strategy_id,
        "implementation": "sentientos.experimental_binary_feedback_acquisition",
    }) for strategy_id in (QUERY_POLICY_FIRST_SPLIT, QUERY_POLICY_MAX_ENTROPY)}
    empty_inventory = {
        "evidence_id": "baseline-empty-history-" + freeze_digest[7:31],
        "evidence_digest": _digest({"freeze_digest": freeze_digest,
            "task_profile_digest": profile_digest,
            "history_record_count": 0}),
        "evidence_type": "frozen_strategy_outcome_inventory",
    }
    selection_inputs = {
        "candidates": list(candidates),
        "probe_pool": list(acquisition_probe_pool),
        "task_profile_digest": profile_digest,
        "strategy_revision_digests": revisions,
        "history_records": [],
        "history_task_profile_digests": [empty_history_profile_scope],
        "history_inventory_evidence_ref": empty_inventory,
        "default_strategy_id": default_strategy_id,
        "minimum_observations_per_strategy": 2,
        "max_program_evaluations": max_program_evaluations,
    }

    inventory_bindings = {
        "history_inventory_digest": _digest([]),
        "history_record_count": 0,
        "task_profile_digest": profile_digest,
        "history_task_profile_digests": [empty_history_profile_scope],
        "procedure_archive_digest": archive_digest,
        "strategy_revision_digests": revisions,
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
    }

    def verify_inventory(*, evidence_ref: Mapping[str, Any],
            expected_bindings: Mapping[str, Any]) -> dict[str, Any]:
        if (dict(evidence_ref) != empty_inventory
                or dict(expected_bindings) != inventory_bindings):
            return {}
        return {"evidence_id": empty_inventory["evidence_id"],
            "evidence_digest": empty_inventory["evidence_digest"],
            "verified": True, "bindings": inventory_bindings}

    def reject_outcome(*, evidence_ref: Mapping[str, Any],
            expected_bindings: Mapping[str, Any]) -> dict[str, Any]:
        return {}

    selection = select_binary_query_policy_from_verified_history(
        **selection_inputs, history_inventory_verifier=verify_inventory,
        outcome_evidence_verifier=reject_outcome)
    return selection, selection_inputs, verify_inventory, reject_outcome


def _is_digest(value: Any) -> bool:
    return isinstance(value, str) and _DIGEST.fullmatch(value) is not None


def create_binary_policy_history_feedback_receipt(*, bindings: Mapping[str, Any],
        protocol_digest: str, scorer_software_digest: str,
        signing_key_id: str, signer: Callable[[bytes], bytes]
        ) -> dict[str, Any]:
    """Sign one oracle-computed match bit bound to its acquisition query.

    Call only after the oracle validates the selection and query against the
    frozen task. The signed packet contains the one authorized Boolean label,
    never the raw target output or held-out answers.
    """
    checked = dict(bindings) if isinstance(bindings, Mapping) else {}
    if (set(checked) != FEEDBACK_BINDING_FIELDS
            or any(not _is_digest(checked.get(name)) for name in (
                "task_digest", "policy_selection_receipt_digest",
                "procedure_archive_digest", "query_digest",
                "candidate_digest_set_digest", "probe_pool_digest",
                "selected_probe_input_digest"))
            or not isinstance(checked.get("task_family_id"), str)
            or not checked["task_family_id"]
            or not isinstance(checked.get("selected_probe_id"), str)
            or not checked["selected_probe_id"]
            or type(checked.get("sequence_index")) is not int
            or checked["sequence_index"] < 0
            or type(checked.get("target_output_matches_prediction")) is not bool
            or checked.get("binary_feedback_label_count") != 1
            or checked.get("target_output_value_accessed") is not False
            or checked.get("authority") is not False
            or not _is_digest(protocol_digest)
            or not _is_digest(scorer_software_digest)
            or not isinstance(signing_key_id, str)
            or _ID.fullmatch(signing_key_id) is None
            or not callable(signer)):
        raise BaselineScoreError("baseline_feedback_receipt_input_invalid")
    semantic = {"schema_version": FEEDBACK_RECEIPT_SCHEMA,
        "bindings": checked, "protocol_digest": protocol_digest,
        "scorer_software_digest": scorer_software_digest,
        "signing_key_id": signing_key_id,
        "evidence_type": FEEDBACK_EVIDENCE_TYPE}
    evidence_digest = _digest(semantic)
    payload = {"schema_version": FEEDBACK_ATTESTATION_SCHEMA,
        "evidence_digest": evidence_digest,
        "protocol_digest": protocol_digest,
        "scorer_software_digest": scorer_software_digest,
        "signing_key_id": signing_key_id, "authority": False}
    try:
        signature = signer(_canonical(payload))
    except Exception as exc:
        raise BaselineScoreError("baseline_feedback_signing_failed") from exc
    if not isinstance(signature, bytes) or len(signature) != 64:
        raise BaselineScoreError("baseline_feedback_signature_invalid")
    return {**semantic, "evidence_id": "feedback-" + evidence_digest[7:31],
        "evidence_digest": evidence_digest,
        "attestation": {**payload,
            "signature": base64.b64encode(signature).decode("ascii")}}


def verify_binary_policy_history_feedback_receipt(*, evidence_ref: Mapping[str, Any],
        expected_bindings: Mapping[str, Any], receipt: Mapping[str, Any],
        protocol_digest: str, scorer_software_digest: str,
        signing_key_id: str, public_key: bytes) -> dict[str, Any]:
    """Verify signed binary feedback against every acquisition-loop binding."""
    try:
        if (not isinstance(evidence_ref, Mapping)
                or set(evidence_ref) != {"evidence_id", "evidence_digest",
                    "evidence_type"}
                or not isinstance(receipt, Mapping)
                or set(receipt) != {"schema_version", "bindings",
                    "protocol_digest", "scorer_software_digest",
                    "signing_key_id", "evidence_type", "evidence_id",
                    "evidence_digest", "attestation"}
                or not isinstance(expected_bindings, Mapping)
                or set(expected_bindings) != FEEDBACK_BINDING_FIELDS
                or receipt["schema_version"] != FEEDBACK_RECEIPT_SCHEMA
                or receipt["bindings"] != dict(expected_bindings)
                or receipt["protocol_digest"] != protocol_digest
                or receipt["scorer_software_digest"] != scorer_software_digest
                or receipt["signing_key_id"] != signing_key_id
                or receipt["evidence_type"] != FEEDBACK_EVIDENCE_TYPE
                or evidence_ref != {"evidence_id": receipt["evidence_id"],
                    "evidence_digest": receipt["evidence_digest"],
                    "evidence_type": FEEDBACK_EVIDENCE_TYPE}
                or not isinstance(public_key, bytes) or len(public_key) != 32):
            raise BaselineScoreError("baseline_feedback_receipt_binding_invalid")
        semantic = {key: receipt[key] for key in (
            "schema_version", "bindings", "protocol_digest",
            "scorer_software_digest", "signing_key_id", "evidence_type")}
        digest = _digest(semantic)
        if (receipt["evidence_digest"] != digest
                or receipt["evidence_id"] != "feedback-" + digest[7:31]):
            raise BaselineScoreError("baseline_feedback_receipt_digest_invalid")
        attestation = receipt["attestation"]
        expected_payload = {"schema_version": FEEDBACK_ATTESTATION_SCHEMA,
            "evidence_digest": digest, "protocol_digest": protocol_digest,
            "scorer_software_digest": scorer_software_digest,
            "signing_key_id": signing_key_id, "authority": False}
        if (not isinstance(attestation, Mapping)
                or set(attestation) != set(expected_payload) | {"signature"}
                or any(attestation.get(key) != value
                    for key, value in expected_payload.items())):
            raise BaselineScoreError("baseline_feedback_attestation_invalid")
        signature = base64.b64decode(attestation["signature"], validate=True)
        Ed25519PublicKey.from_public_bytes(public_key).verify(
            signature, _canonical(expected_payload))
    except (InvalidSignature, ValueError, TypeError, KeyError) as exc:
        raise BaselineScoreError("baseline_feedback_receipt_unverified") from exc
    return {"evidence_id": receipt["evidence_id"],
        "evidence_digest": receipt["evidence_digest"], "verified": True,
        "bindings": dict(expected_bindings)}


def create_binary_policy_history_feedback_response(*, task: Mapping[str, Any],
        task_digest: str, task_family_id: str,
        candidates: Sequence[Mapping[str, Any]],
        acquisition_probe_pool: Sequence[Mapping[str, Any]],
        query: Mapping[str, Any], selected_query_policy_id: str,
        policy_selection_receipt_digest: str, sequence_index: int,
        selection_receipt: Mapping[str, Any],
        selection_inputs: Mapping[str, Any],
        history_inventory_verifier: Callable[..., Mapping[str, Any]],
        outcome_evidence_verifier: Callable[..., Mapping[str, Any]],
        protocol_digest: str, scorer_software_digest: str,
        signing_key_id: str, signer: Callable[[bytes], bytes],
        prior_feedback_packets: Sequence[Mapping[str, Any]] = (),
        public_key: bytes | None = None
        ) -> dict[str, Any]:
    """Replay an answer-free selection and query, then sign one match bit.

    ``selection_inputs`` is plain JSON data. Verifier callbacks are supplied
    by the trusted oracle process and are never serialized into a request.
    """
    if (not isinstance(task, Mapping)
            or boolean_procedure_task_digest(task=task) != task_digest
            or task.get("task_family_id") != task_family_id
            or not _is_digest(policy_selection_receipt_digest)
            or not isinstance(selection_receipt, Mapping)
            or not isinstance(selection_inputs, Mapping)
            or type(sequence_index) is not int or sequence_index < 0
            or not isinstance(prior_feedback_packets, Sequence)
            or isinstance(prior_feedback_packets, (str, bytes))
            or len(prior_feedback_packets) != sequence_index
            or (sequence_index > 0 and (not isinstance(public_key, bytes)
                or len(public_key) != 32))
            or selected_query_policy_id not in {
                QUERY_POLICY_FIRST_SPLIT, QUERY_POLICY_MAX_ENTROPY}
            or not callable(history_inventory_verifier)
            or not callable(outcome_evidence_verifier)):
        raise BaselineScoreError("baseline_feedback_query_scope_invalid")
    required_selection_fields = {"candidates", "probe_pool",
        "task_profile_digest", "strategy_revision_digests",
        "history_records", "history_task_profile_digests",
        "history_inventory_evidence_ref"}
    optional_selection_fields = {"default_strategy_id",
        "minimum_observations_per_strategy", "max_program_evaluations",
        "history_procedure_archive_digests"}
    if (not required_selection_fields <= set(selection_inputs)
            or not set(selection_inputs)
                <= required_selection_fields | optional_selection_fields
            or selection_inputs.get("candidates") != list(candidates)
            or selection_inputs.get("probe_pool") != list(
                acquisition_probe_pool)):
        raise BaselineScoreError("baseline_feedback_selection_scope_invalid")
    try:
        _canonical(dict(selection_inputs))
        _canonical(dict(selection_receipt))
    except (TypeError, ValueError) as exc:
        raise BaselineScoreError(
            "baseline_feedback_selection_scope_invalid") from exc
    try:
        selection_proof = verify_binary_query_policy_history_selection(
            selection_receipt=selection_receipt,
            **dict(selection_inputs),
            history_inventory_verifier=history_inventory_verifier,
            outcome_evidence_verifier=outcome_evidence_verifier)
    except (TypeError, ValueError) as exc:
        raise BaselineScoreError(
            "baseline_feedback_selection_replay_failed") from exc
    if (selection_proof.get("history_selection_replayed") is not True
            or selection_proof.get("query_policy_binding_replayed") is not True
            or selection_proof.get("selection_receipt_digest")
                != policy_selection_receipt_digest
            or selection_receipt.get("selected_strategy_id")
                != selected_query_policy_id):
        raise BaselineScoreError("baseline_feedback_selection_replay_mismatch")
    try:
        archive_digest = binary_policy_procedure_archive_digest(candidates)
        replay_candidates = list(candidates)
        replay_probes = list(acquisition_probe_pool)
        for index, prior_packet in enumerate(prior_feedback_packets):
            if (not isinstance(prior_packet, Mapping)
                    or set(prior_packet) != {"schema_version", "feedback",
                        "receipt", "raw_target_output_released", "authority"}
                    or prior_packet.get("schema_version") !=
                        "sentientos.binary_policy_history_oracle_feedback:v1"
                    or prior_packet.get("raw_target_output_released") is not False
                    or prior_packet.get("authority") is not False):
                raise BaselineScoreError(
                    "baseline_feedback_prior_packet_invalid")
            feedback = prior_packet.get("feedback")
            receipt = prior_packet.get("receipt")
            if (not isinstance(feedback, Mapping)
                    or set(feedback) != {"target_output_matches_prediction",
                        "evidence_ref"}
                    or type(feedback.get("target_output_matches_prediction"))
                        is not bool):
                raise BaselineScoreError(
                    "baseline_feedback_prior_packet_invalid")
            prior_query = select_binary_output_match_query(
                candidates=replay_candidates, probe_pool=replay_probes,
                query_policy_id=selected_query_policy_id)
            if prior_query.get("status") != "query_selected":
                raise BaselineScoreError(
                    "baseline_feedback_prior_query_not_selected")
            expected_bindings = {
                "task_digest": task_digest,
                "task_family_id": task_family_id,
                "policy_selection_receipt_digest":
                    policy_selection_receipt_digest,
                "procedure_archive_digest": archive_digest,
                "sequence_index": index,
                "query_digest": prior_query["query_digest"],
                "candidate_digest_set_digest":
                    prior_query["candidate_digest_set_digest"],
                "probe_pool_digest": prior_query["probe_pool_digest"],
                "selected_probe_id": prior_query["selected_probe_id"],
                "selected_probe_input_digest":
                    prior_query["selected_probe_input_digest"],
                "target_output_matches_prediction":
                    feedback["target_output_matches_prediction"],
                "binary_feedback_label_count": 1,
                "target_output_value_accessed": False,
                "authority": False,
            }
            verify_binary_policy_history_feedback_receipt(
                evidence_ref=feedback.get("evidence_ref"),
                expected_bindings=expected_bindings, receipt=receipt,
                protocol_digest=protocol_digest,
                scorer_software_digest=scorer_software_digest,
                signing_key_id=signing_key_id, public_key=public_key)
            update = apply_binary_output_match_feedback(
                query=prior_query, candidates=replay_candidates,
                probe_pool=replay_probes,
                target_output_matches_prediction=(
                    feedback["target_output_matches_prediction"]))
            survivors = set(update["survivor_candidate_digests"])
            replay_candidates = [row for row in replay_candidates
                if row.get("candidate_digest") in survivors]
            replay_probes = [row for row in replay_probes
                if row.get("probe_id") != prior_query["selected_probe_id"]]
        expected_query = select_binary_output_match_query(
            candidates=replay_candidates, probe_pool=replay_probes,
            query_policy_id=selected_query_policy_id)
    except BaselineScoreError:
        raise
    except (TypeError, ValueError) as exc:
        raise BaselineScoreError("baseline_feedback_query_replay_failed") from exc
    if not isinstance(query, Mapping) or dict(query) != expected_query:
        raise BaselineScoreError("baseline_feedback_query_replay_mismatch")
    if query.get("status") != "query_selected":
        raise BaselineScoreError("baseline_feedback_query_not_selected")
    selected_probe = next((row for row in acquisition_probe_pool
        if row.get("probe_id") == query.get("selected_probe_id")), None)
    if not isinstance(selected_probe, Mapping):
        raise BaselineScoreError("baseline_feedback_probe_missing")
    try:
        target_output_matches_prediction = (
            _digest(_reference_answer(task, selected_probe["input"]))
            == query["predicted_output_digest"])
    except (KeyError, TypeError, ValueError) as exc:
        raise BaselineScoreError("baseline_feedback_target_evaluation_failed") from exc
    bindings = {
        "task_digest": task_digest,
        "task_family_id": task_family_id,
        "policy_selection_receipt_digest": policy_selection_receipt_digest,
        "procedure_archive_digest": archive_digest,
        "sequence_index": sequence_index,
        "query_digest": query["query_digest"],
        "candidate_digest_set_digest": query["candidate_digest_set_digest"],
        "probe_pool_digest": query["probe_pool_digest"],
        "selected_probe_id": query["selected_probe_id"],
        "selected_probe_input_digest": query["selected_probe_input_digest"],
        "target_output_matches_prediction": target_output_matches_prediction,
        "binary_feedback_label_count": 1,
        "target_output_value_accessed": False,
        "authority": False,
    }
    receipt = create_binary_policy_history_feedback_receipt(
        bindings=bindings, protocol_digest=protocol_digest,
        scorer_software_digest=scorer_software_digest,
        signing_key_id=signing_key_id, signer=signer)
    return {"schema_version":
            "sentientos.binary_policy_history_oracle_feedback:v1",
        "feedback": {"target_output_matches_prediction":
                target_output_matches_prediction,
            "evidence_ref": {"evidence_id": receipt["evidence_id"],
                "evidence_digest": receipt["evidence_digest"],
                "evidence_type": receipt["evidence_type"]}},
        "receipt": receipt, "raw_target_output_released": False,
        "authority": False}


def baseline_target_family_definitions() -> list[dict[str, Any]]:
    """Return pinned semantic witnesses for the three target-family templates.

    Families are parameterized text predicates, not arbitrary cohort labels.
    Their template functions are evaluated on shared answer-free witness
    inputs by the reference interpreter; the returned records bind the exact
    witness inputs and outputs without revealing any cohort answers.
    """
    definitions = []
    signatures = []
    prior_programs = [
        [{"op": "text_contains_literal", "value": _FAMILY_WITNESS_LITERAL}],
        [{"op": "text_starts_with_literal", "value": _FAMILY_WITNESS_LITERAL}],
        [{"op": "text_ends_with_literal", "value": _FAMILY_WITNESS_LITERAL}],
        [{"op": "text_length_parity", "parity": 0}],
        [{"op": "text_length_parity", "parity": 1}],
        *[[{"op": "text_length_modulo", "modulus": modulus,
            "residue": residue}]
            for modulus in range(3, 13) for residue in range(modulus)],
    ]
    prior_signatures = {tuple(_reference_answer({"program": program}, value)
        for value in _FAMILY_WITNESS_INPUTS) for program in prior_programs}
    for family_id, terminal_op, modulus in TARGET_FAMILY_BY_GENERATION:
        program = [{"op": terminal_op, "modulus": modulus, "residue": 0}]
        signature = tuple(_reference_answer({"program": program}, value)
            for value in _FAMILY_WITNESS_INPUTS)
        signatures.append(signature)
        definitions.append({
            "task_family_id": family_id,
            "terminal_operation": terminal_op,
            "modulus": modulus,
            "witness_digest": _digest({
                "family_id": family_id,
                "terminal_operation": terminal_op,
                "modulus": modulus,
                "witness_inputs": list(_FAMILY_WITNESS_INPUTS),
                "witness_outputs": list(signature),
            }),
        })
    if (len(set(signatures)) != len(TARGET_FAMILY_BY_GENERATION)
            or set(signatures) & prior_signatures):
        raise BaselineScoreError(
            "baseline_score_target_family_witnesses_not_distinct")
    return definitions


def baseline_source_family_definitions() -> list[dict[str, Any]]:
    """Return finite, answer-free witnesses for v4 source families."""
    text_inputs = _FAMILY_WITNESS_INPUTS
    sequence_inputs = ([], ["m"], ["x"], ["x", "x"],
        ["m", "x"], ["x", "m"], ["x", "x", "m"],
        ["m", "x", "x"], ["x", "m", "x"], ["x", "x", "x"],
        [_FAMILY_WITNESS_LITERAL], [_FAMILY_WITNESS_LITERAL, "x"],
        ["x", _FAMILY_WITNESS_LITERAL],
        [_FAMILY_WITNESS_LITERAL, "x", "x"],
        ["x", _FAMILY_WITNESS_LITERAL, "x"],
        ["x", "x", _FAMILY_WITNESS_LITERAL])
    specs = []
    definitions = []
    for family_id, operation, role in SOURCE_FAMILY_BY_KIND:
        if operation == "text_length_modulo":
            modulus = SOURCE_MODULUS_BY_FAMILY[family_id]
            program = [{"op": operation, "modulus": modulus, "residue": 0}]
            inputs = text_inputs
            parameters = {"modulus": modulus, "residue": 0}
        elif operation == "sequence_second_token_contains_literal":
            program = [
                {"op": "sequence_rotate_left", "amount": 1},
                {"op": "sequence_first_contains_literal",
                    "value": _FAMILY_WITNESS_LITERAL},
            ]
            inputs = sequence_inputs
            parameters = {"rotation": 1,
                "predicate": "sequence_first_contains_literal",
                "value": _FAMILY_WITNESS_LITERAL}
        else:
            program = [{"op": operation, "parity": 0}]
            inputs = sequence_inputs
            parameters = {"parity": 0}
        signature = tuple(_reference_answer({"program": program}, value)
            for value in inputs)
        specs.append((family_id, operation, role, parameters, inputs, signature))
        definitions.append({"task_family_id": family_id,
            "terminal_operation": operation, "role": role,
            **parameters, "witness_digest": _digest({
                "family_id": family_id, "operation": operation,
                "role": role, "parameters": parameters,
                "witness_inputs": list(inputs),
                "witness_outputs": list(signature)})})

    old_text_programs = [
        [{"op": "text_contains_literal", "value": _FAMILY_WITNESS_LITERAL}],
        [{"op": "text_starts_with_literal", "value": _FAMILY_WITNESS_LITERAL}],
        [{"op": "text_ends_with_literal", "value": _FAMILY_WITNESS_LITERAL}],
        [{"op": "text_length_parity", "parity": 0}],
        [{"op": "text_length_parity", "parity": 1}],
        *[[{"op": "text_length_modulo", "modulus": modulus,
            "residue": residue}]
            for modulus in range(3, 16)
            for residue in range(modulus)],
    ]
    old_text_signatures = {tuple(_reference_answer({"program": program}, value)
        for value in text_inputs) for program in old_text_programs}
    old_sequence_programs = [
        [{"op": "sequence_contains_literal", "value": _FAMILY_WITNESS_LITERAL}],
        [{"op": "sequence_first_contains_literal", "value": "m"}],
        [{"op": "sequence_last_contains_literal", "value": "m"}],
        [{"op": "sequence_length_parity", "parity": 0}],
        [{"op": "sequence_length_parity", "parity": 1}],
        [{"op": "sequence_rotate_left", "amount": -1},
            {"op": "sequence_first_contains_literal",
                "value": _FAMILY_WITNESS_LITERAL}],
        [{"op": "sequence_reverse"},
            {"op": "sequence_first_contains_literal",
                "value": _FAMILY_WITNESS_LITERAL}],
    ]
    old_sequence_signatures = {tuple(_reference_answer({"program": program},
        value) for value in sequence_inputs) for program in old_sequence_programs}
    signatures = [row[-1] for row in specs]
    old_overlap = any(signature in (old_text_signatures
            if row[1] == "text_length_modulo" else old_sequence_signatures)
        for row, signature in zip(specs, signatures))
    if (len(set(signatures)) != len(signatures) or old_overlap
            or any(row[0] in _PRESERVED_SOURCE_FAMILY_IDS
                for row in specs)):
        raise BaselineScoreError(
            "baseline_score_source_family_witnesses_not_distinct")
    if any(family_id in _PRESERVED_TARGET_FAMILY_IDS
            for family_id, _, _, _, _, _ in specs):
        raise BaselineScoreError(
            "baseline_score_source_family_id_overlaps_preserved_target")
    return definitions


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _validated_baseline_tasks(*, cohort: Mapping[str, Any]
        ) -> list[dict[str, Any]]:
    expected_cohort = {"schema_version", "cohort_id", "protocol_digest",
        "literal_vocabulary",
        "target_family_definitions", "tasks"}
    expected_family_definitions = baseline_target_family_definitions()
    if (not isinstance(cohort, Mapping) or set(cohort) != expected_cohort
            or cohort.get("schema_version")
                != "sentientos.binary_policy_history_baseline_cohort:v4"
            or not isinstance(cohort.get("cohort_id"), str)
            or not cohort["cohort_id"]
            or not isinstance(cohort.get("protocol_digest"), str)
            or _DIGEST.fullmatch(cohort["protocol_digest"]) is None
            or cohort.get("target_family_definitions")
                != expected_family_definitions
            or not isinstance(cohort.get("tasks"), list)
            or not isinstance(cohort.get("literal_vocabulary"), list)
            or not cohort["literal_vocabulary"]
            or len(cohort["literal_vocabulary"]) > 16
            or len(cohort["tasks"]) != GENERATIONS * TASKS_PER_GENERATION):
        raise BaselineScoreError("baseline_score_input_invalid")

    tasks: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    seen_contexts: set[str] = set()
    seen_inputs: set[str] = set()
    family_ids_by_generation: dict[int, set[str]] = {
        generation: set() for generation in range(GENERATIONS)}
    depth_counts = {generation: {depth: 0 for depth in REQUIRED_DEPTHS}
        for generation in range(GENERATIONS)}
    for index, raw_task in enumerate(cohort["tasks"]):
        if not isinstance(raw_task, Mapping):
            raise BaselineScoreError("baseline_score_task_invalid")
        task = dict(raw_task)
        generation = index // TASKS_PER_GENERATION
        task_id = task.get("task_id")
        context_id = task.get("recurrence_context_id")
        family_id = task.get("task_family_id")
        try:
            boolean_procedure_task_digest(task=task)
        except (TypeError, ValueError) as exc:
            raise BaselineScoreError("baseline_score_task_invalid") from exc
        try:
            depth = audit_text_length_modulo_minimum_depth(task=task,
                literal_vocabulary=cohort.get("literal_vocabulary", []))
        except (TypeError, ValueError) as exc:
            raise BaselineScoreError(
                "baseline_score_task_depth_or_identity_invalid") from exc
        if (not isinstance(task_id, str) or task_id in seen_ids
                or not isinstance(context_id, str)
                or context_id in seen_contexts
                or not isinstance(family_id, str)
                or _ID.fullmatch(family_id) is None
                or depth.get("minimum_depth_verified") is not True
                or depth.get("candidate_grammar_id")
                    != TEXT_MODULO_CANDIDATE_GRAMMAR
                or task.get("input_type") != "text"
                or len(task.get("program", [])) not in REQUIRED_DEPTHS):
            raise BaselineScoreError("baseline_score_task_depth_or_identity_invalid")
        expected_family_id, expected_terminal_op, expected_modulus = (
            TARGET_FAMILY_BY_GENERATION[generation])
        terminal_op = task["program"][-1].get("op")
        if (family_id != expected_family_id
                or terminal_op != expected_terminal_op
                or task["program"][-1].get("modulus") != expected_modulus):
            raise BaselineScoreError(
                "baseline_score_target_family_semantics_invalid")
        family_ids_by_generation[generation].add(family_id)
        actual_depth = len(task["program"])
        if actual_depth not in depth_counts[generation]:
            raise BaselineScoreError("baseline_score_task_depth_invalid")
        depth_counts[generation][actual_depth] += 1
        seen_ids.add(task_id)
        seen_contexts.add(context_id)
        for row in task["probe_rows"]:
            input_digest = _digest({"input_type": task["input_type"],
                "input": row["input"]})
            if input_digest in seen_inputs:
                raise BaselineScoreError("baseline_score_cross_task_input_overlap")
            seen_inputs.add(input_digest)
        tasks.append(task)

    expected_depth_counts = {depth: DEPTHS_PER_GENERATION
        for depth in REQUIRED_DEPTHS}
    if any(counts != expected_depth_counts
            for counts in depth_counts.values()):
        raise BaselineScoreError("baseline_score_depth_balance_invalid")
    if (any(len(family_ids) != 1
            for family_ids in family_ids_by_generation.values())
            or len({next(iter(family_ids))
                for family_ids in family_ids_by_generation.values()})
                != GENERATIONS):
        raise BaselineScoreError("baseline_score_target_family_contract_invalid")

    return tasks


def _check_inputs(*, cohort: Mapping[str, Any],
        responses_by_arm: Mapping[str, Sequence[Mapping[str, Any]]]
        ) -> tuple[list[dict[str, Any]], dict[str, list[Mapping[str, Any]]]]:
    tasks = _validated_baseline_tasks(cohort=cohort)
    if (not isinstance(responses_by_arm, Mapping)
            or set(responses_by_arm) != set(ARMS)):
        raise BaselineScoreError("baseline_score_input_invalid")
    responses: dict[str, list[Mapping[str, Any]]] = {}
    for arm in ARMS:
        values = responses_by_arm[arm]
        if (not isinstance(values, Sequence)
                or isinstance(values, (str, bytes, bytearray))
                or len(values) != len(tasks)
                or any(not isinstance(value, Mapping) for value in values)):
            raise BaselineScoreError("baseline_score_response_roster_invalid")
        responses[arm] = list(values)
    return tasks, responses


def close_baseline_generation(*, cohort: Mapping[str, Any],
        generation_index: int,
        program_responses_by_arm: Mapping[
            str, Mapping[str, Mapping[str, Any]]],
        policy_selection_receipt_digests_by_arm: Mapping[
            str, Mapping[str, str]],
        acquisition_receipt_digests_by_arm: Mapping[
            str, Mapping[str, str]],
        selected_query_policy_ids_by_arm: Mapping[
            str, Mapping[str, str]],
        protocol_digest: str, scorer_software_digest: str,
        signing_key_id: str, signer: Callable[[bytes], bytes]) -> dict[str, Any]:
    """Close one complete four-arm generation behind a qualification barrier.

    Responses are candidate-program packets keyed by the exact frozen task
    digest. The function records qualification for every task in every arm
    before any held-out scoring call. It scores only qualified candidates and
    retains failed or abstaining tasks as explicit null held-out results in an
    answer-free signed generation close. The caller must run this in the
    isolated oracle domain; this function does not create or own that boundary.
    """
    tasks = _validated_baseline_tasks(cohort=cohort)
    if (type(generation_index) is not int
            or not 0 <= generation_index < GENERATIONS
            or not isinstance(program_responses_by_arm, Mapping)
            or set(program_responses_by_arm) != set(ARMS)
            or not isinstance(policy_selection_receipt_digests_by_arm, Mapping)
            or set(policy_selection_receipt_digests_by_arm) != set(ARMS)
            or not isinstance(acquisition_receipt_digests_by_arm, Mapping)
            or set(acquisition_receipt_digests_by_arm) != set(ARMS)
            or not isinstance(selected_query_policy_ids_by_arm, Mapping)
            or set(selected_query_policy_ids_by_arm) != set(ARMS)
            or not isinstance(protocol_digest, str)
            or _DIGEST.fullmatch(protocol_digest) is None
            or protocol_digest != cohort["protocol_digest"]
            or not isinstance(scorer_software_digest, str)
            or _DIGEST.fullmatch(scorer_software_digest) is None
            or not isinstance(signing_key_id, str)
            or _ID.fullmatch(signing_key_id) is None
            or not callable(signer)):
        raise BaselineScoreError("baseline_generation_close_input_invalid")

    start = generation_index * TASKS_PER_GENERATION
    generation_tasks = tasks[start:start + TASKS_PER_GENERATION]
    task_by_digest = {boolean_procedure_task_digest(task=task): task
        for task in generation_tasks}
    if len(task_by_digest) != TASKS_PER_GENERATION:
        raise BaselineScoreError("baseline_generation_close_roster_invalid")

    checked_selection_digests: dict[str, dict[str, str]] = {}
    checked_acquisition_digests: dict[str, dict[str, str]] = {}
    checked_selected_policies: dict[str, dict[str, str]] = {}
    for arm in ARMS:
        raw_digests = policy_selection_receipt_digests_by_arm[arm]
        raw_acquisition_digests = acquisition_receipt_digests_by_arm[arm]
        raw_policies = selected_query_policy_ids_by_arm[arm]
        if (not isinstance(raw_digests, Mapping)
                or set(raw_digests) != set(task_by_digest)
                or not isinstance(raw_acquisition_digests, Mapping)
                or set(raw_acquisition_digests) != set(task_by_digest)
                or not isinstance(raw_policies, Mapping)
                or set(raw_policies) != set(task_by_digest)
                or any(not _is_digest(value) for value in raw_digests.values())
                or any(not _is_digest(value)
                    for value in raw_acquisition_digests.values())
                or any(value not in {QUERY_POLICY_FIRST_SPLIT,
                    QUERY_POLICY_MAX_ENTROPY} for value in raw_policies.values())):
            raise BaselineScoreError(
                "baseline_generation_close_selection_bindings_invalid")
        checked_selection_digests[arm] = dict(raw_digests)
        checked_acquisition_digests[arm] = dict(raw_acquisition_digests)
        checked_selected_policies[arm] = dict(raw_policies)

    responses: dict[str, dict[str, Mapping[str, Any]]] = {}
    for arm in ARMS:
        arm_responses = program_responses_by_arm[arm]
        if (not isinstance(arm_responses, Mapping)
                or set(arm_responses) != set(task_by_digest)
                or any(not isinstance(response, Mapping)
                    for response in arm_responses.values())):
            raise BaselineScoreError(
                "baseline_generation_close_responses_incomplete")
        responses[arm] = dict(arm_responses)

    # Establish the complete qualification record before any held-out call.
    # Failed/abstaining tasks remain in the generation close and do not expose
    # held-out answers to the qualification-failing candidate.
    qualifications: dict[str, dict[str, dict[str, Any]]] = {
        arm: {} for arm in ARMS}
    for arm in ARMS:
        for task_digest, task in task_by_digest.items():
            try:
                qualification = score_boolean_procedure_cycle_qualification(
                    task=task, response=responses[arm][task_digest])
            except (TypeError, ValueError) as exc:
                raise BaselineScoreError(
                    "baseline_generation_close_response_invalid") from exc
            qualifications[arm][task_digest] = qualification

    score_packets: dict[str, dict[str, dict[str, Any]]] = {
        arm: {} for arm in ARMS}
    for arm in ARMS:
        for task_digest, task in task_by_digest.items():
            response = responses[arm][task_digest]
            qualification = qualifications[arm][task_digest]
            if qualification["candidate_qualified"] is not True:
                score_packets[arm][task_digest] = {
                    "candidate_qualified": False,
                    "qualification": qualification,
                    "qualification_score_digest": qualification[
                        "score_digest"],
                    "score": None,
                    "score_attestation": None,
                }
                continue
            try:
                score = score_boolean_procedure_cycle_program(
                    task=task, response=response)
                if (score["candidate_qualified"] is not True
                        or score["task_digest"] != task_digest
                        or score["response_digest"]
                            != _digest(dict(response))):
                    raise BaselineScoreError(
                        "baseline_generation_close_score_binding_invalid")
                attestation = create_boolean_procedure_score_attestation(
                    protocol_digest=protocol_digest,
                    scorer_software_digest=scorer_software_digest,
                    signing_key_id=signing_key_id, score=score,
                    signer=signer)
            except (TypeError, ValueError) as exc:
                raise BaselineScoreError(
                    "baseline_generation_close_score_invalid") from exc
            score_packets[arm][task_digest] = {
                "candidate_qualified": True,
                "qualification": qualification,
                "score": score,
                "score_attestation": attestation,
                "qualification_score_digest": qualifications[arm][
                    task_digest]["score_digest"],
            }

    cohort_digest = _digest(cohort)
    semantic = {
        "schema_version": CLOSE_SCHEMA,
        "cohort_id": cohort["cohort_id"],
        "cohort_digest": cohort_digest,
        "protocol_digest": protocol_digest,
        "scorer_software_digest": scorer_software_digest,
        "signing_key_id": signing_key_id,
        "generation_index": generation_index,
        "task_digests_by_arm": {arm: sorted(task_by_digest)
            for arm in ARMS},
        "policy_selection_receipt_digests_by_arm": checked_selection_digests,
        "acquisition_receipt_digests_by_arm": checked_acquisition_digests,
        "selected_query_policy_ids_by_arm": checked_selected_policies,
        "qualification_score_digests_by_arm": {arm: {
            task_digest: qualifications[arm][task_digest]["score_digest"]
            for task_digest in sorted(task_by_digest)} for arm in ARMS},
        "qualification_status_by_arm": {arm: {
            task_digest: qualifications[arm][task_digest]["candidate_qualified"]
            for task_digest in sorted(task_by_digest)} for arm in ARMS},
        "score_digests_by_arm": {arm: {
            task_digest: (score_packets[arm][task_digest]["score"][
                "score_digest"] if score_packets[arm][task_digest]["score"]
                    is not None else None)
            for task_digest in sorted(task_by_digest)}
            for arm in ARMS},
        "qualification_barrier_complete": True,
        "all_candidates_qualified": all(
            qualifications[arm][task_digest]["candidate_qualified"]
            for arm in ARMS for task_digest in task_by_digest),
        "qualified_task_count_by_arm": {arm: sum(
            qualifications[arm][task_digest]["candidate_qualified"]
            for task_digest in task_by_digest) for arm in ARMS},
        "heldout_scoring_complete": True,
        "answer_values_recorded": False,
        "answer_values_revealed": False,
        "authority": False,
    }
    close = {**semantic, "close_digest": _digest(semantic)}
    attestation_payload = {
        "schema_version": CLOSE_ATTESTATION_SCHEMA,
        "cohort_digest": cohort_digest,
        "protocol_digest": protocol_digest,
        "scorer_software_digest": scorer_software_digest,
        "signing_key_id": signing_key_id,
        "generation_index": generation_index,
        "close_digest": close["close_digest"],
        "qualification_barrier_complete": True,
        "authority": False,
    }
    try:
        signature = signer(_canonical(attestation_payload))
    except Exception as exc:
        raise BaselineScoreError(
            "baseline_generation_close_signing_failed") from exc
    if not isinstance(signature, bytes) or len(signature) != 64:
        raise BaselineScoreError(
            "baseline_generation_close_signing_failed")
    close_attestation = {**attestation_payload,
        "signature": base64.urlsafe_b64encode(signature).decode(
            "ascii").rstrip("=")}
    packet_semantic = {
        "schema_version": CLOSE_PACKET_SCHEMA,
        "close_receipt": close,
        "close_attestation": close_attestation,
        "score_packets_by_arm": score_packets,
        "answer_values_revealed": False,
        "authority": False,
    }
    return {**packet_semantic, "packet_digest": _digest(packet_semantic)}


def close_binary_policy_history_source_roster(*, source_roster: Mapping[str, Any],
        candidate_archive: Mapping[str, Any], freeze_digest: str,
        program_responses_by_policy: Mapping[str, Mapping[str,
            Mapping[str, Any]]],
        selection_receipt_digests_by_policy: Mapping[str, Mapping[str, str]],
        acquisition_receipts_by_policy: Mapping[str, Mapping[str,
            Mapping[str, Any]]],
        protocol_digest: str, scorer_software_digest: str,
        signing_key_id: str, signer: Callable[[bytes], bytes]
        ) -> dict[str, Any]:
    """Independently close paired source acquisitions for both query policies.

    Every source task must have one completed acquisition under each policy.
    The oracle replays each fixed empty-history selection, verifies the
    selection digest supplied by the runner, scores qualification before
    opening any held-out rows, then scores only qualified candidates. Process
    costs remain a separately bound lifecycle ledger and are not inferred
    from these outcome rows.
    """
    if (not isinstance(source_roster, Mapping)
            or source_roster.get("schema_version") !=
                "sentientos.binary_policy_history_source_roster:v2"
            or not isinstance(source_roster.get("source_roster_id"), str)
            or not isinstance(source_roster.get("tasks"), list)
            or len(source_roster["tasks"]) != 14
            or not _is_digest(freeze_digest)
            or not isinstance(candidate_archive, Mapping)
            or not isinstance(candidate_archive.get("candidates"), list)
            or not isinstance(program_responses_by_policy, Mapping)
            or set(program_responses_by_policy) != set(SOURCE_QUERY_POLICIES)
            or not isinstance(selection_receipt_digests_by_policy, Mapping)
            or set(selection_receipt_digests_by_policy) !=
                set(SOURCE_QUERY_POLICIES)
            or not isinstance(acquisition_receipts_by_policy, Mapping)
            or set(acquisition_receipts_by_policy) != set(SOURCE_QUERY_POLICIES)
            or not _is_digest(protocol_digest)
            or not _is_digest(scorer_software_digest)
            or not isinstance(signing_key_id, str)
            or _ID.fullmatch(signing_key_id) is None
            or not callable(signer)):
        raise BaselineScoreError("baseline_source_close_input_invalid")

    tasks_by_digest: dict[str, Mapping[str, Any]] = {}
    for task in source_roster["tasks"]:
        try:
            task_digest = boolean_procedure_task_digest(task=task)
        except (TypeError, ValueError) as exc:
            raise BaselineScoreError(
                "baseline_source_close_task_invalid") from exc
        if task_digest in tasks_by_digest:
            raise BaselineScoreError("baseline_source_close_task_invalid")
        tasks_by_digest[task_digest] = task
    if len(tasks_by_digest) != 14:
        raise BaselineScoreError("baseline_source_close_task_invalid")

    checked_responses: dict[str, dict[str, Mapping[str, Any]]] = {}
    checked_selections: dict[str, dict[str, str]] = {}
    checked_acquisition_receipts: dict[str, dict[str, Mapping[str, Any]]] = {}
    selection_work_by_policy: dict[str, dict[str, int]] = {}
    for policy_id in SOURCE_QUERY_POLICIES:
        raw_responses = program_responses_by_policy[policy_id]
        raw_selections = selection_receipt_digests_by_policy[policy_id]
        raw_receipts = acquisition_receipts_by_policy[policy_id]
        if (not isinstance(raw_responses, Mapping)
                or set(raw_responses) != set(tasks_by_digest)
                or not isinstance(raw_selections, Mapping)
                or set(raw_selections) != set(tasks_by_digest)
                or not isinstance(raw_receipts, Mapping)
                or set(raw_receipts) != set(tasks_by_digest)):
            raise BaselineScoreError(
                "baseline_source_close_pairing_invalid")
        checked_responses[policy_id] = {}
        checked_selections[policy_id] = {}
        checked_acquisition_receipts[policy_id] = {}
        selection_work_by_policy[policy_id] = {}
        for task_digest, task in tasks_by_digest.items():
            response = raw_responses[task_digest]
            selection_digest = raw_selections[task_digest]
            if (not isinstance(response, Mapping)
                    or not _is_digest(selection_digest)):
                raise BaselineScoreError(
                    "baseline_source_close_response_invalid")
            candidates = [row for row in candidate_archive["candidates"]
                if isinstance(row, Mapping)
                and row.get("task_family_id") == task["task_family_id"]]
            probes = [{"probe_id": row["probe_id"], "input": row["input"]}
                for row in task["probe_rows"] if row.get("role") == "acquisition"]
            try:
                expected_selection, _, _, _ = (
                    build_binary_policy_history_empty_history_selection(
                        candidates=candidates, acquisition_probe_pool=probes,
                        task=task, freeze_digest=freeze_digest,
                        default_strategy_id=policy_id))
                receipt = raw_receipts[task_digest]
                qualification = score_boolean_procedure_cycle_qualification(
                    task=task, response=response)
            except (TypeError, ValueError, KeyError) as exc:
                raise BaselineScoreError(
                    "baseline_source_close_response_invalid") from exc
            if (selection_digest != expected_selection[
                    "selection_receipt_digest"]
                    or not isinstance(receipt, Mapping)
                    or set(receipt) != {"schema_version", "task_digest",
                        "task_family_id", "procedure_archive_digest",
                        "policy_selection_receipt_digest",
                        "selected_query_policy_id", "initial_candidate_count",
                        "final_candidate_count", "feedback_label_count",
                        "query_selection_program_probe_evaluations",
                        "feedback_filter_program_evaluations",
                        "remaining_probe_count", "feedback_records",
                        "response_digest", "candidate_program_digest",
                        "qualification_performed", "heldout_answers_accessed",
                        "target_output_values_accessed",
                        "persistent_write_performed", "authority",
                        "acquisition_digest"}
                    or receipt.get("schema_version") !=
                        "sentientos.binary_policy_history_task_acquisition:v1"
                    or receipt.get("task_digest") != task_digest
                    or receipt.get("task_family_id") != task["task_family_id"]
                    or receipt.get("procedure_archive_digest")
                        != binary_policy_procedure_archive_digest(candidates)
                    or receipt.get("policy_selection_receipt_digest")
                        != selection_digest
                    or receipt.get("selected_query_policy_id") != policy_id
                    or receipt.get("initial_candidate_count") != len(candidates)
                    or receipt.get("response_digest") != _digest(dict(response))
                    or receipt.get("candidate_program_digest") != (
                        _digest(response["candidate_program"])
                        if response.get("candidate_program") is not None else None)
                    or receipt.get("qualification_performed") is not False
                    or receipt.get("heldout_answers_accessed") is not False
                    or receipt.get("target_output_values_accessed") is not False
                    or receipt.get("persistent_write_performed") is not False
                    or receipt.get("authority") is not False
                    or receipt.get("acquisition_digest") != _digest({
                        key: value for key, value in receipt.items()
                        if key != "acquisition_digest"})
                    or any(type(receipt.get(field)) is not int
                        or receipt[field] < 0 for field in (
                            "final_candidate_count", "feedback_label_count",
                            "query_selection_program_probe_evaluations",
                            "feedback_filter_program_evaluations",
                            "remaining_probe_count"))
                    or not isinstance(receipt.get("feedback_records"), list)
                    or set(response) != {"schema_version", "task_digest",
                        "status", "candidate_program"}
                    or response.get("task_digest") != task_digest
                    or response.get("schema_version") != PROGRAM_RESPONSE_SCHEMA):
                raise BaselineScoreError(
                    "baseline_source_close_selection_binding_invalid")
            checked_responses[policy_id][task_digest] = dict(response)
            checked_selections[policy_id][task_digest] = selection_digest
            checked_acquisition_receipts[policy_id][task_digest] = dict(receipt)
            selection_work_by_policy[policy_id][task_digest] = expected_selection[
                "selection_work_units"]

    qualification_by_policy: dict[str, dict[str, dict[str, Any]]] = {
        policy_id: {} for policy_id in SOURCE_QUERY_POLICIES}
    for policy_id in SOURCE_QUERY_POLICIES:
        for task_digest, task in tasks_by_digest.items():
            qualification_by_policy[policy_id][task_digest] = (
                score_boolean_procedure_cycle_qualification(task=task,
                    response=checked_responses[policy_id][task_digest]))

    score_packets: dict[str, dict[str, dict[str, Any]]] = {
        policy_id: {} for policy_id in SOURCE_QUERY_POLICIES}
    for policy_id in SOURCE_QUERY_POLICIES:
        for task_digest, task in tasks_by_digest.items():
            response = checked_responses[policy_id][task_digest]
            qualification = qualification_by_policy[policy_id][task_digest]
            if qualification["candidate_qualified"] is not True:
                score_packets[policy_id][task_digest] = {
                    "candidate_qualified": False,
                    "qualification": qualification,
                    "score": None, "score_attestation": None}
                continue
            try:
                score = score_boolean_procedure_cycle_program(task=task,
                    response=response)
                if (score.get("candidate_qualified") is not True
                        or score.get("task_digest") != task_digest
                        or score.get("response_digest") != _digest(response)):
                    raise BaselineScoreError(
                        "baseline_source_close_score_binding_invalid")
                attestation = create_boolean_procedure_score_attestation(
                    protocol_digest=protocol_digest,
                    scorer_software_digest=scorer_software_digest,
                    signing_key_id=signing_key_id, score=score, signer=signer)
            except (TypeError, ValueError) as exc:
                raise BaselineScoreError(
                    "baseline_source_close_score_invalid") from exc
            score_packets[policy_id][task_digest] = {
                "candidate_qualified": True,
                "qualification": qualification, "score": score,
                "score_attestation": attestation}

    roster_digest = _digest(source_roster)
    ordered_tasks = sorted(tasks_by_digest)
    strategy_outcomes: dict[str, dict[str, dict[str, Any]]] = {
        policy_id: {} for policy_id in SOURCE_QUERY_POLICIES}
    for policy_id in SOURCE_QUERY_POLICIES:
        for task_digest in ordered_tasks:
            task = tasks_by_digest[task_digest]
            receipt = checked_acquisition_receipts[policy_id][task_digest]
            qualification = qualification_by_policy[policy_id][task_digest]
            response = checked_responses[policy_id][task_digest]
            qualified = qualification["candidate_qualified"] is True
            termination_status = ("qualified" if qualified else
                "abstained" if response["status"] == "abstained" else "failed")
            strategy_outcomes[policy_id][task_digest] = {
                "task_profile_digest": baseline_query_task_profile_digest(
                    task=task),
                "procedure_archive_digest": receipt[
                    "procedure_archive_digest"],
                "acquisition_receipt_digest": receipt["acquisition_digest"],
                "termination_status": termination_status,
                "pair_evaluations": 0,
                "candidate_example_evaluations": (
                    receipt["query_selection_program_probe_evaluations"]
                    + receipt["feedback_filter_program_evaluations"]),
                "feedback_label_count": receipt["feedback_label_count"],
                "selection_work_units": selection_work_by_policy[policy_id][
                    task_digest],
                "candidate_selection_digest": checked_selections[policy_id][
                    task_digest],
                "qualified_procedure_digest": qualification[
                    "candidate_program_digest"] if qualified else None,
            }
    semantic = {
        "schema_version": SOURCE_CLOSE_SCHEMA,
        "source_roster_id": source_roster["source_roster_id"],
        "source_roster_digest": roster_digest,
        "freeze_digest": freeze_digest,
        "protocol_digest": protocol_digest,
        "scorer_software_digest": scorer_software_digest,
        "signing_key_id": signing_key_id,
        "strategy_policy_ids": list(SOURCE_QUERY_POLICIES),
        "task_digests": ordered_tasks,
        "selection_receipt_digests_by_policy": {
            policy_id: {task_digest: checked_selections[policy_id][task_digest]
                for task_digest in ordered_tasks}
            for policy_id in SOURCE_QUERY_POLICIES},
        "acquisition_receipt_digests_by_policy": {
            policy_id: {task_digest: checked_acquisition_receipts[policy_id][
                task_digest]["acquisition_digest"] for task_digest in ordered_tasks}
            for policy_id in SOURCE_QUERY_POLICIES},
        "strategy_outcomes_by_policy": strategy_outcomes,
        "qualification_score_digests_by_policy": {
            policy_id: {task_digest: qualification_by_policy[policy_id][
                task_digest]["score_digest"] for task_digest in ordered_tasks}
            for policy_id in SOURCE_QUERY_POLICIES},
        "qualification_status_by_policy": {
            policy_id: {task_digest: qualification_by_policy[policy_id][
                task_digest]["candidate_qualified"] for task_digest in ordered_tasks}
            for policy_id in SOURCE_QUERY_POLICIES},
        "heldout_score_digests_by_policy": {
            policy_id: {task_digest: (score_packets[policy_id][task_digest][
                "score"]["score_digest"] if score_packets[policy_id][
                    task_digest]["score"] is not None else None)
                for task_digest in ordered_tasks}
            for policy_id in SOURCE_QUERY_POLICIES},
        "qualification_barrier_complete": True,
        "heldout_scoring_complete_for_qualified": True,
        "qualified_task_count_by_policy": {policy_id: sum(
            qualification_by_policy[policy_id][task_digest][
                "candidate_qualified"] is True for task_digest in ordered_tasks)
            for policy_id in SOURCE_QUERY_POLICIES},
        "answer_values_recorded": False,
        "answer_values_revealed": False,
        "authority": False,
    }
    close = {**semantic, "source_close_digest": _digest(semantic)}
    attestation_payload = {
        "schema_version": SOURCE_CLOSE_ATTESTATION_SCHEMA,
        "source_roster_digest": roster_digest,
        "freeze_digest": freeze_digest,
        "protocol_digest": protocol_digest,
        "scorer_software_digest": scorer_software_digest,
        "signing_key_id": signing_key_id,
        "source_close_digest": close["source_close_digest"],
        "qualification_barrier_complete": True,
        "authority": False,
    }
    try:
        signature = signer(_canonical(attestation_payload))
    except Exception as exc:
        raise BaselineScoreError(
            "baseline_source_close_signing_failed") from exc
    if not isinstance(signature, bytes) or len(signature) != 64:
        raise BaselineScoreError("baseline_source_close_signing_failed")
    attestation = {**attestation_payload,
        "signature": base64.urlsafe_b64encode(signature).decode(
            "ascii").rstrip("=")}
    packet_semantic = {
        "schema_version": SOURCE_CLOSE_PACKET_SCHEMA,
        "close_receipt": close,
        "close_attestation": attestation,
        "score_packets_by_policy": score_packets,
        "answer_values_revealed": False,
        "authority": False,
    }
    return {**packet_semantic, "packet_digest": _digest(packet_semantic)}


def verify_binary_policy_history_source_close(*, close_packet: Mapping[str, Any],
        source_roster: Mapping[str, Any], freeze_digest: str,
        protocol_digest: str, scorer_software_digest: str,
        signing_key_id: str, public_key: bytes) -> dict[str, Any]:
    """Verify the source close, roster pairing, and qualified score signatures."""
    if (not isinstance(close_packet, Mapping)
            or set(close_packet) != {"schema_version", "close_receipt",
                "close_attestation", "score_packets_by_policy",
                "answer_values_revealed", "authority", "packet_digest"}
            or close_packet.get("schema_version") != SOURCE_CLOSE_PACKET_SCHEMA
            or close_packet.get("answer_values_revealed") is not False
            or close_packet.get("authority") is not False
            or close_packet.get("packet_digest") != _digest({
                key: value for key, value in close_packet.items()
                if key != "packet_digest"})
            or not isinstance(source_roster, Mapping)
            or not _is_digest(freeze_digest)
            or not _is_digest(protocol_digest)
            or not _is_digest(scorer_software_digest)
            or not isinstance(signing_key_id, str)
            or _ID.fullmatch(signing_key_id) is None
            or not isinstance(public_key, bytes) or len(public_key) != 32):
        raise BaselineScoreError("baseline_source_close_packet_invalid")

    tasks = source_roster.get("tasks")
    task_digests = sorted(boolean_procedure_task_digest(task=task)
        for task in tasks) if isinstance(tasks, list) else []
    close = close_packet["close_receipt"]
    close_fields = {"schema_version", "source_roster_id",
        "source_roster_digest", "freeze_digest", "protocol_digest",
        "scorer_software_digest", "signing_key_id", "strategy_policy_ids",
        "task_digests", "selection_receipt_digests_by_policy",
        "acquisition_receipt_digests_by_policy", "strategy_outcomes_by_policy",
        "qualification_score_digests_by_policy",
        "qualification_status_by_policy", "heldout_score_digests_by_policy",
        "qualification_barrier_complete",
        "heldout_scoring_complete_for_qualified",
        "qualified_task_count_by_policy", "answer_values_recorded",
        "answer_values_revealed", "authority", "source_close_digest"}
    if (not isinstance(close, Mapping) or set(close) != close_fields
            or close.get("schema_version") != SOURCE_CLOSE_SCHEMA
            or close.get("source_roster_id") != source_roster.get(
                "source_roster_id")
            or close.get("source_roster_digest") != _digest(source_roster)
            or close.get("freeze_digest") != freeze_digest
            or close.get("protocol_digest") != protocol_digest
            or close.get("scorer_software_digest") != scorer_software_digest
            or close.get("signing_key_id") != signing_key_id
            or close.get("strategy_policy_ids") != list(SOURCE_QUERY_POLICIES)
            or close.get("task_digests") != task_digests
            or close.get("qualification_barrier_complete") is not True
            or close.get("heldout_scoring_complete_for_qualified") is not True
            or close.get("answer_values_recorded") is not False
            or close.get("answer_values_revealed") is not False
            or close.get("authority") is not False
            or close.get("source_close_digest") != _digest({
                key: value for key, value in close.items()
                if key != "source_close_digest"})):
        raise BaselineScoreError("baseline_source_close_receipt_invalid")

    scores = close_packet["score_packets_by_policy"]
    summary_names = ("selection_receipt_digests_by_policy",
        "acquisition_receipt_digests_by_policy", "strategy_outcomes_by_policy",
        "qualification_score_digests_by_policy",
        "qualification_status_by_policy", "heldout_score_digests_by_policy",
        "qualified_task_count_by_policy")
    summaries = {name: close.get(name) for name in summary_names}
    if (not isinstance(scores, Mapping)
            or set(scores) != set(SOURCE_QUERY_POLICIES)
            or any(not isinstance(value, Mapping)
                or set(value) != set(SOURCE_QUERY_POLICIES)
                for value in summaries.values())):
        raise BaselineScoreError("baseline_source_close_roster_invalid")
    tasks_by_digest = {boolean_procedure_task_digest(task=task): task
        for task in tasks}
    for policy_id in SOURCE_QUERY_POLICIES:
        policy_scores = scores[policy_id]
        if not isinstance(policy_scores, Mapping) or set(policy_scores) != set(
                task_digests):
            raise BaselineScoreError("baseline_source_close_roster_invalid")
        qualified_count = 0
        for task_digest in task_digests:
            row = policy_scores[task_digest]
            if (not isinstance(row, Mapping)
                    or set(row) != {"candidate_qualified", "qualification",
                        "score", "score_attestation"}):
                raise BaselineScoreError("baseline_source_close_score_invalid")
            qualification = row["qualification"]
            if (not isinstance(qualification, Mapping)
                    or qualification.get("schema_version") !=
                        "sentientos.boolean_procedure_cycle_qualification_score:v1"
                    or qualification.get("task_digest") != task_digest
                    or qualification.get("heldout_evaluated") is not False
                    or qualification.get("heldout_answers_accessed") is not False
                    or qualification.get("answer_values_recorded") is not False
                    or qualification.get("answer_values_revealed") is not False
                    or qualification.get("authority") is not False
                    or qualification.get("score_digest") != _digest({
                        key: value for key, value in qualification.items()
                        if key != "score_digest"})
                    or row.get("candidate_qualified") is not qualification.get(
                        "candidate_qualified")
                    or summaries["qualification_score_digests_by_policy"][
                        policy_id].get(task_digest) != qualification.get(
                            "score_digest")
                    or summaries["qualification_status_by_policy"][
                        policy_id].get(task_digest) != qualification.get(
                            "candidate_qualified")):
                raise BaselineScoreError("baseline_source_close_score_invalid")
            qualified = qualification["candidate_qualified"] is True
            outcome = summaries["strategy_outcomes_by_policy"][policy_id].get(
                task_digest)
            if (not isinstance(outcome, Mapping)
                    or set(outcome) != {"task_profile_digest",
                        "procedure_archive_digest", "acquisition_receipt_digest",
                        "termination_status", "pair_evaluations",
                        "candidate_example_evaluations", "feedback_label_count",
                        "selection_work_units", "candidate_selection_digest",
                        "qualified_procedure_digest"}
                    or outcome.get("task_profile_digest")
                        != baseline_query_task_profile_digest(
                            task=tasks_by_digest[task_digest])
                    or not _is_digest(outcome.get("procedure_archive_digest"))
                    or not _is_digest(outcome.get("acquisition_receipt_digest"))
                    or outcome.get("acquisition_receipt_digest")
                        != summaries["acquisition_receipt_digests_by_policy"][
                            policy_id].get(task_digest)
                    or outcome.get("pair_evaluations") != 0
                    or any(type(outcome.get(field)) is not int
                        or outcome[field] < 0 for field in (
                            "candidate_example_evaluations",
                            "feedback_label_count", "selection_work_units"))
                    or outcome.get("candidate_selection_digest")
                        != summaries["selection_receipt_digests_by_policy"][
                            policy_id].get(task_digest)
                    or outcome.get("termination_status") not in {
                        "qualified", "abstained", "failed"}
                    or (qualified != (outcome["termination_status"] ==
                        "qualified"))
                    or (outcome.get("qualified_procedure_digest") is not None
                        and not _is_digest(outcome[
                            "qualified_procedure_digest"]))
                    or (qualified != (outcome.get(
                        "qualified_procedure_digest") is not None))):
                raise BaselineScoreError(
                    "baseline_source_close_outcome_invalid")
            if qualified:
                score = row.get("score")
                attestation = row.get("score_attestation")
                if (not isinstance(score, Mapping)
                        or not isinstance(attestation, Mapping)
                        or score.get("task_digest") != task_digest
                        or score.get("candidate_qualified") is not True
                        or summaries["heldout_score_digests_by_policy"][
                            policy_id].get(task_digest)
                            != score.get("score_digest")
                        or not verify_boolean_procedure_score_attestation(
                            protocol_digest=protocol_digest,
                            scorer_software_digest=scorer_software_digest,
                            signing_key_id=signing_key_id, public_key=public_key,
                            score=score, attestation=attestation)):
                    raise BaselineScoreError(
                        "baseline_source_close_score_attestation_invalid")
                qualified_count += 1
            elif (row.get("score") is not None
                    or row.get("score_attestation") is not None
                    or summaries["heldout_score_digests_by_policy"][
                        policy_id].get(task_digest) is not None):
                raise BaselineScoreError("baseline_source_close_score_invalid")
        if summaries["qualified_task_count_by_policy"].get(
                policy_id) != qualified_count:
            raise BaselineScoreError("baseline_source_close_score_invalid")

    attestation = close_packet["close_attestation"]
    attestation_fields = {"schema_version", "source_roster_digest",
        "freeze_digest", "protocol_digest", "scorer_software_digest",
        "signing_key_id", "source_close_digest",
        "qualification_barrier_complete", "authority", "signature"}
    if (not isinstance(attestation, Mapping)
            or set(attestation) != attestation_fields
            or attestation.get("schema_version") !=
                SOURCE_CLOSE_ATTESTATION_SCHEMA
            or attestation.get("source_roster_digest") != _digest(source_roster)
            or attestation.get("freeze_digest") != freeze_digest
            or attestation.get("protocol_digest") != protocol_digest
            or attestation.get("scorer_software_digest") != scorer_software_digest
            or attestation.get("signing_key_id") != signing_key_id
            or attestation.get("source_close_digest") != close[
                "source_close_digest"]
            or attestation.get("qualification_barrier_complete") is not True
            or attestation.get("authority") is not False):
        raise BaselineScoreError("baseline_source_close_attestation_invalid")
    try:
        signature = base64.urlsafe_b64decode(attestation["signature"] + "==")
        Ed25519PublicKey.from_public_bytes(public_key).verify(signature,
            _canonical({key: value for key, value in attestation.items()
                if key != "signature"}))
    except (ValueError, TypeError, InvalidSignature) as exc:
        raise BaselineScoreError(
            "baseline_source_close_attestation_invalid") from exc
    return {"schema_version":
            "sentientos.binary_policy_history_baseline_source_close_verification:v1",
        "source_close_digest": close["source_close_digest"],
        "source_roster_reverified": True,
        "paired_policy_outcomes_verified": True,
        "qualified_score_attestations_verified": True,
        "authority": False}


def build_binary_policy_history_source_outcome_records(*,
        close_packet: Mapping[str, Any], source_roster: Mapping[str, Any],
        candidate_archive: Mapping[str, Any], freeze_digest: str,
        protocol_digest: str, scorer_software_digest: str,
        signing_key_id: str, public_key: bytes
        ) -> tuple[list[dict[str, Any]], Callable[..., Mapping[str, Any]]]:
    """Derive replayable selector records from a verified source close.

    The returned verifier is process-local. A later oracle request must reload
    the sealed close and call this builder again; callback objects are never
    serialized into runner or selection inputs.
    """
    from work.acquisition_strategy_history_ablation import (
        build_acquisition_strategy_outcome_record,
    )

    verify_binary_policy_history_source_close(close_packet=close_packet,
        source_roster=source_roster, freeze_digest=freeze_digest,
        protocol_digest=protocol_digest,
        scorer_software_digest=scorer_software_digest,
        signing_key_id=signing_key_id, public_key=public_key)
    if (not isinstance(candidate_archive, Mapping)
            or not isinstance(candidate_archive.get("candidates"), list)):
        raise BaselineScoreError("baseline_source_history_archive_invalid")
    close = close_packet["close_receipt"]
    task_by_digest = {boolean_procedure_task_digest(task=task): task
        for task in source_roster["tasks"]}
    bindings_by_record: dict[str, dict[str, Any]] = {}
    records: list[dict[str, Any]] = []
    for policy_id in SOURCE_QUERY_POLICIES:
        for task_digest in close["task_digests"]:
            task = task_by_digest[task_digest]
            candidates = [row for row in candidate_archive["candidates"]
                if row.get("task_family_id") == task["task_family_id"]]
            probes = [{"probe_id": row["probe_id"], "input": row["input"]}
                for row in task["probe_rows"] if row.get("role") == "acquisition"]
            selection, _, _, _ = build_binary_policy_history_empty_history_selection(
                candidates=candidates, acquisition_probe_pool=probes,
                task=task, freeze_digest=freeze_digest,
                default_strategy_id=policy_id)
            if selection["selection_receipt_digest"] != close[
                    "selection_receipt_digests_by_policy"][policy_id][task_digest]:
                raise BaselineScoreError(
                    "baseline_source_history_selection_replay_mismatch")
            outcome = close["strategy_outcomes_by_policy"][policy_id][task_digest]
            record_id = ("source-" + source_roster["source_roster_id"] + "-"
                + task_digest[-12:] + "-" + policy_id.replace(":", "-"))
            evidence_ref = {"evidence_id": "close-" +
                    close["source_close_digest"][7:31],
                "evidence_digest": close["source_close_digest"],
                "evidence_type": "independently_scored_strategy_outcome"}
            record_bindings = {
                "record_id": record_id,
                "strategy_id": policy_id,
                "strategy_revision_digest": selection[
                    "strategy_revision_digests"][policy_id],
                "source_task_digest": task_digest,
                "task_profile_digest": outcome["task_profile_digest"],
                "procedure_archive_digest": outcome[
                    "procedure_archive_digest"],
                "termination_status": outcome["termination_status"],
                "pair_evaluations": outcome["pair_evaluations"],
                "candidate_example_evaluations": outcome[
                    "candidate_example_evaluations"],
                "feedback_label_count": outcome["feedback_label_count"],
                "selection_work_units": outcome["selection_work_units"],
                "elapsed_ns": None, "peak_memory_bytes": None,
                "candidate_selection_digest": outcome[
                    "candidate_selection_digest"],
                "qualified_procedure_digest": outcome[
                    "qualified_procedure_digest"],
            }
            if (record_bindings["strategy_revision_digest"] != selection[
                    "strategy_revision_digests"][policy_id]
                    or outcome["acquisition_receipt_digest"] != close[
                        "acquisition_receipt_digests_by_policy"][policy_id][
                            task_digest]):
                raise BaselineScoreError(
                    "baseline_source_history_outcome_binding_invalid")
            bindings_by_record[record_id] = record_bindings

            def verify_outcome(*, evidence_ref: Mapping[str, Any],
                    expected_bindings: Mapping[str, Any]) -> dict[str, Any]:
                expected = bindings_by_record.get(
                    str(expected_bindings.get("record_id")))
                if (expected is None or evidence_ref != {
                        **evidence_ref_base,
                        "evidence_type": "independently_scored_strategy_outcome"}
                        or dict(expected_bindings) != expected):
                    return {}
                return {"evidence_id": evidence_ref["evidence_id"],
                    "evidence_digest": evidence_ref["evidence_digest"],
                    "verified": True, "bindings": dict(expected)}

            evidence_ref_base = {"evidence_id": evidence_ref["evidence_id"],
                "evidence_digest": evidence_ref["evidence_digest"]}
            record = build_acquisition_strategy_outcome_record(
                **record_bindings, evidence_ref=evidence_ref,
                evidence_verifier=verify_outcome)
            records.append(record)
    return records, verify_outcome


def verify_baseline_generation_close(*, close_packet: Mapping[str, Any],
        cohort_digest: str, protocol_digest: str,
        scorer_software_digest: str, signing_key_id: str,
        public_key: bytes) -> dict[str, Any]:
    """Verify a four-arm close signature and every contained score signature."""
    if (not isinstance(close_packet, Mapping)
            or set(close_packet) != {"schema_version", "close_receipt",
                "close_attestation", "score_packets_by_arm",
                "answer_values_revealed", "authority", "packet_digest"}
            or close_packet.get("schema_version") != CLOSE_PACKET_SCHEMA
            or close_packet.get("answer_values_revealed") is not False
            or close_packet.get("authority") is not False
            or close_packet.get("packet_digest") != _digest({
                key: value for key, value in close_packet.items()
                if key != "packet_digest"})
            or not isinstance(cohort_digest, str)
            or _DIGEST.fullmatch(cohort_digest) is None
            or not isinstance(protocol_digest, str)
            or _DIGEST.fullmatch(protocol_digest) is None
            or not isinstance(scorer_software_digest, str)
            or _DIGEST.fullmatch(scorer_software_digest) is None
            or not isinstance(signing_key_id, str)
            or _ID.fullmatch(signing_key_id) is None
            or not isinstance(public_key, bytes) or len(public_key) != 32):
        raise BaselineScoreError("baseline_generation_close_packet_invalid")

    close = close_packet["close_receipt"]
    close_fields = {"schema_version", "cohort_id", "cohort_digest",
        "protocol_digest", "scorer_software_digest", "signing_key_id",
        "generation_index", "task_digests_by_arm",
        "policy_selection_receipt_digests_by_arm",
        "acquisition_receipt_digests_by_arm",
        "selected_query_policy_ids_by_arm",
        "qualification_score_digests_by_arm", "qualification_status_by_arm",
        "score_digests_by_arm", "qualification_barrier_complete",
        "all_candidates_qualified", "qualified_task_count_by_arm",
        "heldout_scoring_complete", "answer_values_recorded",
        "answer_values_revealed", "authority", "close_digest"}
    if (not isinstance(close, Mapping) or set(close) != close_fields
            or close.get("schema_version") != CLOSE_SCHEMA
            or close.get("cohort_digest") != cohort_digest
            or close.get("protocol_digest") != protocol_digest
            or close.get("scorer_software_digest") != scorer_software_digest
            or close.get("signing_key_id") != signing_key_id
            or type(close.get("generation_index")) is not int
            or not 0 <= close["generation_index"] < GENERATIONS
            or close.get("qualification_barrier_complete") is not True
            or type(close.get("all_candidates_qualified")) is not bool
            or close.get("heldout_scoring_complete") is not True
            or close.get("answer_values_recorded") is not False
            or close.get("answer_values_revealed") is not False
            or close.get("authority") is not False
            or close.get("close_digest") != _digest({
                key: value for key, value in close.items()
                if key != "close_digest"})):
        raise BaselineScoreError("baseline_generation_close_receipt_invalid")

    score_packets = close_packet["score_packets_by_arm"]
    task_digests_by_arm = close["task_digests_by_arm"]
    selection_digests_by_arm = close[
        "policy_selection_receipt_digests_by_arm"]
    acquisition_digests_by_arm = close[
        "acquisition_receipt_digests_by_arm"]
    selected_policies_by_arm = close["selected_query_policy_ids_by_arm"]
    qualification_digests_by_arm = close[
        "qualification_score_digests_by_arm"]
    qualification_status_by_arm = close["qualification_status_by_arm"]
    score_digests_by_arm = close["score_digests_by_arm"]
    qualified_counts_by_arm = close["qualified_task_count_by_arm"]
    if (not isinstance(score_packets, Mapping)
            or set(score_packets) != set(ARMS)
            or not all(isinstance(value, Mapping) for value in (
                task_digests_by_arm, qualification_digests_by_arm,
                qualification_status_by_arm, score_digests_by_arm,
                qualified_counts_by_arm, selection_digests_by_arm,
                acquisition_digests_by_arm, selected_policies_by_arm))
            or any(set(value) != set(ARMS) for value in (
                task_digests_by_arm, qualification_digests_by_arm,
                qualification_status_by_arm, score_digests_by_arm,
                qualified_counts_by_arm, selection_digests_by_arm,
                acquisition_digests_by_arm, selected_policies_by_arm))):
        raise BaselineScoreError("baseline_generation_close_roster_invalid")
    reference_task_set: set[str] | None = None
    for arm in ARMS:
        tasks = task_digests_by_arm[arm]
        arm_scores = score_digests_by_arm[arm]
        arm_qualifications = qualification_digests_by_arm[arm]
        arm_statuses = qualification_status_by_arm[arm]
        arm_packets = score_packets[arm]
        arm_selection_digests = selection_digests_by_arm[arm]
        arm_acquisition_digests = acquisition_digests_by_arm[arm]
        arm_selected_policies = selected_policies_by_arm[arm]
        if (not isinstance(tasks, list) or len(tasks) != TASKS_PER_GENERATION
                or tasks != sorted(set(tasks))
                or any(not isinstance(value, str)
                    or _DIGEST.fullmatch(value) is None for value in tasks)
                or not isinstance(arm_scores, Mapping)
                or set(arm_scores) != set(tasks)
                or not isinstance(arm_qualifications, Mapping)
                or set(arm_qualifications) != set(tasks)
                or not isinstance(arm_statuses, Mapping)
                or set(arm_statuses) != set(tasks)
                or not isinstance(arm_selection_digests, Mapping)
                or set(arm_selection_digests) != set(tasks)
                or any(not _is_digest(value)
                    for value in arm_selection_digests.values())
                or not isinstance(arm_acquisition_digests, Mapping)
                or set(arm_acquisition_digests) != set(tasks)
                or any(not _is_digest(value)
                    for value in arm_acquisition_digests.values())
                or not isinstance(arm_selected_policies, Mapping)
                or set(arm_selected_policies) != set(tasks)
                or any(value not in {QUERY_POLICY_FIRST_SPLIT,
                    QUERY_POLICY_MAX_ENTROPY}
                    for value in arm_selected_policies.values())
                or any(type(value) is not bool
                    for value in arm_statuses.values())
                or type(qualified_counts_by_arm[arm]) is not int
                or qualified_counts_by_arm[arm] != sum(arm_statuses.values())
                or not isinstance(arm_packets, Mapping)
                or set(arm_packets) != set(tasks)):
            raise BaselineScoreError("baseline_generation_close_roster_invalid")
        if reference_task_set is None:
            reference_task_set = set(tasks)
        elif set(tasks) != reference_task_set:
            raise BaselineScoreError("baseline_generation_close_roster_invalid")
        for task_digest in tasks:
            packet = arm_packets[task_digest]
            expected_packet = {"candidate_qualified", "qualification",
                "qualification_score_digest", "score", "score_attestation"}
            if (not isinstance(packet, Mapping)
                    or set(packet) != expected_packet
                    or packet.get("candidate_qualified")
                        is not arm_statuses[task_digest]
                    or packet.get("qualification_score_digest")
                        != arm_qualifications[task_digest]
                    or not isinstance(packet.get(
                        "qualification_score_digest"), str)
                    or _DIGEST.fullmatch(packet[
                        "qualification_score_digest"]) is None):
                raise BaselineScoreError(
                    "baseline_generation_close_score_attestation_invalid")
            qualification = packet["qualification"]
            qualification_fields = {"schema_version", "task_digest",
                "response_digest", "candidate_program_digest",
                "candidate_qualified", "outcomes_by_role",
                "acquisition_probe_count", "qualification_probe_count",
                "heldout_evaluated", "heldout_answers_accessed",
                "answer_values_recorded", "answer_values_revealed",
                "authority", "score_digest"}
            if (not isinstance(qualification, Mapping)
                    or set(qualification) != qualification_fields
                    or qualification.get("schema_version") !=
                        "sentientos.boolean_procedure_cycle_qualification_score:v1"
                    or qualification.get("task_digest") != task_digest
                    or qualification.get("candidate_qualified")
                        is not arm_statuses[task_digest]
                    or qualification.get("score_digest")
                        != arm_qualifications[task_digest]
                    or qualification.get("heldout_evaluated") is not False
                    or qualification.get("heldout_answers_accessed") is not False
                    or qualification.get("answer_values_recorded") is not False
                    or qualification.get("answer_values_revealed") is not False
                    or qualification.get("authority") is not False
                    or not isinstance(qualification.get("response_digest"), str)
                    or _DIGEST.fullmatch(qualification["response_digest"]) is None
                    or not isinstance(qualification.get("outcomes_by_role"), Mapping)
                    or set(qualification.get("outcomes_by_role", {}))
                        != {"acquisition", "qualification"}
                    or any(type(qualification.get(key)) is not int
                        or qualification[key] < 0 for key in (
                            "acquisition_probe_count",
                            "qualification_probe_count"))
                    or (qualification.get("candidate_program_digest")
                        is not None and (not isinstance(qualification[
                            "candidate_program_digest"], str)
                            or _DIGEST.fullmatch(qualification[
                                "candidate_program_digest"]) is None))
                    or qualification["score_digest"] != _digest({
                        key: value for key, value in qualification.items()
                        if key != "score_digest"})):
                raise BaselineScoreError(
                    "baseline_generation_close_score_attestation_invalid")
            qualification_outcomes = qualification["outcomes_by_role"]
            outcome_keys = {"correct", "wrong", "abstained", "invalid"}
            if (any(not isinstance(qualification_outcomes[role], Mapping)
                    or set(qualification_outcomes[role]) != outcome_keys
                    or any(type(value) is not int or value < 0
                        for value in qualification_outcomes[role].values())
                    for role in ("acquisition", "qualification"))
                    or sum(qualification_outcomes["acquisition"].values())
                        != qualification["acquisition_probe_count"]
                    or sum(qualification_outcomes["qualification"].values())
                        != qualification["qualification_probe_count"]):
                raise BaselineScoreError(
                    "baseline_generation_close_score_attestation_invalid")
            qualification_should_pass = (
                qualification["candidate_program_digest"] is not None
                and all(qualification_outcomes[role]["correct"]
                    == sum(qualification_outcomes[role].values())
                    for role in ("acquisition", "qualification")))
            if qualification["candidate_qualified"] is not qualification_should_pass:
                raise BaselineScoreError(
                    "baseline_generation_close_score_attestation_invalid")
            score = packet["score"]
            attestation_value = packet["score_attestation"]
            if arm_statuses[task_digest]:
                if (not isinstance(score, Mapping)
                        or score.get("task_digest") != task_digest
                        or score.get("candidate_qualified") is not True
                        or score.get("score_digest") != arm_scores[task_digest]
                        or not verify_boolean_procedure_score_attestation(
                            protocol_digest=protocol_digest,
                            scorer_software_digest=scorer_software_digest,
                            signing_key_id=signing_key_id, public_key=public_key,
                            score=score, attestation=attestation_value)):
                    raise BaselineScoreError(
                        "baseline_generation_close_score_attestation_invalid")
            elif score is not None or attestation_value is not None \
                    or arm_scores[task_digest] is not None:
                raise BaselineScoreError(
                    "baseline_generation_close_score_attestation_invalid")

    if close["all_candidates_qualified"] != all(
            all(qualification_status_by_arm[arm].values()) for arm in ARMS):
        raise BaselineScoreError("baseline_generation_close_roster_invalid")

    attestation = close_packet["close_attestation"]
    attestation_fields = {"schema_version", "cohort_digest",
        "protocol_digest", "scorer_software_digest", "signing_key_id",
        "generation_index", "close_digest",
        "qualification_barrier_complete", "authority",
        "signature"}
    if (not isinstance(attestation, Mapping)
            or set(attestation) != attestation_fields
            or attestation.get("schema_version") != CLOSE_ATTESTATION_SCHEMA
            or attestation.get("cohort_digest") != cohort_digest
            or attestation.get("protocol_digest") != protocol_digest
            or attestation.get("scorer_software_digest")
                != scorer_software_digest
            or attestation.get("signing_key_id") != signing_key_id
            or attestation.get("generation_index") != close[
                "generation_index"]
            or attestation.get("close_digest") != close["close_digest"]
            or attestation.get("qualification_barrier_complete") is not True
            or attestation.get("authority") is not False
            or not isinstance(attestation.get("signature"), str)):
        raise BaselineScoreError("baseline_generation_close_attestation_invalid")
    try:
        if re.fullmatch(r"[A-Za-z0-9_-]{86}", attestation["signature"]) is None:
            raise ValueError("signature_shape")
        signature = base64.b64decode(attestation["signature"] + "==",
            altchars=b"-_", validate=True)
        from cryptography.hazmat.primitives.asymmetric.ed25519 import (
            Ed25519PublicKey,
        )
        payload = {key: value for key, value in attestation.items()
            if key != "signature"}
        Ed25519PublicKey.from_public_bytes(public_key).verify(
            signature, _canonical(payload))
    except Exception as exc:
        raise BaselineScoreError(
            "baseline_generation_close_attestation_invalid") from exc
    return {
        "schema_version":
            "sentientos.binary_policy_history_baseline_close_verification:v1",
        "close_digest": close["close_digest"],
        "generation_index": close["generation_index"],
        "score_attestations_verified": sum(
            sum(qualification_status_by_arm[arm].values()) for arm in ARMS),
        "qualification_results_verified": len(ARMS) * TASKS_PER_GENERATION,
        "all_candidates_qualified": close["all_candidates_qualified"],
        "generation_close_attestation_verified": True,
        "authority": False,
    }


def score_baseline(*, cohort: Mapping[str, Any],
        responses_by_arm: Mapping[str, Sequence[Mapping[str, Any]]]
        ) -> dict[str, Any]:
    """Score all four arms against the same held-out task roster.

    The input cohort contains answer-bearing task programs and must remain in
    the oracle custody domain. Responses contain predictions only. The result
    returns aggregate outcomes and commitments, never reference answer values.
    """
    tasks, responses = _check_inputs(cohort=cohort,
        responses_by_arm=responses_by_arm)
    scores: dict[str, list[dict[str, Any]]] = {}
    task_digests = [boolean_procedure_task_digest(task=task) for task in tasks]
    for arm in ARMS:
        arm_scores = []
        for task, response in zip(tasks, responses[arm], strict=True):
            try:
                score = score_boolean_procedure_cycle_task(task=task,
                    response=response)
            except (TypeError, ValueError) as exc:
                raise BaselineScoreError("baseline_score_response_invalid") from exc
            arm_scores.append(score)
        scores[arm] = arm_scores

    rows: list[dict[str, Any]] = []
    for arm in ARMS:
        for index, score in enumerate(scores[arm]):
            generation = index // TASKS_PER_GENERATION
            rows.append({"arm": arm, "generation": generation,
                "task_digest": task_digests[index],
                "response_digest": score["response_digest"],
                "score_digest": score["score_digest"],
                "heldout_probe_count": score["heldout_probe_count"],
                "heldout_outcomes": score["outcomes_by_role"]["heldout"],
                "qualification_outcomes": score["outcomes_by_role"][
                    "qualification"]})

    semantic = {
        "schema_version": SCHEMA,
        "cohort_id": cohort["cohort_id"],
        "protocol_digest": cohort["protocol_digest"],
        "arm_ids": list(ARMS),
        "generation_count": GENERATIONS,
        "task_count_per_generation": TASKS_PER_GENERATION,
        "task_roster_digest": _digest(task_digests),
        "target_family_ids_by_generation": {
            str(generation): next(iter({task["task_family_id"]
                for task in tasks[generation * TASKS_PER_GENERATION:
                    (generation + 1) * TASKS_PER_GENERATION]}))
            for generation in range(GENERATIONS)},
        "target_family_definitions_digest": _digest(
            cohort["target_family_definitions"]),
        "target_family_semantic_distinctness_verified": True,
        "target_family_pairwise_witness_count": (
            len(TARGET_FAMILY_BY_GENERATION)
                * (len(TARGET_FAMILY_BY_GENERATION) - 1) // 2),
        "depths_per_generation": {str(generation): {
            str(depth): DEPTHS_PER_GENERATION for depth in REQUIRED_DEPTHS}
            for generation in range(GENERATIONS)},
        "task_scores": rows,
        "reference_answers_evaluated": True,
        "answer_values_recorded": False,
        "answer_values_revealed": False,
        "authority": False,
    }
    return {**semantic, "score_digest": _digest(semantic)}
