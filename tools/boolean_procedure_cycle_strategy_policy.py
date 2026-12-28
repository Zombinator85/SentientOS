"""Bind verified strategy-history selections to Boolean cycle runner policy.

This packet contains only strategy order, evidence digests, and generation
identities. It contains no task answers or authority. A scorer-owned Ed25519
key attests the exact packet before an arm runner consumes it.
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

from tools.score_boolean_procedure_cycle_independent import CYCLE_CONDITIONS
from tools.search_boolean_procedure_cycle_candidates import DEFAULT_STRATEGY_ORDER

POLICY_SCHEMA = "sentientos.boolean_cycle_strategy_policy:v1"
POLICY_SCHEMA_V2 = "sentientos.boolean_cycle_strategy_policy:v2"
SEED_POLICY_SCHEMA = "sentientos.boolean_cycle_strategy_seed_policy:v1"
ATTESTATION_SCHEMA = "sentientos.boolean_cycle_strategy_policy_attestation:v1"
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")


class CycleStrategyPolicyError(ValueError):
    """A cycle arm's strategy-history policy is invalid or unverified."""


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


SOURCE_BOOTSTRAP_ARCHIVE_DIGEST = _digest({
    "schema_version": "sentientos.boolean_cycle_source_bootstrap_library:v1",
    "library_available": False,
    "procedure_count": 0,
})


def _valid_digest(value: Any) -> bool:
    return isinstance(value, str) and _DIGEST.fullmatch(value) is not None


def _selection_semantic(selection: Any) -> dict[str, Any]:
    if not isinstance(selection, Mapping):
        raise CycleStrategyPolicyError("cycle_strategy_selection_invalid")
    schema = selection.get("schema_version")
    if not isinstance(schema, str) or schema not in {
            "sentientos.acquisition_strategy_history_selection:v4",
            "sentientos.acquisition_strategy_history_selection:v5"}:
        raise CycleStrategyPolicyError("cycle_strategy_selection_invalid")
    semantic = {key: value for key, value in selection.items()
        if key != "selection_digest"}
    if (not _valid_digest(selection.get("selection_digest"))
            or selection["selection_digest"] != _digest(semantic)
            or selection.get("outcome_evidence_reverified") is not True
            or selection.get("history_inventory_reverified") is not True
            or selection.get("answer_values_recorded") is not False
            or selection.get("heldout_answers_accessed") is not False
            or selection.get("authority") is not False
            or not _valid_digest(selection.get("task_profile_digest"))
            or not _valid_digest(selection.get("procedure_archive_digest"))
            or not _valid_digest(selection.get("history_inventory_digest"))
            or not isinstance(selection.get("selected_strategy_id"), str)
            or selection.get("selected_strategy_id") not in DEFAULT_STRATEGY_ORDER
            or not isinstance(selection.get("strategy_revision_digests"), Mapping)
            or set(selection["strategy_revision_digests"])
                != set(DEFAULT_STRATEGY_ORDER)
            or any(not _valid_digest(value) for value in
                selection["strategy_revision_digests"].values())):
        raise CycleStrategyPolicyError("cycle_strategy_selection_invalid")
    return dict(selection)


def build_cycle_strategy_policy(*, arm_condition: str, task_digest: str,
        task_profile_digest: str, generation_index: int,
        history_source_ids: Sequence[str],
        history_closure_digests: Sequence[str],
        strategy_revision_digests: Mapping[str, str],
        selection_record: Mapping[str, Any] | None,
        procedure_archive_digest: str,
        library_inventory_digest: str | None = None) -> dict[str, Any]:
    """Bind arm, generation, archive, and exact history sources to search order.

    History arms require a selection record already reverified by the existing
    acquisition-strategy selector. The seed roster is fixed; cumulative arms
    may add only the exact closed prefix ``generation-0`` through the prior
    generation. The scorer attestation below establishes which trusted
    supervisor issued this policy.
    """
    history_policy = {
        "no-library-no-history": "none",
        "library-no-history": "none",
        "no-library-static-history": "static_seed",
        "library-static-history": "static_seed",
        "no-library-cumulative-history": "cumulative_closed_generations",
        "library-cumulative-history": "cumulative_closed_generations",
        "ordinary-exposure": "ordinary_exposure",
    }.get(arm_condition)
    if (arm_condition not in CYCLE_CONDITIONS or history_policy is None
            or not _valid_digest(task_digest)
            or not _valid_digest(task_profile_digest)
            or type(generation_index) is not int or generation_index < 0
            or generation_index > 2
            or not isinstance(history_source_ids, Sequence)
            or isinstance(history_source_ids, (str, bytes, bytearray))
            or any(not isinstance(item, str) or _ID.fullmatch(item) is None
                for item in history_source_ids)
            or len(set(history_source_ids)) != len(history_source_ids)
            or not isinstance(history_closure_digests, Sequence)
            or isinstance(history_closure_digests, (str, bytes, bytearray))
            or any(not _valid_digest(item) for item in history_closure_digests)
            or not isinstance(strategy_revision_digests, Mapping)
            or set(strategy_revision_digests) != set(DEFAULT_STRATEGY_ORDER)
            or any(not _valid_digest(item) for item in
                strategy_revision_digests.values())):
        raise CycleStrategyPolicyError("cycle_strategy_policy_input_invalid")
    uses_library = arm_condition.startswith("library-")
    if not _valid_digest(procedure_archive_digest):
        raise CycleStrategyPolicyError("cycle_strategy_archive_binding_invalid")
    if (library_inventory_digest is not None
            and (not uses_library or not _valid_digest(library_inventory_digest))):
        raise CycleStrategyPolicyError(
            "cycle_strategy_library_inventory_binding_invalid")

    if history_policy == "none" or history_policy == "ordinary_exposure":
        if history_source_ids or history_closure_digests or selection_record is not None:
            raise CycleStrategyPolicyError("cycle_strategy_unexpected_history")
        selected = DEFAULT_STRATEGY_ORDER[0]
        selection_digest = None
        inventory_digest = None
        strategy_order = list(DEFAULT_STRATEGY_ORDER)
    else:
        expected_sources = ["seed"]
        if history_policy == "cumulative_closed_generations":
            expected_sources.extend(f"generation-{index}"
                for index in range(generation_index))
        if (list(history_source_ids) != expected_sources
                or len(history_closure_digests) != len(expected_sources)):
            raise CycleStrategyPolicyError("cycle_strategy_history_prefix_invalid")
        selection = _selection_semantic(selection_record)
        if (selection["task_profile_digest"] != task_profile_digest
                or dict(selection["strategy_revision_digests"])
                    != dict(strategy_revision_digests)
                or selection["procedure_archive_digest"]
                    != procedure_archive_digest):
            raise CycleStrategyPolicyError("cycle_strategy_selection_scope_mismatch")
        selected = selection["selected_strategy_id"]
        selection_digest = selection["selection_digest"]
        inventory_digest = selection["history_inventory_digest"]
        strategy_order = [selected, *(
            strategy for strategy in DEFAULT_STRATEGY_ORDER
            if strategy != selected)]

    schema = (POLICY_SCHEMA_V2 if library_inventory_digest is not None
        else POLICY_SCHEMA)
    semantic = {
        "schema_version": schema,
        "arm_condition": arm_condition,
        "task_digest": task_digest,
        "task_profile_digest": task_profile_digest,
        "generation_index": generation_index,
        "procedure_archive_digest": procedure_archive_digest,
        "strategy_revision_digests": dict(strategy_revision_digests),
        "library_available": uses_library,
        "history_policy": history_policy,
        "history_source_ids": list(history_source_ids),
        "history_closure_digests": list(history_closure_digests),
        "history_inventory_digest": inventory_digest,
        "selection_digest": selection_digest,
        "selected_strategy_id": selected,
        "strategy_order": strategy_order,
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    if schema == POLICY_SCHEMA_V2:
        semantic["library_inventory_digest"] = library_inventory_digest
    return {**semantic, "policy_digest": _digest(semantic)}


def build_cycle_strategy_seed_policy(*, task_digest: str,
        task_profile_digest: str, generation_index: int,
        seed_design_digest: str, seed_task_index: int,
        strategy_priority_id: str,
        strategy_revision_digests: Mapping[str, str],
        procedure_archive_digest: str) -> dict[str, Any]:
    """Bind one no-history seed task to one fixed strategy search priority.

    These policies create the independently scored source outcomes that the
    confirmatory history selector requires. They carry no history and are
    confined to the no-library runner. They must not be used for confirmatory
    tasks or described as history-selected policies.
    """
    if (not _valid_digest(task_digest)
            or not _valid_digest(task_profile_digest)
            or type(generation_index) is not int
            or generation_index not in range(3)
            or not _valid_digest(seed_design_digest)
            or type(seed_task_index) is not int
            or not 0 <= seed_task_index < 18
            or strategy_priority_id not in DEFAULT_STRATEGY_ORDER
            or not isinstance(strategy_revision_digests, Mapping)
            or set(strategy_revision_digests) != set(DEFAULT_STRATEGY_ORDER)
            or any(not _valid_digest(value)
                for value in strategy_revision_digests.values())
            or not _valid_digest(procedure_archive_digest)):
        raise CycleStrategyPolicyError("cycle_strategy_seed_policy_input_invalid")
    strategy_order = [strategy_priority_id, *(
        strategy for strategy in DEFAULT_STRATEGY_ORDER
        if strategy != strategy_priority_id)]
    semantic = {
        "schema_version": SEED_POLICY_SCHEMA,
        "arm_condition": "no-library-no-history",
        "task_digest": task_digest,
        "task_profile_digest": task_profile_digest,
        "generation_index": generation_index,
        "procedure_archive_digest": procedure_archive_digest,
        "strategy_revision_digests": dict(strategy_revision_digests),
        "library_available": False,
        "history_policy": "seed_bootstrap",
        "history_source_ids": [],
        "history_closure_digests": [],
        "history_inventory_digest": None,
        "selection_digest": None,
        "selected_strategy_id": strategy_priority_id,
        "strategy_order": strategy_order,
        "seed_design_digest": seed_design_digest,
        "seed_task_index": seed_task_index,
        "seed_priority_strategy_id": strategy_priority_id,
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    return {**semantic, "policy_digest": _digest(semantic)}


def verify_cycle_strategy_policy(*, policy: Mapping[str, Any]) -> dict[str, Any]:
    """Validate the closed policy schema and its semantic digest."""
    required = {"schema_version", "arm_condition", "task_digest",
        "task_profile_digest", "generation_index", "procedure_archive_digest",
        "strategy_revision_digests", "library_available", "history_policy",
        "history_source_ids", "history_closure_digests",
        "history_inventory_digest",
        "selection_digest", "selected_strategy_id", "strategy_order",
        "answer_values_recorded", "heldout_answers_accessed", "authority",
        "policy_digest"}
    is_seed_policy = (isinstance(policy, Mapping)
        and policy.get("schema_version") == SEED_POLICY_SCHEMA)
    is_v2_policy = (isinstance(policy, Mapping)
        and policy.get("schema_version") == POLICY_SCHEMA_V2)
    if is_v2_policy:
        required.add("library_inventory_digest")
    if is_seed_policy:
        required.update({"seed_design_digest", "seed_task_index",
            "seed_priority_strategy_id"})
    if (not isinstance(policy, Mapping) or set(policy) != required
            or policy.get("schema_version") not in {
                POLICY_SCHEMA, POLICY_SCHEMA_V2, SEED_POLICY_SCHEMA}
            or not isinstance(policy.get("arm_condition"), str)
            or policy.get("answer_values_recorded") is not False
            or policy.get("heldout_answers_accessed") is not False
            or policy.get("authority") is not False
            or not _valid_digest(policy.get("task_digest"))
            or not _valid_digest(policy.get("task_profile_digest"))
            or type(policy.get("generation_index")) is not int
            or not 0 <= policy["generation_index"] <= 2
            or not _valid_digest(policy.get("procedure_archive_digest"))
            or not isinstance(policy.get("strategy_revision_digests"), Mapping)
            or set(policy["strategy_revision_digests"]) != set(DEFAULT_STRATEGY_ORDER)
            or any(not _valid_digest(item) for item in
                policy["strategy_revision_digests"].values())
            or type(policy.get("library_available")) is not bool
            or not isinstance(policy.get("selected_strategy_id"), str)
            or policy.get("selected_strategy_id") not in DEFAULT_STRATEGY_ORDER
            or not isinstance(policy.get("strategy_order"), list)
            or len(policy["strategy_order"]) != len(DEFAULT_STRATEGY_ORDER)
            or any(not isinstance(item, str) for item in policy["strategy_order"])
            or set(policy["strategy_order"]) != set(DEFAULT_STRATEGY_ORDER)
            or not _valid_digest(policy.get("policy_digest"))):
        raise CycleStrategyPolicyError("cycle_strategy_policy_invalid")
    condition = policy["arm_condition"]
    expected_history_policy = {
        "no-library-no-history": "none", "library-no-history": "none",
        "no-library-static-history": "static_seed",
        "library-static-history": "static_seed",
        "no-library-cumulative-history": "cumulative_closed_generations",
        "library-cumulative-history": "cumulative_closed_generations",
        "ordinary-exposure": "ordinary_exposure",
    }.get(condition)
    expected_policy = ("seed_bootstrap" if is_seed_policy
        else expected_history_policy)
    if (condition not in CYCLE_CONDITIONS
            or policy["history_policy"] != expected_policy):
        raise CycleStrategyPolicyError("cycle_strategy_policy_invalid")
    if is_seed_policy:
        priority = policy.get("seed_priority_strategy_id")
        expected_order = ([priority, *[item for item in DEFAULT_STRATEGY_ORDER
            if item != priority]] if priority in DEFAULT_STRATEGY_ORDER else [])
        if (condition != "no-library-no-history"
                or policy.get("library_available") is not False
                or type(policy.get("seed_task_index")) is not int
                or not 0 <= policy["seed_task_index"] < 18
                or not _valid_digest(policy.get("seed_design_digest"))
                or not isinstance(priority, str)
                or priority not in DEFAULT_STRATEGY_ORDER
                or policy.get("selected_strategy_id") != priority
                or policy.get("strategy_order") != expected_order
                or policy.get("history_source_ids") != []
                or policy.get("history_closure_digests") != []
                or policy.get("history_inventory_digest") is not None
                or policy.get("selection_digest") is not None):
            raise CycleStrategyPolicyError("cycle_strategy_seed_policy_invalid")
        semantic = {key: value for key, value in policy.items()
            if key != "policy_digest"}
        if policy["policy_digest"] != _digest(semantic):
            raise CycleStrategyPolicyError(
                "cycle_strategy_policy_digest_mismatch")
        return dict(policy)
    if policy["library_available"] is not condition.startswith("library-"):
        raise CycleStrategyPolicyError("cycle_strategy_archive_binding_invalid")
    if is_v2_policy and (not policy["library_available"]
            or not _valid_digest(policy.get("library_inventory_digest"))):
        raise CycleStrategyPolicyError(
            "cycle_strategy_library_inventory_binding_invalid")
    sources = policy["history_source_ids"]
    closures = policy["history_closure_digests"]
    if (not isinstance(closures, list)
            or any(not _valid_digest(item) for item in closures)
            or not isinstance(sources, list)
            or any(not isinstance(item, str) or _ID.fullmatch(item) is None
                for item in sources)
            or len(set(sources)) != len(sources)
            or not isinstance(policy.get("strategy_order"), list)
            or any(not isinstance(item, str) for item in policy["strategy_order"])):
        raise CycleStrategyPolicyError("cycle_strategy_policy_invalid")
    if expected_history_policy in {"none", "ordinary_exposure"}:
        expected_sources = []
        if (policy["selection_digest"] is not None
                or policy["history_inventory_digest"] is not None
                or closures
                or policy["selected_strategy_id"] != DEFAULT_STRATEGY_ORDER[0]
                or policy["strategy_order"] != list(DEFAULT_STRATEGY_ORDER)):
            raise CycleStrategyPolicyError("cycle_strategy_policy_invalid")
    else:
        expected_sources = ["seed"]
        if expected_history_policy == "cumulative_closed_generations":
            expected_sources.extend(f"generation-{index}"
                for index in range(policy["generation_index"]))
        if (sources != expected_sources
                or len(closures) != len(expected_sources)
                or not _valid_digest(policy.get("selection_digest"))
                or not _valid_digest(policy.get("history_inventory_digest"))
                or policy["strategy_order"] != [policy["selected_strategy_id"],
                    *[item for item in DEFAULT_STRATEGY_ORDER
                        if item != policy["selected_strategy_id"]]]):
            raise CycleStrategyPolicyError("cycle_strategy_history_prefix_invalid")
    semantic = {key: value for key, value in policy.items()
        if key != "policy_digest"}
    if policy["policy_digest"] != _digest(semantic):
        raise CycleStrategyPolicyError("cycle_strategy_policy_digest_mismatch")
    return dict(policy)
def create_cycle_strategy_policy_attestation(*, protocol_digest: str,
        scorer_software_digest: str, signing_key_id: str,
        policy: Mapping[str, Any], signer: Any,
        selection_record: Mapping[str, Any] | None = None,
        selection_inputs: Mapping[str, Any] | None = None,
        selection_reverifier: Any = None) -> dict[str, Any]:
    """Reverify selected history, then sign its answer-free runner policy.

    History-guided packets cannot be signed unless the caller supplies the
    selector's exact replay inputs and the existing selection re-verifier.
    The trusted oracle process must provide those callbacks from its protected
    evidence store.
    """
    checked = verify_cycle_strategy_policy(policy=policy)
    if checked["selection_digest"] is not None:
        if (not isinstance(selection_record, Mapping)
                or not isinstance(selection_inputs, Mapping)
                or not callable(selection_reverifier)
                or selection_record.get("selection_digest")
                    != checked["selection_digest"]):
            raise CycleStrategyPolicyError(
                "cycle_strategy_selection_reverification_required")
        try:
            selection_proof = selection_reverifier(
                selection_record=dict(selection_record),
                **dict(selection_inputs))
        except Exception as exc:
            raise CycleStrategyPolicyError(
                "cycle_strategy_selection_reverification_failed") from exc
        if (not isinstance(selection_proof, Mapping)
                or selection_proof.get("selection_digest")
                    != checked["selection_digest"]
                or selection_proof.get("outcome_receipts_reverified") is not True
                or selection_proof.get("history_inventory_reverified") is not True
                or selection_proof.get("authority") is not False):
            raise CycleStrategyPolicyError(
                "cycle_strategy_selection_reverification_failed")
    elif (selection_record is not None or selection_inputs is not None
            or selection_reverifier is not None):
        raise CycleStrategyPolicyError("cycle_strategy_unexpected_history")
    if (not _valid_digest(protocol_digest)
            or not _valid_digest(scorer_software_digest)
            or not isinstance(signing_key_id, str)
            or _ID.fullmatch(signing_key_id) is None or not callable(signer)):
        raise CycleStrategyPolicyError("cycle_strategy_attestation_input_invalid")
    payload = {"schema_version": ATTESTATION_SCHEMA,
        "protocol_digest": protocol_digest,
        "scorer_software_digest": scorer_software_digest,
        "signing_key_id": signing_key_id,
        "arm_condition": checked["arm_condition"],
        "task_digest": checked["task_digest"],
        "policy_digest": checked["policy_digest"],
        "authority": False}
    try:
        signature = signer(_canonical(payload))
    except Exception as exc:
        raise CycleStrategyPolicyError(
            "cycle_strategy_attestation_signing_failed") from exc
    if not isinstance(signature, bytes) or len(signature) != 64:
        raise CycleStrategyPolicyError("cycle_strategy_attestation_signature_invalid")
    return {**payload, "signature": base64.urlsafe_b64encode(signature)
        .decode("ascii").rstrip("=")}


def verify_cycle_strategy_policy_attestation(*, protocol_digest: str,
        scorer_software_digest: str, signing_key_id: str, public_key: bytes,
        policy: Mapping[str, Any], attestation: Mapping[str, Any]) -> bool:
    """Verify exact policy, arm, task, protocol, scorer, and oracle identity."""
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import (
            Ed25519PublicKey,
        )
        checked = verify_cycle_strategy_policy(policy=policy)
        fields = {"schema_version", "protocol_digest", "scorer_software_digest",
            "signing_key_id", "arm_condition", "task_digest", "policy_digest",
            "authority", "signature"}
        if (not _valid_digest(protocol_digest)
                or not _valid_digest(scorer_software_digest)
                or not isinstance(public_key, bytes) or len(public_key) != 32
                or not isinstance(attestation, Mapping)
                or set(attestation) != fields
                or attestation.get("schema_version") != ATTESTATION_SCHEMA
                or attestation.get("protocol_digest") != protocol_digest
                or attestation.get("scorer_software_digest")
                    != scorer_software_digest
                or attestation.get("signing_key_id") != signing_key_id
                or attestation.get("arm_condition") != checked["arm_condition"]
                or attestation.get("task_digest") != checked["task_digest"]
                or attestation.get("policy_digest") != checked["policy_digest"]
                or attestation.get("authority") is not False
                or not isinstance(attestation.get("signature"), str)
                or re.fullmatch(r"[A-Za-z0-9_-]{86}",
                    attestation["signature"]) is None):
            return False
        encoded = attestation["signature"]
        signature = base64.b64decode(encoded + "==", altchars=b"-_",
            validate=True)
        payload = {key: value for key, value in attestation.items()
            if key != "signature"}
        Ed25519PublicKey.from_public_bytes(public_key).verify(
            signature, _canonical(payload))
        return True
    except Exception:
        return False
