"""Pre-registration and immutable artifacts for ordinary-chat interventions.

The runner is capability-injected and does not instantiate a model. Execution
verifies inference receipts before scoring; result finalization requires a
receipt verifier, and evaluation reload recomputes score semantics. Artifacts
make no effect or learning claim.
"""
from __future__ import annotations

import json
import hashlib
import re
import secrets
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence, cast

from .conversation_session import (
    build_ordinary_chat_history_intervention_prompts,
    ordinary_chat_history_condition_order,
    verify_ordinary_chat_history_intervention_prompt_bundle,
)
from .local_model_authority import digest_payload
from .governed_local_model_invocation import LocalModelInvocationBudget
from .developmental_history_intervention_experiment import (
    DevelopmentalExperimentStore,
)

LEGACY_PROTOCOL_SCHEMA = "sentientos.ordinary_chat_history_intervention_protocol:v1"
PREVIOUS_PROTOCOL_SCHEMA = "sentientos.ordinary_chat_history_intervention_protocol:v2"
SCHEDULED_PROTOCOL_SCHEMA = "sentientos.ordinary_chat_history_intervention_protocol:v3"
PREVIOUS_GATE_PROTOCOL_SCHEMA = (
    "sentientos.ordinary_chat_history_intervention_protocol:v4")
PREVIOUS_SCHEDULE_PROTOCOL_SCHEMA = (
    "sentientos.ordinary_chat_history_intervention_protocol:v5")
PROTOCOL_SCHEMA = "sentientos.ordinary_chat_history_intervention_protocol:v6"
SCHEDULED_PROTOCOL_SCHEMAS = frozenset({SCHEDULED_PROTOCOL_SCHEMA,
    PREVIOUS_GATE_PROTOCOL_SCHEMA, PREVIOUS_SCHEDULE_PROTOCOL_SCHEMA,
    PROTOCOL_SCHEMA})
PROTOCOL_ID_PREFIX = "ordinary-history-protocol-"
RESULT_SCHEMA = "sentientos.ordinary_chat_history_intervention_result:v2"
RESULT_ID_PREFIX = "ordinary-history-result-"
EVALUATION_SCHEMA = "sentientos.ordinary_chat_history_evaluation:v3"
EVALUATION_ID_PREFIX = "ordinary-history-evaluation-"
COHORT_SUMMARY_ID_PREFIX = "ordinary-history-cohort-"
LEGACY_COHORT_SUMMARY_SCHEMAS = frozenset({
    "sentientos.ordinary_chat_history_cohort_summary:v2",
    "sentientos.ordinary_chat_history_cohort_summary:v3",
    "sentientos.ordinary_chat_history_cohort_summary:v4",
    "sentientos.ordinary_chat_history_cohort_summary:v5",
})
COHORT_SUMMARY_SCHEMA = "sentientos.ordinary_chat_history_cohort_summary:v6"
SCORE_SCHEMA = "sentientos.ordinary_chat_history_score_artifact:v1"
SCORE_ID_PREFIX = "ordinary-history-score-"
SCORE_PLAN_SCHEMA = "sentientos.ordinary_chat_history_objective_scoring_plan:v1"
SCORE_PLAN_ID_PREFIX = "ordinary-history-score-plan-"
LEGACY_SCHEDULE_SCHEMA = "sentientos.ordinary_chat_history_intervention_schedule:v1"
SCHEDULE_SCHEMA = "sentientos.ordinary_chat_history_intervention_schedule:v2"
SEEDED_SCHEDULE_SCHEMA = "sentientos.ordinary_chat_history_intervention_schedule:v3"
SCHEDULE_ID_PREFIX = "ordinary-history-schedule-"
RANDOMIZATION_SEED_SCHEMA = (
    "sentientos.ordinary_chat_history_randomization_seed:v1")
RANDOMIZATION_SEED_ID_PREFIX = "ordinary-history-randomization-"
EXECUTION_SCHEMA = "sentientos.ordinary_chat_history_execution_claim:v1"
EXECUTION_ID_PREFIX = "ordinary-history-execution-"
FINAL_RESULT_SCHEMA = "sentientos.ordinary_chat_history_final_result_index:v1"
FINAL_RESULT_ID_PREFIX = "ordinary-history-final-"
MAX_SCHEDULED_TRIALS = 65_536
INTERVENTION_LINKAGE_KEY = "ordinary_chat_history_intervention"
CONDITIONS = ("history_present", "history_withheld", "history_restored")
PLANNED_COMPARISONS = (
    "history_present_vs_history_withheld",
    "history_restored_vs_history_withheld",
)
NON_CLAIMS = ("effect", "improvement", "learning", "model_independent_continuity")
_HEX_DIGEST = re.compile(r"[0-9a-f]{64}")
_SESSION_ID = re.compile(r"[a-z0-9][a-z0-9-]{7,63}")
_TURN_ID = re.compile(r"turn-[0-9a-f]{24}")
_RUN_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}")
_BLIND_SAMPLE_ID = re.compile(r"blind-sample-[0-9a-f]{32}")
_RETRIEVAL_GATE_BINDING_FIELDS = {
    "evaluation_artifact_id", "evaluation_artifact_digest",
    "evaluation_digest", "cohort_id", "cohort_digest", "query_set_id",
    "query_set_digest", "heldout_question_digest",
    "target_model_identity_digest", "binding_digest"}
_QUALIFIED_RETRIEVAL_GATE_BINDING_FIELDS = (
    _RETRIEVAL_GATE_BINDING_FIELDS | {"gate_status",
        "gate_qualification_posture"})


def _verify_retrieval_gate_binding_shape(value: Any, *,
        allow_legacy: bool = False) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise ValueError("ordinary_chat_history_retrieval_gate_binding_invalid")
    fields = set(value)
    legacy = fields == _RETRIEVAL_GATE_BINDING_FIELDS
    if fields != _QUALIFIED_RETRIEVAL_GATE_BINDING_FIELDS and not (
            allow_legacy and legacy):
        raise ValueError("ordinary_chat_history_retrieval_gate_binding_invalid")
    semantic = {key: item for key, item in value.items()
        if key != "binding_digest"}
    digest_fields = ("evaluation_digest", "heldout_question_digest",
        "target_model_identity_digest")
    if (not isinstance(value.get("evaluation_artifact_id"), str)
            or re.fullmatch(r"devexp-retrieval-evaluation-[0-9a-f]{24}",
                value["evaluation_artifact_id"]) is None
            or not isinstance(value.get("cohort_id"), str)
            or re.fullmatch(r"devexp-retrieval-cohort-[0-9a-f]{24}",
                value["cohort_id"]) is None
            or not isinstance(value.get("query_set_id"), str)
            or re.fullmatch(r"devexp-retrieval-queries-[0-9a-f]{24}",
                value["query_set_id"]) is None
            or any(not isinstance(value.get(key), str)
                or _HEX_DIGEST.fullmatch(value[key]) is None
                for key in digest_fields)
            or any(not isinstance(value.get(key), str)
                or re.fullmatch(r"sha256:[0-9a-f]{64}", value[key]) is None
                for key in ("evaluation_artifact_digest", "cohort_digest",
                    "query_set_digest"))
            or (not legacy and (
                (value.get("gate_status") == "retrieval_gate_passed"
                    and value.get("gate_qualification_posture") !=
                        "plain_gate_pass")
                or (value.get("gate_status") ==
                        "retrieval_gate_passed_conditional_on_unverified_source_independence"
                    and value.get("gate_qualification_posture") !=
                        "conditional_on_unverified_source_experience_independence")
                or value.get("gate_status") not in {
                    "retrieval_gate_passed",
                    "retrieval_gate_passed_conditional_on_unverified_source_independence"}))
            or value.get("binding_digest") != digest_payload(semantic)):
        raise ValueError("ordinary_chat_history_retrieval_gate_binding_invalid")
    return dict(value)


def _schedule_key(session_id: str, task_commitment_digest: str, *,
        cohort_digest: str | None = None) -> str:
    semantic = {"session_id": session_id,
        "task_commitment_digest": task_commitment_digest}
    if cohort_digest is not None:
        semantic["cohort_digest"] = cohort_digest
    return digest_payload(semantic)[:24]


def _schedule_cohort_digest(*, session_id: str, task_commitment_digest: str,
        serving_model_identity_digest: str, generation_config_digest: str,
        scoring_plan_digest: str, scorer_identity_digest: str,
        prompt_verification: Mapping[str, Any],
        retrieval_gate_binding_digest: str | None = None,
        protocol_schema: str | None = None) -> str:
    fields = ("matched_non_history_prompt_digest",
        "developmental_history_prompt_block_digest",
        "history_present_selection_digest", "history_restored_selection_digest")
    if (not isinstance(prompt_verification, Mapping)
            or any(not isinstance(prompt_verification.get(key), str)
                or _HEX_DIGEST.fullmatch(prompt_verification[key]) is None
                for key in fields)):
        raise ValueError("ordinary_chat_history_schedule_cohort_prompt_invalid")
    semantic = {"session_id": session_id,
        "task_commitment_digest": task_commitment_digest,
        "serving_model_identity_digest": serving_model_identity_digest,
        "generation_config_digest": generation_config_digest,
        "scoring_plan_digest": scoring_plan_digest,
        "scorer_identity_digest": scorer_identity_digest,
        **{key: prompt_verification[key] for key in fields}}
    if retrieval_gate_binding_digest is not None:
        if _HEX_DIGEST.fullmatch(retrieval_gate_binding_digest) is None:
            raise ValueError("ordinary_chat_history_schedule_cohort_gate_binding_invalid")
        semantic["retrieval_gate_binding_digest"] = retrieval_gate_binding_digest
    if protocol_schema is not None:
        if protocol_schema not in SCHEDULED_PROTOCOL_SCHEMAS:
            raise ValueError("ordinary_chat_history_schedule_cohort_schema_invalid")
        semantic["protocol_schema"] = protocol_schema
    return digest_payload(semantic)


def _randomized_schedule_cohort_digest(*, base_cohort_digest: str,
        randomization_seed_digest: str) -> str:
    if (not isinstance(base_cohort_digest, str)
            or _HEX_DIGEST.fullmatch(base_cohort_digest) is None
            or not isinstance(randomization_seed_digest, str)
            or _HEX_DIGEST.fullmatch(randomization_seed_digest) is None):
        raise ValueError("ordinary_chat_history_randomization_seed_invalid")
    return digest_payload({
        "schema_version": "sentientos.ordinary_chat_history_schedule_cohort:v2",
        "base_schedule_cohort_digest": base_cohort_digest,
        "randomization_seed_digest": randomization_seed_digest})


def _verify_randomization_seed_artifact(value: object, *,
        base_cohort_digest: str) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise ValueError("ordinary_chat_history_randomization_seed_invalid")
    semantic = {key: item for key, item in value.items()
        if key != "seed_artifact_digest"}
    if (set(value) != {"schema_version", "base_schedule_cohort_digest",
            "randomization_seed_digest", "authority", "seed_artifact_digest"}
            or value.get("schema_version") != RANDOMIZATION_SEED_SCHEMA
            or value.get("base_schedule_cohort_digest") != base_cohort_digest
            or not isinstance(value.get("randomization_seed_digest"), str)
            or _HEX_DIGEST.fullmatch(value["randomization_seed_digest"]) is None
            or value.get("authority") is not False
            or value.get("seed_artifact_digest") != digest_payload(semantic)):
        raise ValueError("ordinary_chat_history_randomization_seed_invalid")
    return dict(value)


def _build_schedule_claim(protocol: Mapping[str, Any]) -> dict[str, Any]:
    trial_index = protocol.get("trial_index")
    if (type(trial_index) is not int or not 0 <= trial_index < MAX_SCHEDULED_TRIALS
            or not isinstance(protocol.get("session_id"), str)
            or not isinstance(protocol.get("task_commitment_digest"), str)):
        raise ValueError("ordinary_chat_history_schedule_protocol_invalid")
    is_scheduled = protocol.get("schema_version") in SCHEDULED_PROTOCOL_SCHEMAS
    if is_scheduled and (not isinstance(protocol.get("schedule_cohort_digest"), str)
            or _HEX_DIGEST.fullmatch(protocol["schedule_cohort_digest"]) is None):
        raise ValueError("ordinary_chat_history_schedule_protocol_invalid")
    if protocol.get("schema_version") not in {PREVIOUS_PROTOCOL_SCHEMA,
            *SCHEDULED_PROTOCOL_SCHEMAS}:
        raise ValueError("ordinary_chat_history_schedule_protocol_invalid")
    cohort_digest = (protocol.get("schedule_cohort_digest") if is_scheduled else None)
    is_seeded = protocol.get("schema_version") == PROTOCOL_SCHEMA
    schedule_id = (SCHEDULE_ID_PREFIX
        + _schedule_key(protocol["session_id"], protocol["task_commitment_digest"],
            cohort_digest=cohort_digest)
        + f"-{trial_index:08d}")
    semantic = {"schema_version": SEEDED_SCHEDULE_SCHEMA if is_seeded else
            SCHEDULE_SCHEMA if is_scheduled else LEGACY_SCHEDULE_SCHEMA,
        "schedule_id": schedule_id,
        "session_id": protocol["session_id"],
        "task_commitment_digest": protocol["task_commitment_digest"],
        "trial_index": trial_index,
        "protocol_id": protocol["protocol_id"],
        "protocol_digest": protocol["protocol_digest"],
        "condition_order": list(protocol["condition_order"]),
        "authority": False}
    if is_scheduled:
        semantic["schedule_cohort_digest"] = cohort_digest
    if is_seeded:
        semantic["condition_order_policy"] = protocol[
            "condition_order_policy"]
        semantic["condition_order_seed_digest"] = protocol[
            "condition_order_seed_digest"]
    digest = digest_payload(semantic)
    return {**semantic, "schedule_digest": digest}


def _verify_schedule_claim(claim: Mapping[str, Any], *,
        protocol: Mapping[str, Any] | None = None) -> dict[str, Any]:
    legacy_fields = {"schema_version", "schedule_id", "session_id",
        "task_commitment_digest", "trial_index", "protocol_id",
        "protocol_digest", "condition_order", "authority", "schedule_digest"}
    current_fields = legacy_fields | {"schedule_cohort_digest"}
    seeded_fields = current_fields | {"condition_order_policy",
        "condition_order_seed_digest"}
    schema = claim.get("schema_version") if isinstance(claim, Mapping) else None
    expected = (legacy_fields if schema == LEGACY_SCHEDULE_SCHEMA else
        current_fields if schema == SCHEDULE_SCHEMA else
        seeded_fields if schema == SEEDED_SCHEDULE_SCHEMA else set())
    if not isinstance(claim, Mapping) or set(claim) != expected:
        raise ValueError("ordinary_chat_history_schedule_claim_invalid")
    semantic = {key: value for key, value in claim.items()
        if key != "schedule_digest"}
    trial_index = claim.get("trial_index")
    if schema == SEEDED_SCHEDULE_SCHEMA:
        seeded_order = ordinary_chat_history_condition_order(trial_index,
            policy=claim.get("condition_order_policy"),
            randomization_seed_digest=claim.get(
                "condition_order_seed_digest"))
        allowed_orders = {tuple(seeded_order)}
    else:
        allowed_orders = {tuple(ordinary_chat_history_condition_order(trial_index,
            policy="balanced_six_permutations:v1"))}
    if schema == LEGACY_SCHEDULE_SCHEMA:
        allowed_orders.add(tuple(ordinary_chat_history_condition_order(trial_index,
            policy="alternating_present_withheld_first:v1")))
    if (schema not in {LEGACY_SCHEDULE_SCHEMA, SCHEDULE_SCHEMA,
            SEEDED_SCHEDULE_SCHEMA}
            or type(trial_index) is not int or not 0 <= trial_index < MAX_SCHEDULED_TRIALS
            or claim.get("authority") is not False
            or not isinstance(claim.get("session_id"), str)
            or not isinstance(claim.get("task_commitment_digest"), str)
            or not isinstance(claim.get("protocol_id"), str)
            or not isinstance(claim.get("protocol_digest"), str)
            or (schema in {SCHEDULE_SCHEMA, SEEDED_SCHEDULE_SCHEMA} and (
                not isinstance(claim.get("schedule_cohort_digest"), str)
                or _HEX_DIGEST.fullmatch(claim["schedule_cohort_digest"]) is None))
            or (schema == SEEDED_SCHEDULE_SCHEMA and (
                claim.get("condition_order_policy") !=
                    "seeded_balanced_six_permutations:v1"
                or not isinstance(claim.get("condition_order_seed_digest"), str)
                or _HEX_DIGEST.fullmatch(
                    claim["condition_order_seed_digest"]) is None))
            or not isinstance(claim.get("condition_order"), list)
            or tuple(claim["condition_order"]) not in allowed_orders
            or claim.get("schedule_id") != (SCHEDULE_ID_PREFIX
                + _schedule_key(claim["session_id"], claim["task_commitment_digest"],
                    cohort_digest=(claim.get("schedule_cohort_digest")
                        if schema in {SCHEDULE_SCHEMA, SEEDED_SCHEDULE_SCHEMA}
                        else None))
                + f"-{trial_index:08d}")
            or claim.get("schedule_digest") != digest_payload(semantic)):
        raise ValueError("ordinary_chat_history_schedule_claim_invalid")
    if protocol is not None:
        rebuilt = _build_schedule_claim(protocol)
        if dict(claim) != rebuilt:
            raise ValueError("ordinary_chat_history_schedule_protocol_mismatch")
    return {"schema_version": "sentientos.ordinary_chat_history_schedule_verification:v1",
        "schedule_id": claim["schedule_id"],
        "schedule_digest": claim["schedule_digest"],
        "protocol_id": claim["protocol_id"],
        "schedule_cohort_digest": claim.get("schedule_cohort_digest"),
        "trial_index": trial_index,
        "condition_order": list(claim["condition_order"]),
        "authority": False}


def _build_execution_claim(protocol: Mapping[str, Any], *, nonce: str) -> dict[str, Any]:
    if (not isinstance(protocol.get("protocol_id"), str)
            or not isinstance(protocol.get("protocol_digest"), str)
            or not isinstance(nonce, str)
            or re.fullmatch(r"[0-9a-f]{32}", nonce) is None):
        raise ValueError("ordinary_chat_history_execution_claim_invalid")
    semantic = {"schema_version": EXECUTION_SCHEMA,
        "protocol_id": protocol["protocol_id"],
        "protocol_digest": protocol["protocol_digest"],
        "claim_nonce": nonce, "authority": False,
        "retry_posture": "one_shot_censored_on_interruption:v1"}
    digest = digest_payload(semantic)
    return {**semantic, "execution_claim_id": EXECUTION_ID_PREFIX + digest[:24],
        "execution_claim_digest": digest}


def _verify_execution_claim(claim: Mapping[str, Any], *,
        protocol: Mapping[str, Any]) -> dict[str, Any]:
    expected = {"schema_version", "protocol_id", "protocol_digest",
        "claim_nonce", "authority", "retry_posture", "execution_claim_id",
        "execution_claim_digest"}
    if (not isinstance(claim, Mapping) or set(claim) != expected
            or claim.get("schema_version") != EXECUTION_SCHEMA
            or claim.get("protocol_id") != protocol.get("protocol_id")
            or claim.get("protocol_digest") != protocol.get("protocol_digest")
            or claim.get("authority") is not False
            or claim.get("retry_posture") != "one_shot_censored_on_interruption:v1"
            or not isinstance(claim.get("claim_nonce"), str)
            or re.fullmatch(r"[0-9a-f]{32}", claim["claim_nonce"]) is None):
        raise ValueError("ordinary_chat_history_execution_claim_invalid")
    semantic = {key: value for key, value in claim.items()
        if key not in {"execution_claim_id", "execution_claim_digest"}}
    digest = digest_payload(semantic)
    if (claim.get("execution_claim_digest") != digest
            or claim.get("execution_claim_id") != EXECUTION_ID_PREFIX + digest[:24]):
        raise ValueError("ordinary_chat_history_execution_claim_digest_mismatch")
    return {"schema_version": "sentientos.ordinary_chat_history_execution_claim_verification:v1",
        "execution_claim_id": claim["execution_claim_id"],
        "execution_claim_digest": digest,
        "protocol_id": protocol["protocol_id"], "authority": False}


def _build_final_result_index(protocol: Mapping[str, Any], *,
        execution_claim: Mapping[str, Any], result: Mapping[str, Any]) -> dict[str, Any]:
    semantic = {"schema_version": FINAL_RESULT_SCHEMA,
        "protocol_id": protocol["protocol_id"],
        "protocol_digest": protocol["protocol_digest"],
        "execution_claim_id": execution_claim["execution_claim_id"],
        "execution_claim_digest": execution_claim["execution_claim_digest"],
        "result_id": result["result_id"],
        "result_digest": result["result_digest"], "authority": False}
    digest = digest_payload(semantic)
    return {**semantic, "final_result_index_id": FINAL_RESULT_ID_PREFIX
        + protocol["protocol_digest"][:24], "final_result_index_digest": digest}


def _verify_final_result_index(index: Mapping[str, Any], *,
        protocol: Mapping[str, Any], execution_claim: Mapping[str, Any],
        result: Mapping[str, Any]) -> dict[str, Any]:
    expected = {"schema_version", "protocol_id", "protocol_digest",
        "execution_claim_id", "execution_claim_digest", "result_id",
        "result_digest", "authority", "final_result_index_id",
        "final_result_index_digest"}
    if (not isinstance(index, Mapping) or set(index) != expected
            or index.get("schema_version") != FINAL_RESULT_SCHEMA
            or index.get("protocol_id") != protocol.get("protocol_id")
            or index.get("protocol_digest") != protocol.get("protocol_digest")
            or index.get("execution_claim_id") != execution_claim.get("execution_claim_id")
            or index.get("execution_claim_digest") != execution_claim.get(
                "execution_claim_digest")
            or index.get("result_id") != result.get("result_id")
            or index.get("result_digest") != result.get("result_digest")
            or index.get("authority") is not False
            or index.get("final_result_index_id") != FINAL_RESULT_ID_PREFIX
                + str(protocol.get("protocol_digest", ""))[:24]):
        raise ValueError("ordinary_chat_history_final_result_index_invalid")
    semantic = {key: value for key, value in index.items()
        if key not in {"final_result_index_id", "final_result_index_digest"}}
    digest = digest_payload(semantic)
    if index.get("final_result_index_digest") != digest:
        raise ValueError("ordinary_chat_history_final_result_index_digest_mismatch")
    return {"schema_version": "sentientos.ordinary_chat_history_final_result_index_verification:v1",
        "final_result_index_id": index["final_result_index_id"],
        "final_result_index_digest": digest, "protocol_id": protocol["protocol_id"],
        "result_id": result["result_id"], "authority": False}


def _validate_json_bound(value: Any, *, maximum_bytes: int, error_code: str) -> None:
    try:
        encoded = json.dumps(value, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (TypeError, ValueError, UnicodeError, RecursionError) as exc:
        raise ValueError(error_code) from exc
    if len(encoded) > maximum_bytes:
        raise ValueError(error_code)


def _semantic(protocol: Mapping[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in protocol.items()
        if key not in {"protocol_id", "protocol_digest"}}


def _validate_blind_score_payload(payload: Any, *, depth: int = 0) -> None:
    if (not isinstance(payload, Mapping) or not payload or len(payload) > 64
            or depth > 8):
        raise ValueError("ordinary_chat_history_score_payload_invalid")
    forbidden_keys = {"condition", "history_present", "history_withheld",
        "history_restored", "output_text", "prompt", "sample_id"}
    for key, value in payload.items():
        if (not isinstance(key, str) or not key or len(key) > 128
                or key.casefold() in forbidden_keys):
            raise ValueError("ordinary_chat_history_score_payload_not_blind")
        if isinstance(value, Mapping):
            _validate_blind_score_payload(value, depth=depth + 1)
        elif isinstance(value, list):
            if len(value) > 64 or any(isinstance(item, list)
                    or (not isinstance(item, Mapping)
                        and not isinstance(item, (str, int, float, bool, type(None))))
                    for item in value):
                raise ValueError("ordinary_chat_history_score_payload_invalid")
            for item in value:
                if isinstance(item, Mapping):
                    _validate_blind_score_payload(item, depth=depth + 1)
            if any(isinstance(item, str) and item.casefold() in forbidden_keys
                    for item in value):
                raise ValueError("ordinary_chat_history_score_payload_not_blind")
        elif isinstance(value, str) and value.casefold() in forbidden_keys:
            raise ValueError("ordinary_chat_history_score_payload_not_blind")
        elif not isinstance(value, (str, int, float, bool, type(None))):
            raise ValueError("ordinary_chat_history_score_payload_invalid")
    _validate_json_bound(dict(payload), maximum_bytes=16_384,
        error_code="ordinary_chat_history_score_payload_over_bound")


def build_ordinary_chat_history_score_artifact(*, protocol: Mapping[str, Any],
        sample_id: str, output_digest: str, scorer_identity_digest: str,
        score_payload: Mapping[str, Any]) -> dict[str, Any]:
    if (not isinstance(protocol, Mapping)
            or protocol.get("schema_version") not in {
                PREVIOUS_PROTOCOL_SCHEMA, *SCHEDULED_PROTOCOL_SCHEMAS}
            or not isinstance(protocol.get("protocol_id"), str)
            or not isinstance(protocol.get("protocol_digest"), str)
            or not isinstance(protocol.get("scoring_plan_digest"), str)
            or protocol.get("scorer_identity_digest") != scorer_identity_digest
            or not isinstance(sample_id, str) or _BLIND_SAMPLE_ID.fullmatch(sample_id) is None
            or not isinstance(output_digest, str) or _HEX_DIGEST.fullmatch(output_digest) is None
            or not isinstance(scorer_identity_digest, str)
            or _HEX_DIGEST.fullmatch(scorer_identity_digest) is None):
        raise ValueError("ordinary_chat_history_score_artifact_binding_invalid")
    protocol_digest = digest_payload(_semantic(protocol))
    if (protocol.get("protocol_digest") != protocol_digest
            or protocol.get("protocol_id") != PROTOCOL_ID_PREFIX + protocol_digest[:24]):
        raise ValueError("ordinary_chat_history_score_artifact_protocol_invalid")
    _validate_blind_score_payload(score_payload)
    semantic = {"schema_version": SCORE_SCHEMA,
        "protocol_id": protocol["protocol_id"],
        "protocol_digest": protocol["protocol_digest"],
        "scoring_plan_digest": protocol["scoring_plan_digest"],
        "sample_id": sample_id, "output_digest": output_digest,
        "scorer_identity_digest": scorer_identity_digest,
        "blinding_posture": "condition_blinded_independent_score:v1",
        "score_payload": dict(score_payload), "authority": False}
    _validate_json_bound(semantic, maximum_bytes=32_768,
        error_code="ordinary_chat_history_score_artifact_over_bound")
    digest = digest_payload(semantic)
    return {**semantic, "score_artifact_id": SCORE_ID_PREFIX + digest[:24],
        "score_artifact_digest": digest}


def verify_ordinary_chat_history_score_artifact(artifact: Mapping[str, Any], *,
        protocol: Mapping[str, Any],
        scoring_plan: Mapping[str, Any] | None = None,
        prompt_bundle: Mapping[str, Any] | None = None) -> dict[str, Any]:
    if not isinstance(artifact, Mapping) or set(artifact) != {
            "schema_version", "protocol_id", "protocol_digest", "scoring_plan_digest",
            "sample_id", "output_digest", "scorer_identity_digest", "blinding_posture",
            "score_payload", "authority", "score_artifact_id", "score_artifact_digest"}:
        raise ValueError("ordinary_chat_history_score_artifact_invalid")
    sample_id = artifact.get("sample_id")
    output_digest = artifact.get("output_digest")
    scorer_identity_digest = artifact.get("scorer_identity_digest")
    score_payload = artifact.get("score_payload")
    if (not isinstance(sample_id, str)
            or not isinstance(output_digest, str)
            or not isinstance(scorer_identity_digest, str)
            or not isinstance(score_payload, Mapping)):
        raise ValueError("ordinary_chat_history_score_artifact_invalid")
    rebuilt = build_ordinary_chat_history_score_artifact(protocol=protocol,
        sample_id=sample_id, output_digest=output_digest,
        scorer_identity_digest=scorer_identity_digest, score_payload=score_payload)
    if dict(artifact) != rebuilt:
        raise ValueError("ordinary_chat_history_score_artifact_digest_mismatch")
    score_semantics_verified = False
    if scoring_plan is not None:
        plan_verification = verify_ordinary_chat_history_objective_scoring_plan(
            scoring_plan, protocol=protocol, prompt_bundle=prompt_bundle)
        if plan_verification["scorer_source_matches"]:
            from .developmental_model_replacement_experiment import _verify_objective_score
            try:
                _verify_objective_score(scoring_plan, artifact["score_payload"],
                    artifact["output_digest"], output_truncated=False)
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError("ordinary_chat_history_objective_score_invalid") from exc
            score_semantics_verified = True
    return {"schema_version": "sentientos.ordinary_chat_history_score_verification:v1",
        "score_artifact_id": artifact["score_artifact_id"],
        "score_artifact_digest": artifact["score_artifact_digest"],
        "protocol_id": artifact["protocol_id"],
        "output_digest": artifact["output_digest"],
        "scoring_plan_digest": artifact["scoring_plan_digest"],
        "blinding_posture": artifact["blinding_posture"],
        "score_semantics_verified": score_semantics_verified,
        "effect_established": False,
        "learning_established": False}


def _verify_invocation_summary(receipt: Mapping[str, Any], *,
        receipt_id: str, receipt_digest: str,
        protocol: Mapping[str, Any], prompt_digest: str,
        output_digest: str) -> None:
    if (not isinstance(receipt, Mapping)
            or receipt.get("receipt_identity_verified") is not True
            or receipt.get("receipt_id") != receipt_id
            or receipt.get("receipt_digest") != receipt_digest
            or receipt.get("prompt_digest") != prompt_digest
            or receipt.get("output_digest") != output_digest
            or receipt.get("serving_model_identity_digest")
                != protocol["serving_model_identity_digest"]
            or receipt.get("generation_config_digest")
                != protocol["generation_config_digest"]
            or receipt.get("status") != "admitted_completed"
            or receipt.get("output_truncated") is not False
            or receipt.get("fallback_occurred") is not False):
        raise ValueError("ordinary_chat_history_invocation_receipt_binding_invalid")


def _objective_scorer_identity_digest() -> str:
    from . import developmental_model_replacement_experiment as evaluator
    source_path = Path(str(evaluator.__file__))
    try:
        source_digest = hashlib.sha256(source_path.read_bytes()).hexdigest()
    except OSError as exc:
        raise ValueError("ordinary_chat_history_scorer_source_unavailable") from exc
    return digest_payload({"module": evaluator.__name__,
        "source_sha256": source_digest,
        "entrypoint": "_objective_score+_verify_objective_score"})


def build_ordinary_chat_history_objective_scoring_plan(task: Any) -> dict[str, Any]:
    """Commit a private deterministic affine-task oracle before inference."""
    from .developmental_model_replacement_experiment import (
        FAMILY_TASK_SCHEMA_V3, FAMILY_TASK_SCHEMA_V4, ObjectivePredictionTask,
    )
    if not isinstance(task, ObjectivePredictionTask):
        raise ValueError("ordinary_chat_history_objective_task_invalid")
    try:
        specification = task.specification()
        descriptor = task.public_descriptor()
    except (TypeError, ValueError) as exc:
        raise ValueError("ordinary_chat_history_objective_task_invalid") from exc
    suite = specification.get("schema_version") in {
        "sentientos.affine_prediction_task_suite:v2",
        FAMILY_TASK_SCHEMA_V3, FAMILY_TASK_SCHEMA_V4}
    selective_family = specification.get("schema_version") == FAMILY_TASK_SCHEMA_V4
    scorer_identity_digest = _objective_scorer_identity_digest()
    public_semantic = {"schema_version": SCORE_PLAN_SCHEMA,
        "task_descriptor": descriptor,
        "condition_order": list(CONDITIONS),
        "rubric": ("selective_integer_answer_suite_v1" if selective_family else
            "exact_integer_answer_suite_v2" if suite else "exact_integer_answer_v1"),
        "scorer_identity_digest": scorer_identity_digest,
        "authority": False}
    plan_digest = digest_payload(public_semantic)
    task_commitment_digest = digest_payload({"task_commitment": descriptor})
    return {**public_semantic, "task": specification,
        "task_commitment_nonce": task.commitment_nonce,
        "task_commitment_digest": task_commitment_digest,
        "scoring_plan_digest": plan_digest,
        "scorer_identity_digest": scorer_identity_digest}


def verify_ordinary_chat_history_objective_scoring_plan(
        plan: Mapping[str, Any], *,
        protocol: Mapping[str, Any] | None = None,
        prompt_bundle: Mapping[str, Any] | None = None) -> dict[str, Any]:
    from .developmental_model_replacement_experiment import (
        FAMILY_TASK_SCHEMA_V3, FAMILY_TASK_SCHEMA_V4, ObjectivePredictionTask,
    )
    expected_fields = {"schema_version", "task_descriptor", "condition_order",
        "rubric", "authority", "task", "task_commitment_nonce",
        "task_commitment_digest", "scoring_plan_digest", "scorer_identity_digest"}
    if (not isinstance(plan, Mapping) or set(plan) != expected_fields
            or plan.get("schema_version") != SCORE_PLAN_SCHEMA
            or plan.get("condition_order") != list(CONDITIONS)
            or plan.get("authority") is not False
            or not isinstance(plan.get("task"), Mapping)
            or not isinstance(plan.get("task_descriptor"), Mapping)):
        raise ValueError("ordinary_chat_history_objective_scoring_plan_invalid")
    task_raw = dict(plan["task"])
    schema = task_raw.get("schema_version")
    try:
        if schema in {"sentientos.affine_prediction_task_suite:v2",
                FAMILY_TASK_SCHEMA_V3, FAMILY_TASK_SCHEMA_V4}:
            probes = task_raw["probe_inputs"]
            family = schema in {FAMILY_TASK_SCHEMA_V3, FAMILY_TASK_SCHEMA_V4}
            task = ObjectivePredictionTask(task_raw["multiplier"], task_raw["offset"],
                probes[0], tuple(probes[1:]),
                task_raw.get("task_family_id") if family else None,
                task_raw.get("requires_task_family_history", False) if family else False,
                commitment_nonce=plan["task_commitment_nonce"],
                family_contract_version=3 if schema == FAMILY_TASK_SCHEMA_V3 else 4)
        elif schema == "sentientos.affine_prediction_task:v1":
            task = ObjectivePredictionTask(task_raw["multiplier"], task_raw["offset"],
                task_raw["probe_input"],
                commitment_nonce=plan["task_commitment_nonce"])
        else:
            raise ValueError("ordinary_chat_history_objective_task_schema_invalid")
        if (task.specification() != task_raw
                or task.public_descriptor() != dict(plan["task_descriptor"])):
            raise ValueError("ordinary_chat_history_objective_task_binding_invalid")
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("ordinary_chat_history_objective_task_binding_invalid") from exc
    task_specification = task.specification()
    descriptor = task.public_descriptor()
    suite = task_specification.get("schema_version") in {
        "sentientos.affine_prediction_task_suite:v2",
        FAMILY_TASK_SCHEMA_V3, FAMILY_TASK_SCHEMA_V4}
    selective_family = task_specification.get("schema_version") == FAMILY_TASK_SCHEMA_V4
    rubric = ("selective_integer_answer_suite_v1" if selective_family else
        "exact_integer_answer_suite_v2" if suite else "exact_integer_answer_v1")
    scorer_identity_digest = plan.get("scorer_identity_digest")
    public_semantic = {"schema_version": SCORE_PLAN_SCHEMA,
        "task_descriptor": descriptor,
        "condition_order": list(CONDITIONS), "rubric": rubric,
        "scorer_identity_digest": scorer_identity_digest, "authority": False}
    if (task_specification != task_raw or descriptor != dict(plan["task_descriptor"])
            or not isinstance(scorer_identity_digest, str)
            or _HEX_DIGEST.fullmatch(scorer_identity_digest) is None
            or plan.get("task_commitment_digest")
                != digest_payload({"task_commitment": descriptor})
            or plan.get("scoring_plan_digest") != digest_payload(public_semantic)):
        raise ValueError("ordinary_chat_history_objective_scoring_plan_digest_mismatch")
    if prompt_bundle is not None:
        prompts = prompt_bundle.get("prompts") if isinstance(prompt_bundle, Mapping) else None
        question = plan["task_descriptor"].get("question")
        if (not isinstance(prompts, Mapping) or set(prompts) != set(CONDITIONS)
                or not isinstance(question, str) or not question
                or any(not isinstance(prompts.get(condition), str)
                    or question not in prompts[condition] for condition in CONDITIONS)):
            raise ValueError("ordinary_chat_history_objective_prompt_task_binding_invalid")
    if protocol is not None and (
            protocol.get("task_commitment_digest") != plan["task_commitment_digest"]
            or protocol.get("scoring_plan_digest") != plan["scoring_plan_digest"]
            or protocol.get("scorer_identity_digest") != plan["scorer_identity_digest"]):
        raise ValueError("ordinary_chat_history_objective_plan_protocol_binding_invalid")
    return {"schema_version": "sentientos.ordinary_chat_history_objective_scoring_plan_verification:v1",
        "scoring_plan_digest": plan["scoring_plan_digest"],
        "task_commitment_digest": plan["task_commitment_digest"],
        "scorer_identity_digest": plan["scorer_identity_digest"],
        "scorer_source_matches": (
            plan["scorer_identity_digest"] == _objective_scorer_identity_digest()),
        "authority": False}


def build_ordinary_chat_history_intervention_result(*,
        protocol: Mapping[str, Any], prompt_bundle: Mapping[str, Any],
        conditions: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """Bind condition outputs and blinded score artifacts to a preregistration.

    Receipt and score digests are provenance references. This packet does not
    authenticate those external artifacts or interpret their contents.
    """
    verified = verify_ordinary_chat_history_intervention_protocol(
        protocol, prompt_bundle=prompt_bundle)
    if protocol.get("schema_version") not in {
            PREVIOUS_PROTOCOL_SCHEMA, *SCHEDULED_PROTOCOL_SCHEMAS}:
        raise ValueError("ordinary_chat_history_result_requires_current_protocol")
    if not isinstance(conditions, Mapping) or set(conditions) != set(CONDITIONS):
        raise ValueError("ordinary_chat_history_result_conditions_invalid")
    normalized: dict[str, dict[str, str]] = {}
    for condition in CONDITIONS:
        item = conditions[condition]
        if not isinstance(item, Mapping) or set(item) != {
                "prompt_digest", "output_digest", "invocation_receipt_id",
                "invocation_receipt_digest", "score_artifact_id",
                "score_artifact_digest"}:
            raise ValueError("ordinary_chat_history_result_condition_invalid")
        if item.get("prompt_digest") != protocol["condition_prompt_digests"][condition]:
            raise ValueError("ordinary_chat_history_result_prompt_binding_invalid")
        for field in ("prompt_digest", "output_digest", "invocation_receipt_digest",
                "score_artifact_digest"):
            if not isinstance(item.get(field), str) or _HEX_DIGEST.fullmatch(item[field]) is None:
                raise ValueError("ordinary_chat_history_result_digest_invalid")
        receipt_id = item.get("invocation_receipt_id")
        if not isinstance(receipt_id, str) or _RUN_ID.fullmatch(receipt_id) is None:
            raise ValueError("ordinary_chat_history_result_receipt_id_invalid")
        score_artifact_id = item.get("score_artifact_id")
        if (not isinstance(score_artifact_id, str)
                or len(score_artifact_id) != len(SCORE_ID_PREFIX) + 24
                or not score_artifact_id.startswith(SCORE_ID_PREFIX)
                or re.fullmatch(r"[0-9a-f]{24}", score_artifact_id[len(SCORE_ID_PREFIX):]) is None):
            raise ValueError("ordinary_chat_history_result_score_identity_invalid")
        normalized[condition] = {field: item[field] for field in (
            "prompt_digest", "output_digest", "invocation_receipt_id",
            "invocation_receipt_digest", "score_artifact_id", "score_artifact_digest")}
    semantic = {
        "schema_version": RESULT_SCHEMA,
        "protocol_id": verified["protocol_id"],
        "protocol_digest": verified["protocol_digest"],
        "prompt_bundle_digest": verified["prompt_bundle_digest"],
        "condition_order": list(verified["condition_order"]),
        "conditions": normalized,
        "score_interpretation": "not_verified_or_interpreted:v1",
        "effect_established": False,
        "improvement_established": False,
        "learning_established": False,
        "authority": False,
    }
    _validate_json_bound(semantic, maximum_bytes=32_768,
        error_code="ordinary_chat_history_result_over_bound")
    digest = digest_payload(semantic)
    return {**semantic, "result_id": RESULT_ID_PREFIX + digest[:24],
        "result_digest": digest}


def verify_ordinary_chat_history_intervention_result(result: Mapping[str, Any], *,
        protocol: Mapping[str, Any], prompt_bundle: Mapping[str, Any],
        score_artifacts: Mapping[str, Mapping[str, Any]] | None = None,
        scoring_plan: Mapping[str, Any] | None = None,
        invocation_receipt_verifier: Callable[..., Mapping[str, Any]] | None = None
        ) -> dict[str, Any]:
    """Check result links and, when supplied, bound durable score artifacts."""
    conditions = result.get("conditions")
    if not isinstance(conditions, Mapping):
        raise ValueError("ordinary_chat_history_result_conditions_invalid")
    rebuilt = build_ordinary_chat_history_intervention_result(
        protocol=protocol, prompt_bundle=prompt_bundle,
        conditions=conditions)
    if (dict(result) != rebuilt
            or result.get("schema_version") != RESULT_SCHEMA
            or result.get("protocol_id") != protocol.get("protocol_id")
            or result.get("protocol_digest") != protocol.get("protocol_digest")):
        raise ValueError("ordinary_chat_history_result_digest_mismatch")
    scores_verified = False
    score_semantics_verified = False
    receipts_verified = False
    if invocation_receipt_verifier is not None:
        if not callable(invocation_receipt_verifier):
            raise ValueError("ordinary_chat_history_invocation_verifier_invalid")
        for condition in CONDITIONS:
            item = result["conditions"][condition]
            receipt = invocation_receipt_verifier(condition=condition,
                receipt_id=item["invocation_receipt_id"],
                receipt_digest=item["invocation_receipt_digest"],
                protocol=dict(protocol),
                expected_prompt_digest=item["prompt_digest"],
                expected_output_digest=item["output_digest"])
            _verify_invocation_summary(receipt,
                receipt_id=item["invocation_receipt_id"],
                receipt_digest=item["invocation_receipt_digest"],
                protocol=protocol, prompt_digest=item["prompt_digest"],
                output_digest=item["output_digest"])
        receipts_verified = True
    if score_artifacts is not None:
        if not isinstance(score_artifacts, Mapping):
            raise ValueError("ordinary_chat_history_result_score_artifacts_invalid")
        if scoring_plan is None:
            raise ValueError("ordinary_chat_history_result_scoring_plan_required")
        conditions = result["conditions"]
        expected_ids = {conditions[condition]["score_artifact_id"]
            for condition in CONDITIONS}
        if set(score_artifacts) != expected_ids:
            raise ValueError("ordinary_chat_history_result_score_artifacts_incomplete")
        score_semantics_verified = True
        for score_id in expected_ids:
            artifact = score_artifacts[score_id]
            checked = verify_ordinary_chat_history_score_artifact(artifact,
                protocol=protocol, scoring_plan=scoring_plan,
                prompt_bundle=prompt_bundle)
            matches = [condition for condition in CONDITIONS
                if conditions[condition]["score_artifact_id"] == score_id]
            if (len(matches) != 1
                    or checked["score_artifact_digest"]
                        != conditions[matches[0]]["score_artifact_digest"]
                    or checked["output_digest"]
                        != conditions[matches[0]]["output_digest"]):
                raise ValueError("ordinary_chat_history_result_score_binding_invalid")
            score_semantics_verified = (score_semantics_verified
                and checked["score_semantics_verified"] is True)
        scores_verified = True
    return {"schema_version": "sentientos.ordinary_chat_history_intervention_result_verification:v1",
        "result_id": result["result_id"], "result_digest": result["result_digest"],
        "protocol_id": result["protocol_id"], "references_bound": True,
        "referenced_receipts_verified": receipts_verified,
        "score_artifact_bindings_verified": scores_verified,
        "score_semantics_verified": score_semantics_verified,
        "effect_established": False, "learning_established": False,
        "authority": False}


def build_ordinary_chat_history_intervention_evaluation(*,
        result: Mapping[str, Any], protocol: Mapping[str, Any],
        prompt_bundle: Mapping[str, Any], scoring_plan: Mapping[str, Any],
        score_artifacts: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """Compute preregistered descriptive score deltas from verified artifacts."""
    checked = verify_ordinary_chat_history_intervention_result(result,
        protocol=protocol, prompt_bundle=prompt_bundle,
        score_artifacts=score_artifacts, scoring_plan=scoring_plan)
    if (protocol.get("schema_version") not in SCHEDULED_PROTOCOL_SCHEMAS
            or checked["score_artifact_bindings_verified"] is not True
            or checked["score_semantics_verified"] is not True):
        raise ValueError("ordinary_chat_history_evaluation_scores_unverified")
    condition_metrics: dict[str, dict[str, Any]] = {}
    task = scoring_plan.get("task")
    if not isinstance(task, Mapping):
        raise ValueError("ordinary_chat_history_evaluation_task_invalid")
    is_suite = isinstance(task.get("probe_inputs"), list)
    probes = task.get("probe_inputs") if is_suite else [task.get("probe_input")]
    if (not isinstance(probes, list) or not probes
            or any(type(probe) is not int for probe in probes)):
        raise ValueError("ordinary_chat_history_evaluation_task_invalid")
    probe_ids = [digest_payload({"probe_input": probe}) for probe in probes]
    for condition in CONDITIONS:
        reference = result["conditions"][condition]
        artifact = score_artifacts[reference["score_artifact_id"]]
        payload = artifact["score_payload"]
        status = payload.get("status")
        if status in {"correct", "incorrect", "selective", "invalid_answer"}:
            if "probe_count" in payload:
                probe_count = payload.get("probe_count")
                correct_count = payload.get("correct_count")
                if (type(probe_count) is not int or not 1 <= probe_count <= 16
                        or type(correct_count) is not int
                        or not 0 <= correct_count <= probe_count):
                    raise ValueError("ordinary_chat_history_evaluation_suite_score_invalid")
                if status == "invalid_answer":
                    answered_count = abstained_count = None
                else:
                    answered_count = payload.get("answered_count", probe_count)
                    abstained_count = payload.get("abstained_count", 0)
                    if (type(answered_count) is not int
                            or type(abstained_count) is not int
                            or answered_count + abstained_count != probe_count
                            or correct_count > answered_count):
                        raise ValueError(
                            "ordinary_chat_history_evaluation_suite_score_invalid")
            else:
                correct = payload.get("correct")
                if type(correct) is not bool:
                    raise ValueError("ordinary_chat_history_evaluation_scalar_score_invalid")
                probe_count = 1
                correct_count = int(correct)
                answered_count, abstained_count = 1, 0
            scoreable = True
        elif status in {"output_unavailable", "output_truncated"}:
            probe_count = payload.get("probe_count")
            correct_count = answered_count = abstained_count = None
            scoreable = False
        else:
            raise ValueError("ordinary_chat_history_evaluation_score_status_invalid")
        probe_outcomes: list[str] | None
        if not scoreable:
            probe_outcomes = None
        elif status == "invalid_answer":
            probe_outcomes = ["invalid_answer"] * len(probes)
        else:
            answer = payload.get("answer")
            if is_suite:
                if not isinstance(answer, list) or len(answer) != len(probes):
                    raise ValueError("ordinary_chat_history_evaluation_probe_answers_invalid")
                actuals = answer
            else:
                actuals = [answer]
            multiplier, offset = task.get("multiplier"), task.get("offset")
            if type(multiplier) is not int or type(offset) is not int:
                raise ValueError("ordinary_chat_history_evaluation_task_invalid")
            probe_outcomes = []
            for probe, actual in zip(probes, actuals):
                if actual is None:
                    outcome = "abstained"
                elif type(actual) is int:
                    outcome = ("correct" if actual == multiplier * probe + offset
                        else "incorrect")
                else:
                    raise ValueError("ordinary_chat_history_evaluation_probe_answers_invalid")
                probe_outcomes.append(outcome)
        condition_metrics[condition] = {
            "score_artifact_id": reference["score_artifact_id"],
            "score_artifact_digest": reference["score_artifact_digest"],
            "output_digest": reference["output_digest"], "status": status,
            "scoreable": scoreable, "correct_count": correct_count,
            "probe_count": probe_count, "answered_count": answered_count,
            "abstained_count": abstained_count,
            "probe_outcomes": ([{"probe_id": probe_id, "outcome": outcome}
                for probe_id, outcome in zip(probe_ids, probe_outcomes)]
                if probe_outcomes is not None else None),
        }
    comparisons: dict[str, dict[str, Any]] = {}
    for comparison, favored in (
            ("history_present_vs_history_withheld", "history_present"),
            ("history_restored_vs_history_withheld", "history_restored")):
        left, right = condition_metrics[favored], condition_metrics["history_withheld"]
        scoreable = (left["scoreable"] is True and right["scoreable"] is True
            and left["probe_count"] == right["probe_count"]
            and left["probe_outcomes"] is not None
            and right["probe_outcomes"] is not None)
        paired_probe_outcomes = []
        if scoreable:
            for left_probe, right_probe in zip(left["probe_outcomes"],
                    right["probe_outcomes"]):
                if left_probe["probe_id"] != right_probe["probe_id"]:
                    raise ValueError("ordinary_chat_history_evaluation_probe_binding_invalid")
                paired_probe_outcomes.append({
                    "probe_id": left_probe["probe_id"],
                    "favored_outcome": left_probe["outcome"],
                    "reference_outcome": right_probe["outcome"],
                    "correctness_delta": (
                        int(left_probe["outcome"] == "correct")
                        - int(right_probe["outcome"] == "correct")),
                })
        comparisons[comparison] = {
            "favored_condition": favored,
            "reference_condition": "history_withheld",
            "scoreable": scoreable,
            "correct_count_delta": (left["correct_count"] - right["correct_count"]
                if scoreable else None),
            "probe_count": left["probe_count"] if scoreable else None,
            "per_probe_outcomes": paired_probe_outcomes if scoreable else None,
        }
    present, restored = (condition_metrics["history_present"],
        condition_metrics["history_restored"])
    semantic = {
        "schema_version": EVALUATION_SCHEMA,
        "protocol_id": protocol["protocol_id"],
        "protocol_digest": protocol["protocol_digest"],
        "result_id": result["result_id"], "result_digest": result["result_digest"],
        "session_id": protocol["session_id"],
        "task_commitment_digest": protocol["task_commitment_digest"],
        "scoring_plan_digest": protocol["scoring_plan_digest"],
        "scorer_identity_digest": protocol["scorer_identity_digest"],
        "serving_model_identity_digest": protocol["serving_model_identity_digest"],
        "generation_config_digest": protocol["generation_config_digest"],
        "schedule_cohort_digest": protocol["schedule_cohort_digest"],
        "matched_non_history_prompt_digest": prompt_bundle["verification"][
            "matched_non_history_prompt_digest"],
        "developmental_history_prompt_block_digest": prompt_bundle["verification"][
            "developmental_history_prompt_block_digest"],
        "history_present_selection_digest": prompt_bundle["verification"][
            "history_present_selection_digest"],
        "history_restored_selection_digest": prompt_bundle["verification"][
            "history_restored_selection_digest"],
        "trial_index": protocol["trial_index"],
        "condition_order": list(protocol["condition_order"]),
        "condition_order_policy": prompt_bundle["verification"][
            "condition_order_policy"],
        "condition_metrics": condition_metrics, "planned_comparisons": comparisons,
        "restoration_score_stable": (present["correct_count"] == restored["correct_count"]
            and present["probe_count"] == restored["probe_count"]
            if present["scoreable"] and restored["scoreable"] else None),
        "restoration_output_digest_stable": (
            present["output_digest"] == restored["output_digest"]),
        "interpretation_posture": "descriptive_preregistered_task_score:v1",
        "effect_established": False, "improvement_established": False,
        "learning_established": False, "authority": False,
    }
    _validate_json_bound(semantic, maximum_bytes=32_768,
        error_code="ordinary_chat_history_evaluation_over_bound")
    digest = digest_payload(semantic)
    return {**semantic, "evaluation_id": EVALUATION_ID_PREFIX + digest[:24],
        "evaluation_digest": digest}


def verify_ordinary_chat_history_intervention_evaluation(
        evaluation: Mapping[str, Any], *, result: Mapping[str, Any],
        protocol: Mapping[str, Any], prompt_bundle: Mapping[str, Any],
        scoring_plan: Mapping[str, Any],
        score_artifacts: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    rebuilt = build_ordinary_chat_history_intervention_evaluation(
        result=result, protocol=protocol, prompt_bundle=prompt_bundle,
        scoring_plan=scoring_plan, score_artifacts=score_artifacts)
    if dict(evaluation) != rebuilt:
        raise ValueError("ordinary_chat_history_evaluation_digest_mismatch")
    gate_binding = protocol.get("retrieval_gate_binding")
    if gate_binding is not None:
        gate_binding = _verify_retrieval_gate_binding_shape(gate_binding,
            allow_legacy=(protocol.get("schema_version") ==
                PREVIOUS_GATE_PROTOCOL_SCHEMA))
        retrieval_gate_qualification = {
            "binding_digest": gate_binding["binding_digest"],
            "gate_status": gate_binding.get("gate_status",
                "retrieval_gate_passed"),
            "gate_qualification_posture": gate_binding.get(
                "gate_qualification_posture", "plain_gate_pass"),
            "qualification_bound_by_protocol_digest":
                protocol.get("protocol_digest")}
    else:
        retrieval_gate_qualification = None
    return {"schema_version": "sentientos.ordinary_chat_history_evaluation_verification:v1",
        "evaluation_id": evaluation["evaluation_id"],
        "evaluation_digest": evaluation["evaluation_digest"],
        "result_id": result["result_id"], "score_semantics_verified": True,
        "retrieval_gate_qualification": retrieval_gate_qualification,
        "effect_established": False, "improvement_established": False,
        "learning_established": False, "authority": False}


def _restoration_probe_outcomes(evaluation: Mapping[str, Any]
        ) -> tuple[bool | None, list[dict[str, Any]] | None]:
    metrics = evaluation.get("condition_metrics")
    if not isinstance(metrics, Mapping):
        raise ValueError("ordinary_chat_history_restoration_metrics_invalid")
    present, restored = metrics.get("history_present"), metrics.get("history_restored")
    if (not isinstance(present, Mapping) or not isinstance(restored, Mapping)
            or type(present.get("scoreable")) is not bool
            or type(restored.get("scoreable")) is not bool):
        raise ValueError("ordinary_chat_history_restoration_metrics_invalid")
    expected_output_stable = (present.get("output_digest")
        == restored.get("output_digest"))
    if (not isinstance(present.get("output_digest"), str)
            or _HEX_DIGEST.fullmatch(present["output_digest"]) is None
            or not isinstance(restored.get("output_digest"), str)
            or _HEX_DIGEST.fullmatch(restored["output_digest"]) is None
            or evaluation.get("restoration_output_digest_stable")
                is not expected_output_stable):
        raise ValueError("ordinary_chat_history_restoration_output_digest_mismatch")
    allowed_outcomes = {"correct", "incorrect", "abstained", "invalid_answer"}
    rows_by_condition: dict[str, list[Mapping[str, Any]] | None] = {}
    for condition_id, condition in (("history_present", present),
            ("history_restored", restored)):
        rows = condition.get("probe_outcomes")
        if condition["scoreable"] is not True:
            if rows is not None or condition.get("correct_count") is not None:
                raise ValueError("ordinary_chat_history_restoration_score_mismatch")
            rows_by_condition[condition_id] = None
            continue
        if (not isinstance(rows, list) or not rows
                or any(not isinstance(row, Mapping)
                    or set(row) != {"probe_id", "outcome"}
                    or not isinstance(row.get("probe_id"), str)
                    or _HEX_DIGEST.fullmatch(row["probe_id"]) is None
                    or not isinstance(row.get("outcome"), str)
                    or row.get("outcome") not in allowed_outcomes
                    for row in rows)
                or len({row["probe_id"] for row in rows}) != len(rows)):
            raise ValueError("ordinary_chat_history_restoration_probe_outcomes_invalid")
        if (type(condition.get("probe_count")) is not int
                or condition["probe_count"] != len(rows)
                or type(condition.get("correct_count")) is not int
                or condition["correct_count"] != sum(
                    row["outcome"] == "correct" for row in rows)):
            raise ValueError("ordinary_chat_history_restoration_score_mismatch")
        rows_by_condition[condition_id] = rows
    if present["scoreable"] is not True or restored["scoreable"] is not True:
        if evaluation.get("restoration_score_stable") is not None:
            raise ValueError("ordinary_chat_history_restoration_score_mismatch")
        return None, None
    present_rows, restored_rows = (rows_by_condition["history_present"],
        rows_by_condition["history_restored"])
    if present_rows is None or restored_rows is None:
        raise ValueError("ordinary_chat_history_restoration_probe_outcomes_invalid")
    if ([row["probe_id"] for row in present_rows]
            != [row["probe_id"] for row in restored_rows]):
        raise ValueError("ordinary_chat_history_restoration_probe_alignment_invalid")
    expected_score_stable = (
        present["correct_count"] == restored["correct_count"]
        and present["probe_count"] == restored["probe_count"])
    if evaluation.get("restoration_score_stable") is not expected_score_stable:
        raise ValueError("ordinary_chat_history_restoration_score_mismatch")
    transitions = [{
        "probe_id": present_row["probe_id"],
        "history_present_outcome": present_row["outcome"],
        "history_restored_outcome": restored_row["outcome"],
    } for present_row, restored_row in zip(present_rows, restored_rows)]
    return (all(row["history_present_outcome"]
        == row["history_restored_outcome"] for row in transitions), transitions)


def build_ordinary_chat_history_intervention_cohort_summary(
        evaluations: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Aggregate a complete, same-model sequence of counterbalanced trials.

    Inputs must be evaluation artifacts returned by the store's verified
    ``load_evaluation`` path. The summary validates their content digests and
    exact six-trial schedule, while retaining every trial-level missing score.
    """
    if (not isinstance(evaluations, (list, tuple)) or len(evaluations) < 6
            or len(evaluations) > 4096 or len(evaluations) % 6 != 0):
        raise ValueError("ordinary_chat_history_cohort_incomplete_blocks")
    identity_fields = ("session_id", "task_commitment_digest",
        "scoring_plan_digest", "scorer_identity_digest",
        "serving_model_identity_digest", "generation_config_digest",
        "schedule_cohort_digest",
        "matched_non_history_prompt_digest",
        "developmental_history_prompt_block_digest",
        "history_present_selection_digest",
        "history_restored_selection_digest")
    expected_fields = {"schema_version", "protocol_id", "protocol_digest",
        "result_id", "result_digest", "session_id", "task_commitment_digest",
        "scoring_plan_digest", "scorer_identity_digest",
        "serving_model_identity_digest", "generation_config_digest",
        "schedule_cohort_digest",
        "matched_non_history_prompt_digest",
        "developmental_history_prompt_block_digest",
        "history_present_selection_digest", "history_restored_selection_digest",
        "trial_index",
        "condition_order", "condition_order_policy", "condition_metrics",
        "planned_comparisons", "restoration_score_stable",
        "restoration_output_digest_stable", "interpretation_posture",
        "effect_established", "improvement_established", "learning_established",
        "authority", "evaluation_id", "evaluation_digest"}
    normalized: list[Mapping[str, Any]] = []
    seen_indices: set[int] = set()
    cohort_identity: tuple[str, ...] | None = None
    for evaluation in evaluations:
        if (not isinstance(evaluation, Mapping)
                or set(evaluation) != expected_fields
                or evaluation.get("schema_version") != EVALUATION_SCHEMA
                or evaluation.get("interpretation_posture")
                    != "descriptive_preregistered_task_score:v1"
                or any(evaluation.get(key) is not False for key in
                    ("effect_established", "improvement_established",
                     "learning_established", "authority"))):
            raise ValueError("ordinary_chat_history_cohort_evaluation_invalid")
        semantic = {key: value for key, value in evaluation.items()
            if key not in {"evaluation_id", "evaluation_digest"}}
        digest = digest_payload(semantic)
        if (evaluation.get("evaluation_digest") != digest
                or evaluation.get("evaluation_id")
                    != EVALUATION_ID_PREFIX + digest[:24]):
            raise ValueError("ordinary_chat_history_cohort_evaluation_digest_invalid")
        trial_index = evaluation.get("trial_index")
        order_policy = evaluation.get("condition_order_policy")
        order_seed_digest = evaluation.get("schedule_cohort_digest")
        try:
            expected_order = ordinary_chat_history_condition_order(
                trial_index, policy=order_policy,
                randomization_seed_digest=(order_seed_digest
                    if order_policy == "seeded_balanced_six_permutations:v1"
                    else None))
        except ValueError:
            expected_order = None
        if (type(trial_index) is not int or not 0 <= trial_index < MAX_SCHEDULED_TRIALS
                or trial_index in seen_indices
                or order_policy not in {"balanced_six_permutations:v1",
                    "seeded_balanced_six_permutations:v1"}
                or evaluation.get("condition_order") != expected_order
                or not isinstance(evaluation.get("condition_metrics"), Mapping)
                or set(evaluation["condition_metrics"]) != set(CONDITIONS)
                or not isinstance(evaluation.get("planned_comparisons"), Mapping)
                or set(evaluation["planned_comparisons"])
                    != set(PLANNED_COMPARISONS)):
            raise ValueError("ordinary_chat_history_cohort_schedule_invalid")
        seen_indices.add(trial_index)
        raw_identity = tuple(evaluation.get(key) for key in identity_fields)
        if (any(not isinstance(value, str) or _HEX_DIGEST.fullmatch(value) is None
                    for value in raw_identity[1:])
                or not isinstance(raw_identity[0], str)
                or _SESSION_ID.fullmatch(raw_identity[0]) is None):
            raise ValueError("ordinary_chat_history_cohort_identity_invalid")
        identity = cast(tuple[str, ...], raw_identity)
        if cohort_identity is None:
            cohort_identity = identity
        elif identity != cohort_identity:
            raise ValueError("ordinary_chat_history_cohort_identity_mismatch")
        normalized.append(evaluation)
    if cohort_identity is None:
        raise ValueError("ordinary_chat_history_cohort_identity_invalid")
    ordered = sorted(normalized, key=lambda item: item["trial_index"])
    indices = [item["trial_index"] for item in ordered]
    if indices != list(range(len(indices))):
        raise ValueError("ordinary_chat_history_cohort_trial_sequence_incomplete")
    trial_deltas: dict[str, list[dict[str, Any]]] = {
        comparison: [] for comparison in PLANNED_COMPARISONS}
    restoration_stable: list[bool] = []
    restoration_output_stable: list[bool] = []
    restoration_probe_stable: list[bool] = []
    restoration_probe_per_trial: list[dict[str, Any]] = []
    restoration_probe_accumulators: dict[str, dict[str, Any]] = {}
    for evaluation in ordered:
        for comparison, favored in (
                ("history_present_vs_history_withheld", "history_present"),
                ("history_restored_vs_history_withheld", "history_restored")):
            item = evaluation["planned_comparisons"][comparison]
            if (not isinstance(item, Mapping)
                    or set(item) != {"favored_condition", "reference_condition",
                        "scoreable", "correct_count_delta", "probe_count",
                        "per_probe_outcomes"}
                    or item.get("favored_condition") != favored
                    or item.get("reference_condition") != "history_withheld"
                    or type(item.get("scoreable")) is not bool
                    or (item.get("scoreable") is True
                        and (type(item.get("correct_count_delta")) is not int
                            or type(item.get("probe_count")) is not int
                            or item["probe_count"] < 1
                            or abs(item["correct_count_delta"]) > item["probe_count"]))
                    or (item.get("scoreable") is False
                        and (item.get("correct_count_delta") is not None
                            or item.get("probe_count") is not None
                            or item.get("per_probe_outcomes") is not None))
                    or (item.get("scoreable") is True
                        and (not isinstance(item.get("per_probe_outcomes"), list)
                            or len(item["per_probe_outcomes"]) != item["probe_count"]
                            or any(not isinstance(probe, Mapping)
                                or set(probe) != {"probe_id", "favored_outcome",
                                    "reference_outcome", "correctness_delta"}
                                or not isinstance(probe.get("probe_id"), str)
                                or _HEX_DIGEST.fullmatch(probe["probe_id"]) is None
                                or not isinstance(probe.get("favored_outcome"), str)
                                or probe.get("favored_outcome") not in {
                                    "correct", "incorrect", "abstained", "invalid_answer"}
                                or not isinstance(probe.get("reference_outcome"), str)
                                or probe.get("reference_outcome") not in {
                                    "correct", "incorrect", "abstained", "invalid_answer"}
                                or type(probe.get("correctness_delta")) is not int
                                or probe["correctness_delta"] != (
                                    int(probe["favored_outcome"] == "correct")
                                    - int(probe["reference_outcome"] == "correct"))
                                for probe in item["per_probe_outcomes"])) )):
                raise ValueError("ordinary_chat_history_cohort_comparison_invalid")
            trial_deltas[comparison].append({
                "trial_index": evaluation["trial_index"],
                "condition_order": list(evaluation["condition_order"]),
                "scoreable": item["scoreable"],
                "correct_count_delta": item["correct_count_delta"],
                "probe_count": item["probe_count"],
                "per_probe_outcomes": item["per_probe_outcomes"],
            })
        stable = evaluation.get("restoration_score_stable")
        if stable is not None:
            if type(stable) is not bool:
                raise ValueError("ordinary_chat_history_cohort_restoration_invalid")
            restoration_stable.append(stable)
        output_stable = evaluation.get("restoration_output_digest_stable")
        if type(output_stable) is not bool:
            raise ValueError("ordinary_chat_history_cohort_restoration_invalid")
        restoration_output_stable.append(output_stable)
        probe_stable, probe_transitions = _restoration_probe_outcomes(evaluation)
        if probe_stable is not None:
            restoration_probe_stable.append(probe_stable)
            if probe_transitions is None:
                raise ValueError("ordinary_chat_history_restoration_probe_outcomes_invalid")
            restoration_probe_per_trial.append({
                "trial_index": evaluation["trial_index"],
                "condition_order": list(evaluation["condition_order"]),
                "scoreable": True,
                "score_stable": evaluation["restoration_score_stable"],
                "output_digest_stable": output_stable,
                "pattern_stable": probe_stable,
                "per_probe_outcomes": probe_transitions,
            })
            for transition in probe_transitions:
                probe_id = transition["probe_id"]
                accumulator = restoration_probe_accumulators.setdefault(probe_id, {
                    "probe_id": probe_id, "paired_trial_count": 0,
                    "same_outcome_count": 0, "changed_outcome_count": 0,
                    "outcome_pair_counts": {},
                })
                accumulator["paired_trial_count"] += 1
                same_outcome = (transition["history_present_outcome"]
                    == transition["history_restored_outcome"])
                accumulator["same_outcome_count"] += int(same_outcome)
                accumulator["changed_outcome_count"] += int(not same_outcome)
                pair = (transition["history_present_outcome"] + "_vs_"
                    + transition["history_restored_outcome"])
                accumulator["outcome_pair_counts"][pair] = (
                    accumulator["outcome_pair_counts"].get(pair, 0) + 1)
        else:
            restoration_probe_per_trial.append({
                "trial_index": evaluation["trial_index"],
                "condition_order": list(evaluation["condition_order"]),
                "scoreable": False,
                "score_stable": None,
                "output_digest_stable": output_stable,
                "pattern_stable": None,
                "per_probe_outcomes": None,
            })
    aggregate: dict[str, dict[str, Any]] = {}
    condition_orders = tuple(tuple(ordinary_chat_history_condition_order(index))
        for index in range(6))
    if len(set(condition_orders)) != 6:
        raise ValueError("ordinary_chat_history_cohort_schedule_permutations_invalid")
    expected_trials_per_order = len(ordered) // 6
    favored_conditions = {
        "history_present_vs_history_withheld": "history_present",
        "history_restored_vs_history_withheld": "history_restored",
    }
    for comparison, rows in trial_deltas.items():
        scoreable_rows = [row for row in rows if row["scoreable"]]
        probe_accumulators: dict[str, dict[str, Any]] = {}
        expected_probe_ids: tuple[str, ...] | None = None
        for row in scoreable_rows:
            current_probe_ids = tuple(probe["probe_id"]
                for probe in row["per_probe_outcomes"])
            if (len(set(current_probe_ids)) != len(current_probe_ids)
                    or len(current_probe_ids) != row["probe_count"]
                    or (expected_probe_ids is not None
                        and current_probe_ids != expected_probe_ids)):
                raise ValueError("ordinary_chat_history_cohort_probe_alignment_invalid")
            expected_probe_ids = current_probe_ids
            for probe in row["per_probe_outcomes"]:
                probe_id = probe["probe_id"]
                accumulator = probe_accumulators.setdefault(probe_id, {
                    "probe_id": probe_id, "paired_trial_count": 0,
                    "favored_correct_count": 0, "reference_correct_count": 0,
                    "correctness_delta_sum": 0, "outcome_pair_counts": {},
                })
                accumulator["paired_trial_count"] += 1
                accumulator["favored_correct_count"] += int(
                    probe["favored_outcome"] == "correct")
                accumulator["reference_correct_count"] += int(
                    probe["reference_outcome"] == "correct")
                accumulator["correctness_delta_sum"] += probe["correctness_delta"]
                pair = probe["favored_outcome"] + "_vs_" + probe["reference_outcome"]
                accumulator["outcome_pair_counts"][pair] = (
                    accumulator["outcome_pair_counts"].get(pair, 0) + 1)
        if scoreable_rows and sum(item["correctness_delta_sum"]
                for item in probe_accumulators.values()) != sum(
                    row["correct_count_delta"] for row in scoreable_rows):
            raise ValueError("ordinary_chat_history_cohort_probe_delta_mismatch")
        paired_observations = [probe for row in scoreable_rows
            for probe in row["per_probe_outcomes"]]
        outcome_transitions: dict[str, int] = {}
        for probe in paired_observations:
            pair = probe["favored_outcome"] + "_vs_" + probe["reference_outcome"]
            outcome_transitions[pair] = outcome_transitions.get(pair, 0) + 1
        probe_summaries = sorted(probe_accumulators.values(),
            key=lambda item: item["probe_id"])
        order_strata = []
        for condition_order in condition_orders:
            order_rows = [row for row in rows
                if tuple(row["condition_order"]) == condition_order]
            if len(order_rows) != expected_trials_per_order:
                raise ValueError("ordinary_chat_history_cohort_schedule_balance_invalid")
            scoreable_order_rows = [row for row in order_rows if row["scoreable"]]
            order_probe_outcomes = [probe for row in scoreable_order_rows
                for probe in row["per_probe_outcomes"]]
            favored_condition = favored_conditions[comparison]
            order_probe_summaries = []
            order_probe_ids = sorted({probe["probe_id"]
                for probe in order_probe_outcomes})
            for probe_id in order_probe_ids:
                probe_rows = [probe for probe in order_probe_outcomes
                    if probe["probe_id"] == probe_id]
                order_pair_counts: dict[str, int] = {}
                for probe in probe_rows:
                    pair = (probe["favored_outcome"] + "_vs_"
                        + probe["reference_outcome"])
                    order_pair_counts[pair] = order_pair_counts.get(pair, 0) + 1
                order_probe_summaries.append({
                    "probe_id": probe_id,
                    "paired_trial_count": len(probe_rows),
                    "favored_correct_count": sum(
                        probe["favored_outcome"] == "correct"
                        for probe in probe_rows),
                    "reference_correct_count": sum(
                        probe["reference_outcome"] == "correct"
                        for probe in probe_rows),
                    "correctness_delta_sum": sum(
                        probe["correctness_delta"] for probe in probe_rows),
                    "outcome_pair_counts": order_pair_counts,
                })
            order_strata.append({
                "condition_order": list(condition_order),
                "favored_condition_position": condition_order.index(favored_condition),
                "reference_condition_position": condition_order.index(
                    "history_withheld"),
                "trial_count": len(order_rows),
                "scoreable_trial_count": len(scoreable_order_rows),
                "correct_count_delta_sum": sum(
                    row["correct_count_delta"] for row in scoreable_order_rows),
                "probe_count_sum": sum(
                    row["probe_count"] for row in scoreable_order_rows),
                "favored_correctness_gain_count": sum(
                    probe["correctness_delta"] == 1
                    for probe in order_probe_outcomes),
                "favored_correctness_loss_count": sum(
                    probe["correctness_delta"] == -1
                    for probe in order_probe_outcomes),
                "correctness_tie_count": sum(
                    probe["correctness_delta"] == 0
                    for probe in order_probe_outcomes),
                "per_probe_summary": order_probe_summaries,
            })
        aggregate[comparison] = {
            "trial_count": len(rows), "scoreable_trial_count": len(scoreable_rows),
            "paired_probe_observation_count": len(paired_observations),
            "favored_correctness_gain_count": sum(
                probe["correctness_delta"] == 1 for probe in paired_observations),
            "favored_correctness_loss_count": sum(
                probe["correctness_delta"] == -1 for probe in paired_observations),
            "correctness_tie_count": sum(
                probe["correctness_delta"] == 0 for probe in paired_observations),
            "outcome_transition_counts": outcome_transitions,
            "order_stratified_summary": order_strata,
            "correct_count_delta_sum": sum(row["correct_count_delta"]
                for row in scoreable_rows),
            "probe_count_sum": sum(row["probe_count"] for row in scoreable_rows),
            "per_probe_summary": probe_summaries,
            "per_probe_outcomes": [row["per_probe_outcomes"]
                for row in rows],
            "per_trial": rows,
        }
    restoration_order_strata = []
    for condition_order in condition_orders:
        order_rows = [row for row in restoration_probe_per_trial
            if tuple(row["condition_order"]) == condition_order]
        if len(order_rows) != expected_trials_per_order:
            raise ValueError("ordinary_chat_history_cohort_schedule_balance_invalid")
        scoreable_score_rows = [row for row in order_rows
            if row["score_stable"] is not None]
        scoreable_pattern_rows = [row for row in order_rows if row["scoreable"]]
        order_probe_accumulators: dict[str, dict[str, Any]] = {}
        for row in scoreable_pattern_rows:
            for transition in row["per_probe_outcomes"]:
                probe_id = transition["probe_id"]
                accumulator = order_probe_accumulators.setdefault(probe_id, {
                    "probe_id": probe_id, "paired_trial_count": 0,
                    "same_outcome_count": 0, "changed_outcome_count": 0,
                    "outcome_pair_counts": {},
                })
                accumulator["paired_trial_count"] += 1
                same_outcome = (transition["history_present_outcome"]
                    == transition["history_restored_outcome"])
                accumulator["same_outcome_count"] += int(same_outcome)
                accumulator["changed_outcome_count"] += int(not same_outcome)
                pair = (transition["history_present_outcome"] + "_vs_"
                    + transition["history_restored_outcome"])
                accumulator["outcome_pair_counts"][pair] = (
                    accumulator["outcome_pair_counts"].get(pair, 0) + 1)
        restoration_order_strata.append({
            "condition_order": list(condition_order),
            "trial_count": len(order_rows),
            "score_stability_count": sum(
                row["score_stable"] is True for row in scoreable_score_rows),
            "score_stability_denominator": len(scoreable_score_rows),
            "output_digest_stability_count": sum(
                row["output_digest_stable"] is True for row in order_rows),
            "output_digest_stability_denominator": len(order_rows),
            "probe_pattern_stability_count": sum(
                row["pattern_stable"] is True for row in scoreable_pattern_rows),
            "probe_pattern_stability_denominator": len(scoreable_pattern_rows),
            "per_probe_summary": sorted(order_probe_accumulators.values(),
                key=lambda item: item["probe_id"]),
        })
    semantic = {"schema_version": COHORT_SUMMARY_SCHEMA,
        "session_id": cohort_identity[0],
        "task_commitment_digest": cohort_identity[1],
        "scoring_plan_digest": cohort_identity[2],
        "scorer_identity_digest": cohort_identity[3],
        "serving_model_identity_digest": cohort_identity[4],
        "generation_config_digest": cohort_identity[5],
        "schedule_cohort_digest": cohort_identity[6],
        "matched_non_history_prompt_digest": cohort_identity[7],
        "developmental_history_prompt_block_digest": cohort_identity[8],
        "history_present_selection_digest": cohort_identity[9],
        "history_restored_selection_digest": cohort_identity[10],
        "trial_count": len(ordered), "counterbalance_block_count": len(ordered) // 6,
        "trial_indices": indices, "trial_evaluation_digests": [
            item["evaluation_digest"] for item in ordered],
        "planned_comparisons": aggregate,
        "restoration_score_stability_count": sum(restoration_stable),
        "restoration_score_stability_denominator": len(restoration_stable),
        "restoration_output_digest_stability_count": sum(
            restoration_output_stable),
        "restoration_output_digest_stability_denominator": len(
            restoration_output_stable),
        "restoration_probe_pattern_stability_count": sum(restoration_probe_stable),
        "restoration_probe_pattern_stability_denominator": len(
            restoration_probe_stable),
        "restoration_probe_pattern_stability_per_trial": restoration_probe_per_trial,
        "restoration_probe_summary": sorted(
            restoration_probe_accumulators.values(), key=lambda item: item["probe_id"]),
        "restoration_order_stratified_summary": restoration_order_strata,
        "interpretation_posture": "descriptive_complete_counterbalanced_blocks:v1",
        "effect_established": False, "improvement_established": False,
        "learning_established": False, "authority": False}
    _validate_json_bound(semantic, maximum_bytes=1_048_576,
        error_code="ordinary_chat_history_cohort_summary_over_bound")
    digest = digest_payload(semantic)
    return {**semantic, "summary_id": COHORT_SUMMARY_ID_PREFIX + digest[:24],
        "summary_digest": digest}


def verify_ordinary_chat_history_intervention_cohort_summary(
        summary: Mapping[str, Any], *,
        evaluations: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    rebuilt = build_ordinary_chat_history_intervention_cohort_summary(evaluations)
    legacy_schema = (summary.get("schema_version")
        if isinstance(summary, Mapping) else None)
    if legacy_schema in LEGACY_COHORT_SUMMARY_SCHEMAS:
        legacy_semantic = {key: value for key, value in rebuilt.items()
            if key not in {"summary_id", "summary_digest"}}
        legacy_semantic["schema_version"] = legacy_schema
        legacy_semantic.pop("restoration_order_stratified_summary", None)
        if legacy_schema != "sentientos.ordinary_chat_history_cohort_summary:v5":
            for key in (
                    "restoration_probe_pattern_stability_count",
                    "restoration_probe_pattern_stability_denominator",
                    "restoration_probe_pattern_stability_per_trial",
                    "restoration_probe_summary",
                    "restoration_output_digest_stability_count",
                    "restoration_output_digest_stability_denominator"):
                legacy_semantic.pop(key, None)
        comparisons = legacy_semantic["planned_comparisons"]
        for comparison in comparisons.values():
            if legacy_schema == "sentientos.ordinary_chat_history_cohort_summary:v2":
                comparison.pop("order_stratified_summary", None)
                for row in comparison["per_trial"]:
                    row.pop("condition_order", None)
            elif legacy_schema == "sentientos.ordinary_chat_history_cohort_summary:v3":
                for order_row in comparison["order_stratified_summary"]:
                    order_row.pop("per_probe_summary", None)
        legacy_digest = digest_payload(legacy_semantic)
        rebuilt = {**legacy_semantic,
            "summary_id": COHORT_SUMMARY_ID_PREFIX + legacy_digest[:24],
            "summary_digest": legacy_digest}
    if dict(summary) != rebuilt:
        raise ValueError("ordinary_chat_history_cohort_summary_digest_mismatch")
    return {"schema_version": "sentientos.ordinary_chat_history_cohort_summary_verification:v1",
        "summary_id": summary["summary_id"],
        "summary_digest": summary["summary_digest"],
        "trial_count": summary["trial_count"],
        "evaluation_digests_bound": True,
        "effect_established": False, "improvement_established": False,
        "learning_established": False, "authority": False}


def execute_ordinary_chat_history_intervention(*, protocol: Mapping[str, Any],
        prompt_bundle: Mapping[str, Any],
        invoke: Callable[..., Mapping[str, Any]],
        verify_invocation_receipt: Callable[..., Mapping[str, Any]],
        score_blinded: Callable[..., Mapping[str, Any]],
        store: Any) -> dict[str, Any]:
    """Run three matched conditions through explicit serving and scoring owners.

    This function has no model access of its own. ``invoke`` and receipt
    verification are separate required capabilities. Outputs remain in memory
    only long enough to be scored; the returned artifact contains digests and
    externally persisted evidence references, not output text or scores.
    """
    if (not all(callable(value) for value in
            (invoke, verify_invocation_receipt, score_blinded))
            or not callable(getattr(store, "load_protocol", None))
            or not callable(getattr(store, "load_scoring_plan", None))
            or not callable(getattr(store, "load_score_artifact", None))
            or not callable(getattr(store, "claim_execution", None))):
        raise ValueError("ordinary_chat_history_runner_owner_required")
    protocol_check = verify_ordinary_chat_history_intervention_protocol(
        protocol, prompt_bundle=prompt_bundle)
    if protocol.get("schema_version") not in SCHEDULED_PROTOCOL_SCHEMAS:
        raise ValueError("ordinary_chat_history_runner_requires_current_protocol")
    persisted_protocol = store.load_protocol(protocol["protocol_id"],
        prompt_bundle=prompt_bundle, require_schedule=True)
    if dict(persisted_protocol) != dict(protocol):
        raise ValueError("ordinary_chat_history_runner_protocol_not_persisted")
    scoring_plan = store.load_scoring_plan(protocol=protocol,
        prompt_bundle=prompt_bundle)
    verify_ordinary_chat_history_objective_scoring_plan(
        scoring_plan, protocol=protocol, prompt_bundle=prompt_bundle)
    store.claim_execution(protocol=protocol, prompt_bundle=prompt_bundle)
    prompts = prompt_bundle.get("prompts")
    if not isinstance(prompts, Mapping):
        raise ValueError("ordinary_chat_history_runner_prompt_bundle_invalid")
    outputs: dict[str, str] = {}
    condition_evidence: dict[str, dict[str, str]] = {}
    for condition in protocol_check["condition_order"]:
        prompt = prompts.get(condition)
        prompt_digest = protocol["condition_prompt_digests"][condition]
        invoked = invoke(condition=condition, prompt=prompt, protocol=dict(protocol))
        if (not isinstance(invoked, Mapping)
                or set(invoked) != {"output_text", "invocation_receipt_id",
                    "invocation_receipt_digest"}
                or not isinstance(invoked.get("output_text"), str)
                or not invoked.get("output_text")
                or len(invoked["output_text"].encode("utf-8")) > 65_536):
            raise ValueError("ordinary_chat_history_runner_invocation_invalid")
        output_text = invoked["output_text"]
        output_digest = digest_payload({"output": output_text})
        receipt_id = invoked.get("invocation_receipt_id")
        receipt_digest = invoked.get("invocation_receipt_digest")
        if (not isinstance(receipt_id, str) or _RUN_ID.fullmatch(receipt_id) is None
                or not isinstance(receipt_digest, str)
                or _HEX_DIGEST.fullmatch(receipt_digest) is None):
            raise ValueError("ordinary_chat_history_runner_receipt_reference_invalid")
        receipt = verify_invocation_receipt(condition=condition,
            receipt_id=receipt_id, receipt_digest=receipt_digest,
            protocol=dict(protocol), expected_prompt_digest=prompt_digest,
            expected_output_digest=output_digest)
        _verify_invocation_summary(receipt, receipt_id=receipt_id,
            receipt_digest=receipt_digest, protocol=protocol,
            prompt_digest=prompt_digest, output_digest=output_digest)
        outputs[condition] = output_text
        condition_evidence[condition] = {
            "prompt_digest": prompt_digest,
            "output_digest": output_digest,
            "invocation_receipt_id": receipt_id,
            "invocation_receipt_digest": receipt_digest,
        }

    sample_ids = {condition: "blind-sample-" + secrets.token_hex(16)
        for condition in CONDITIONS}
    samples = [{"sample_id": sample_ids[condition],
        "output_digest": condition_evidence[condition]["output_digest"],
        "output_text": outputs[condition]} for condition in CONDITIONS]
    secrets.SystemRandom().shuffle(samples)
    scoring = score_blinded(scoring_plan_digest=protocol["scoring_plan_digest"],
        samples=samples)
    score_map = scoring.get("score_artifacts") if isinstance(scoring, Mapping) else None
    if (not isinstance(scoring, Mapping)
            or scoring.get("scoring_plan_digest") != protocol["scoring_plan_digest"]
            or scoring.get("scorer_identity_digest")
                != protocol.get("scorer_identity_digest")
            or scoring.get("blinding_posture") != "condition_blinded_independent_score:v1"
            or not isinstance(score_map, Mapping)
            or set(score_map) != set(sample_ids.values())
            or any(not isinstance(score_map.get(sample_id), Mapping)
                or set(score_map[sample_id]) != {"score_artifact_id",
                    "score_artifact_digest"}
                or not isinstance(score_map[sample_id].get("score_artifact_id"), str)
                or len(score_map[sample_id]["score_artifact_id"])
                    != len(SCORE_ID_PREFIX) + 24
                or not score_map[sample_id]["score_artifact_id"].startswith(SCORE_ID_PREFIX)
                or re.fullmatch(r"[0-9a-f]{24}",
                    score_map[sample_id]["score_artifact_id"][len(SCORE_ID_PREFIX):]) is None
                or not isinstance(score_map[sample_id].get("score_artifact_digest"), str)
                or _HEX_DIGEST.fullmatch(score_map[sample_id]["score_artifact_digest"]) is None
                for sample_id in sample_ids.values())):
        raise ValueError("ordinary_chat_history_runner_scoring_verification_failed")
    score_artifacts: dict[str, Mapping[str, Any]] = {}
    for condition in CONDITIONS:
        references = score_map[sample_ids[condition]]
        artifact = store.load_score_artifact(references["score_artifact_id"],
            protocol=protocol, prompt_bundle=prompt_bundle)
        checked = verify_ordinary_chat_history_score_artifact(artifact,
            protocol=protocol, scoring_plan=scoring_plan,
            prompt_bundle=prompt_bundle)
        if (artifact.get("sample_id") != sample_ids[condition]
                or checked["score_artifact_digest"]
                    != references["score_artifact_digest"]
                or checked["output_digest"]
                    != condition_evidence[condition]["output_digest"]):
            raise ValueError("ordinary_chat_history_runner_score_artifact_mismatch")
        condition_evidence[condition].update(references)
        score_artifacts[references["score_artifact_id"]] = artifact
    result = build_ordinary_chat_history_intervention_result(
        protocol=protocol, prompt_bundle=prompt_bundle,
        conditions=condition_evidence)
    verify_ordinary_chat_history_intervention_result(result,
        protocol=protocol, prompt_bundle=prompt_bundle,
        score_artifacts=score_artifacts, scoring_plan=scoring_plan,
        invocation_receipt_verifier=verify_invocation_receipt)
    return result


class OrdinaryChatHistoryChatInferenceAdapter:
    """Adapt an existing governed chat inference owner to the runner contract.

    The adapter neither creates nor loads a model. It uses the injected chat
    inference owner and its persisted-receipt verifier, bound to the source
    conversation turn recorded in the protocol.
    """

    def __init__(self, inference: Any, *, budget: LocalModelInvocationBudget,
            caller_linkage: Mapping[str, Any] | None = None) -> None:
        if (not callable(getattr(inference, "generate", None))
                or not callable(getattr(inference,
                    "current_conversation_model_identity", None))
                or not callable(getattr(inference, "verify_stored_chat_invocation", None))
                or not isinstance(budget, LocalModelInvocationBudget)
                or (caller_linkage is not None and not isinstance(caller_linkage, Mapping))):
            raise ValueError("ordinary_chat_history_chat_inference_owner_invalid")
        _validate_json_bound(dict(caller_linkage or {}), maximum_bytes=16_384,
            error_code="ordinary_chat_history_chat_linkage_invalid")
        self._inference = inference
        self._budget = budget
        self._caller_linkage = dict(caller_linkage or {})

    def invoke(self, *, condition: str, prompt: str,
            protocol: Mapping[str, Any]) -> Mapping[str, Any]:
        if condition not in CONDITIONS or not isinstance(prompt, str):
            raise ValueError("ordinary_chat_history_chat_invocation_invalid")
        if digest_payload({"prompt": prompt}) != protocol.get(
                "condition_prompt_digests", {}).get(condition):
            raise ValueError("ordinary_chat_history_chat_prompt_binding_invalid")
        observed_identity = self._inference.current_conversation_model_identity()
        expected_identity = protocol.get("serving_model_identity")
        if (not isinstance(observed_identity, Mapping)
                or not isinstance(expected_identity, Mapping)
                or dict(observed_identity) != dict(expected_identity)):
            raise ValueError("ordinary_chat_history_chat_model_identity_changed")
        session_id = protocol.get("session_id")
        user_turn_id = protocol.get("source_user_turn_id")
        if (not isinstance(session_id, str) or not isinstance(user_turn_id, str)
                or ("session_id" in self._caller_linkage
                    and self._caller_linkage["session_id"] != session_id)
                or ("user_turn_id" in self._caller_linkage
                    and self._caller_linkage["user_turn_id"] != user_turn_id)):
            raise ValueError("ordinary_chat_history_chat_source_binding_invalid")
        linkage = {**self._caller_linkage, "session_id": session_id,
            "user_turn_id": user_turn_id,
            INTERVENTION_LINKAGE_KEY: {"protocol_id": protocol.get("protocol_id"),
                "protocol_digest": protocol.get("protocol_digest"),
                "condition": condition}}
        # Keep the invocation owner's bounded correlation field independent of
        # the caller-supplied run ID length. The immutable protocol ID already
        # commits to the run, source turn, prompts, and trial schedule.
        protocol_id = protocol.get("protocol_id")
        trial_index = protocol.get("trial_index")
        if (not isinstance(protocol_id, str) or not protocol_id
                or type(trial_index) is not int or trial_index < 0):
            raise ValueError("ordinary_chat_history_chat_protocol_binding_invalid")
        correlation = (f"ordinary-history:{protocol_id[-24:]}:{trial_index}:"
            f"{condition}")
        receipt = self._inference.generate(prompt=prompt, caller="chat_service",
            correlation_id=correlation, budget=self._budget,
            caller_linkage=linkage)
        output_text = getattr(receipt, "output_text", None)
        receipt_id = getattr(receipt, "receipt_id", None)
        receipt_digest = getattr(receipt, "receipt_digest", None)
        output_digest = getattr(receipt, "output_digest", None)
        if (not isinstance(output_text, str) or not output_text
                or not isinstance(receipt_id, str)
                or not isinstance(receipt_digest, str)
                or not isinstance(output_digest, str)
                or output_digest != digest_payload({"output": output_text})):
            raise ValueError("ordinary_chat_history_chat_receipt_invalid")
        return {"output_text": output_text, "invocation_receipt_id": receipt_id,
            "invocation_receipt_digest": receipt_digest}

    def verify_invocation_receipt(self, *, condition: str, receipt_id: str,
            receipt_digest: str, protocol: Mapping[str, Any],
            expected_prompt_digest: str,
            expected_output_digest: str) -> Mapping[str, Any]:
        if condition not in CONDITIONS:
            raise ValueError("ordinary_chat_history_chat_condition_invalid")
        verified = self._inference.verify_stored_chat_invocation(
            receipt_id=receipt_id, receipt_digest=receipt_digest,
            session_id=str(protocol.get("session_id")),
            user_turn_id=str(protocol.get("source_user_turn_id")))
        if not isinstance(verified, Mapping):
            raise ValueError("ordinary_chat_history_chat_receipt_verification_failed")
        protocol_id = protocol.get("protocol_id")
        protocol_digest = protocol.get("protocol_digest")
        session_id = protocol.get("session_id")
        user_turn_id = protocol.get("source_user_turn_id")
        caller_linkage = verified.get("caller_linkage")
        if (verified.get("receipt_id") != receipt_id
                or verified.get("receipt_digest") != receipt_digest
                or verified.get("prompt_digest") != expected_prompt_digest
                or verified.get("output_digest") != expected_output_digest
                or not isinstance(caller_linkage, Mapping)
                or caller_linkage.get("session_id") != session_id
                or caller_linkage.get("user_turn_id") != user_turn_id):
            raise ValueError("ordinary_chat_history_chat_receipt_binding_invalid")
        expected_linkage = {**self._caller_linkage,
            "session_id": session_id, "user_turn_id": user_turn_id,
            INTERVENTION_LINKAGE_KEY: {"protocol_id": protocol_id,
                "protocol_digest": protocol_digest, "condition": condition}}
        request_linkage = verified.get("request_linkage")
        if (not isinstance(request_linkage, Mapping)
                or request_linkage.get("caller_context") != expected_linkage):
            raise ValueError("ordinary_chat_history_chat_condition_linkage_invalid")
        identity = verified.get("loaded_model_identity")
        if not isinstance(identity, Mapping) or not identity:
            raise ValueError("ordinary_chat_history_chat_identity_unavailable")
        return {"receipt_identity_verified": True,
            "receipt_id": verified.get("receipt_id"),
            "receipt_digest": verified.get("receipt_digest"),
            "prompt_digest": verified.get("prompt_digest"),
            "output_digest": verified.get("output_digest"),
            "event_time": verified.get("observed_at"),
            "event_time_posture": verified.get("event_time_posture"),
            "serving_model_identity_digest": digest_payload(dict(identity)),
            "generation_config_digest": verified.get("generation_config_digest"),
            "status": verified.get("status"),
            "output_truncated": verified.get("output_truncated"),
            "fallback_occurred": verified.get("fallback_occurred")}


class OrdinaryChatHistoryAffineObjectiveScorer:
    """Score blind outputs with SentientOS's deterministic affine-task oracle."""

    def __init__(self, *, protocol: Mapping[str, Any],
            prompt_bundle: Mapping[str, Any], scoring_plan: Mapping[str, Any],
            store: Any) -> None:
        if not callable(getattr(store, "persist_score_artifact", None)):
            raise ValueError("ordinary_chat_history_score_store_required")
        verify_ordinary_chat_history_intervention_protocol(
            protocol, prompt_bundle=prompt_bundle)
        plan_verification = verify_ordinary_chat_history_objective_scoring_plan(
            scoring_plan, protocol=protocol, prompt_bundle=prompt_bundle)
        if plan_verification["scorer_source_matches"] is not True:
            raise ValueError("ordinary_chat_history_scorer_source_changed")
        self._protocol = dict(protocol)
        self._prompt_bundle = prompt_bundle
        self._plan = dict(scoring_plan)
        self._store = store

    def score_blinded(self, *, scoring_plan_digest: str,
            samples: list[Mapping[str, Any]]) -> Mapping[str, Any]:
        if (scoring_plan_digest != self._plan["scoring_plan_digest"]
                or not isinstance(samples, list) or len(samples) != len(CONDITIONS)):
            raise ValueError("ordinary_chat_history_blind_score_input_invalid")
        from .developmental_model_replacement_experiment import (
            _objective_score, _verify_objective_score,
        )
        artifacts: dict[str, dict[str, str]] = {}
        seen_sample_ids: set[str] = set()
        for sample in samples:
            if (not isinstance(sample, Mapping)
                    or set(sample) != {"sample_id", "output_digest", "output_text"}
                    or not isinstance(sample.get("sample_id"), str)
                    or _BLIND_SAMPLE_ID.fullmatch(sample["sample_id"]) is None
                    or sample["sample_id"] in seen_sample_ids
                    or not isinstance(sample.get("output_text"), str)
                    or not isinstance(sample.get("output_digest"), str)
                    or _HEX_DIGEST.fullmatch(sample["output_digest"]) is None
                    or sample["output_digest"] != digest_payload({
                        "output": sample["output_text"]})):
                raise ValueError("ordinary_chat_history_blind_score_sample_invalid")
            seen_sample_ids.add(sample["sample_id"])
            score = _objective_score(self._plan, sample["output_text"],
                sample["output_digest"], output_truncated=False)
            _verify_objective_score(self._plan, score, sample["output_digest"],
                output_truncated=False)
            artifact = build_ordinary_chat_history_score_artifact(
                protocol=self._protocol, sample_id=sample["sample_id"],
                output_digest=sample["output_digest"],
                scorer_identity_digest=self._plan["scorer_identity_digest"],
                score_payload=score)
            artifact_id = self._store.persist_score_artifact(artifact,
                protocol=self._protocol, prompt_bundle=self._prompt_bundle)
            artifacts[sample["sample_id"]] = {
                "score_artifact_id": artifact_id,
                "score_artifact_digest": artifact["score_artifact_digest"]}
        if len(artifacts) != len(CONDITIONS):
            raise ValueError("ordinary_chat_history_blind_score_incomplete")
        return {"scoring_plan_digest": self._plan["scoring_plan_digest"],
            "scorer_identity_digest": self._plan["scorer_identity_digest"],
            "blinding_posture": "condition_blinded_independent_score:v1",
            "score_artifacts": artifacts}


def verify_ordinary_chat_history_intervention_protocol(
        protocol: Mapping[str, Any], *,
        prompt_bundle: Mapping[str, Any]) -> dict[str, Any]:
    """Verify a pre-registration artifact without invoking its model."""
    if not isinstance(prompt_bundle, Mapping):
        raise ValueError("ordinary_chat_history_protocol_prompt_bundle_invalid")
    bundle_verification = verify_ordinary_chat_history_intervention_prompt_bundle(
        prompts=prompt_bundle.get("prompts"),
        verification=prompt_bundle.get("verification"))
    expected_fields = {
        "schema_version", "run_id", "session_id", "source_user_turn_id",
        "source_assistant_turn_id", "source_assistant_response_digest",
        "serving_model_identity", "serving_model_identity_digest",
        "generation_config_digest", "prompt_bundle_digest", "condition_order",
        "condition_prompt_digests", "trial_index", "task_commitment_digest",
        "scoring_plan_digest", "scoring_blinding_posture", "planned_comparisons",
        "non_claims", "authority", "claims_posture", "protocol_id",
        "protocol_digest",
    }
    schema = protocol.get("schema_version") if isinstance(protocol, Mapping) else None
    if schema in {PREVIOUS_PROTOCOL_SCHEMA, *SCHEDULED_PROTOCOL_SCHEMAS}:
        expected_fields.add("scorer_identity_digest")
    if schema in SCHEDULED_PROTOCOL_SCHEMAS:
        expected_fields.add("schedule_cohort_digest")
    if schema == PROTOCOL_SCHEMA:
        expected_fields.update({"condition_order_policy",
            "condition_order_seed_digest",
            "condition_order_randomization_seed_digest",
            "condition_order_randomization_seed_artifact_digest"})
    if schema in {PREVIOUS_GATE_PROTOCOL_SCHEMA,
            PREVIOUS_SCHEDULE_PROTOCOL_SCHEMA, PROTOCOL_SCHEMA}:
        expected_fields.add("retrieval_gate_binding")
    if (not isinstance(protocol, Mapping) or set(protocol) != expected_fields
            or schema not in {LEGACY_PROTOCOL_SCHEMA, PREVIOUS_PROTOCOL_SCHEMA,
                *SCHEDULED_PROTOCOL_SCHEMAS}
            or not isinstance(protocol.get("run_id"), str)
            or _RUN_ID.fullmatch(protocol["run_id"]) is None
            or not isinstance(protocol.get("session_id"), str)
            or _SESSION_ID.fullmatch(protocol["session_id"]) is None
            or any(not isinstance(protocol.get(key), str)
                or _TURN_ID.fullmatch(protocol[key]) is None
                for key in ("source_user_turn_id", "source_assistant_turn_id"))):
        raise ValueError("ordinary_chat_history_protocol_invalid")
    _validate_json_bound(_semantic(protocol), maximum_bytes=32_768,
        error_code="ordinary_chat_history_protocol_invalid")
    for key in ("source_assistant_response_digest", "generation_config_digest",
            "task_commitment_digest", "scoring_plan_digest"):
        if not isinstance(protocol.get(key), str) or _HEX_DIGEST.fullmatch(
                protocol[key]) is None:
            raise ValueError("ordinary_chat_history_protocol_digest_invalid")
    if schema in {PREVIOUS_PROTOCOL_SCHEMA, *SCHEDULED_PROTOCOL_SCHEMAS}:
        scorer_digest = protocol.get("scorer_identity_digest")
        if (not isinstance(scorer_digest, str)
                or _HEX_DIGEST.fullmatch(scorer_digest) is None
                or scorer_digest == protocol.get("serving_model_identity_digest")):
            raise ValueError("ordinary_chat_history_protocol_scorer_identity_invalid")
    identity = protocol.get("serving_model_identity")
    if (not isinstance(identity, Mapping) or not identity
            or protocol.get("serving_model_identity_digest")
                != digest_payload(dict(identity))):
        raise ValueError("ordinary_chat_history_protocol_model_identity_invalid")
    retrieval_gate_binding = None
    if schema in {PREVIOUS_GATE_PROTOCOL_SCHEMA,
            PREVIOUS_SCHEDULE_PROTOCOL_SCHEMA, PROTOCOL_SCHEMA}:
        raw_binding = protocol.get("retrieval_gate_binding")
        if raw_binding is not None:
            retrieval_gate_binding = _verify_retrieval_gate_binding_shape(
                raw_binding, allow_legacy=(
                    schema == PREVIOUS_GATE_PROTOCOL_SCHEMA))
    if schema in SCHEDULED_PROTOCOL_SCHEMAS:
        expected_policy = ("seeded_balanced_six_permutations:v1"
            if schema == PROTOCOL_SCHEMA else
            "balanced_six_permutations:v1")
        if (bundle_verification.get("condition_order_policy") !=
                expected_policy
                or (schema == PROTOCOL_SCHEMA and (
                    protocol.get("condition_order_policy") != expected_policy
                    or protocol.get("condition_order_seed_digest") !=
                        protocol.get("schedule_cohort_digest")
                    or not isinstance(protocol.get(
                        "condition_order_randomization_seed_digest"), str)
                    or _HEX_DIGEST.fullmatch(protocol[
                        "condition_order_randomization_seed_digest"]) is None
                    or not isinstance(protocol.get(
                        "condition_order_randomization_seed_artifact_digest"), str)
                    or _HEX_DIGEST.fullmatch(protocol[
                        "condition_order_randomization_seed_artifact_digest"]) is None
                    or bundle_verification.get("condition_order_seed_digest") !=
                        protocol.get("condition_order_seed_digest")))):
            raise ValueError("ordinary_chat_history_protocol_schedule_policy_invalid")
        expected_cohort_digest = _schedule_cohort_digest(
            session_id=protocol["session_id"],
            task_commitment_digest=protocol["task_commitment_digest"],
            serving_model_identity_digest=protocol["serving_model_identity_digest"],
            generation_config_digest=protocol["generation_config_digest"],
            scoring_plan_digest=protocol["scoring_plan_digest"],
            scorer_identity_digest=protocol["scorer_identity_digest"],
            prompt_verification=prompt_bundle["verification"],
            retrieval_gate_binding_digest=(None if retrieval_gate_binding is None
                else retrieval_gate_binding["binding_digest"]),
            protocol_schema=(schema if schema in {
                PREVIOUS_GATE_PROTOCOL_SCHEMA,
                PREVIOUS_SCHEDULE_PROTOCOL_SCHEMA, PROTOCOL_SCHEMA} else None))
        if schema == PROTOCOL_SCHEMA:
            expected_cohort_digest = _randomized_schedule_cohort_digest(
                base_cohort_digest=expected_cohort_digest,
                randomization_seed_digest=protocol[
                    "condition_order_randomization_seed_digest"])
        if protocol.get("schedule_cohort_digest") != expected_cohort_digest:
            raise ValueError("ordinary_chat_history_protocol_schedule_cohort_mismatch")
    trial_index = protocol.get("trial_index")
    try:
        order = ordinary_chat_history_condition_order(trial_index,
            policy=bundle_verification.get("condition_order_policy"),
            randomization_seed_digest=bundle_verification.get(
                "condition_order_seed_digest"))
    except ValueError:
        order = None
    prompt_digests = protocol.get("condition_prompt_digests")
    if (type(trial_index) is not int or not 0 <= trial_index < MAX_SCHEDULED_TRIALS
            or protocol.get("condition_order") != order
            or not isinstance(prompt_digests, Mapping)
            or set(prompt_digests) != set(CONDITIONS)
            or any(not isinstance(prompt_digests.get(condition), str)
                or _HEX_DIGEST.fullmatch(prompt_digests[condition]) is None
                for condition in CONDITIONS)
            or not isinstance(protocol.get("prompt_bundle_digest"), str)
            or _HEX_DIGEST.fullmatch(protocol["prompt_bundle_digest"]) is None
            or protocol["prompt_bundle_digest"]
                != bundle_verification["prompt_bundle_digest"]
            or protocol.get("condition_order")
                != bundle_verification["condition_order"]
            or protocol.get("condition_prompt_digests")
                != bundle_verification["condition_prompt_digests"]
            or protocol.get("trial_index") != bundle_verification["trial_index"]):
        raise ValueError("ordinary_chat_history_protocol_prompt_binding_invalid")
    if (protocol.get("scoring_blinding_posture") != "condition_blinded_independent_score:v1"
            or protocol.get("planned_comparisons") != list(PLANNED_COMPARISONS)
            or protocol.get("non_claims") != list(NON_CLAIMS)
            or protocol.get("authority") is not False
            or protocol.get("claims_posture") != "preregistered_no_effect_claim:v1"):
        raise ValueError("ordinary_chat_history_protocol_controls_invalid")
    digest = digest_payload(_semantic(protocol))
    if (protocol.get("protocol_digest") != digest
            or protocol.get("protocol_id") != PROTOCOL_ID_PREFIX + digest[:24]):
        raise ValueError("ordinary_chat_history_protocol_digest_mismatch")
    return {
        "schema_version": "sentientos.ordinary_chat_history_intervention_protocol_verification:v1",
        "protocol_id": protocol["protocol_id"],
        "protocol_digest": digest,
        "prompt_bundle_digest": protocol["prompt_bundle_digest"],
        "prompt_bundle_verified": True,
        "retrieval_gate_bound": retrieval_gate_binding is not None,
        "condition_order": list(order or ()),
        "authority": False,
        "effect_established": False,
        "learning_established": False,
    }


def build_ordinary_chat_history_intervention_protocol(*, prompt_bundle: Mapping[str, Any],
        run_id: str, session_id: str, source_user_turn_id: str,
        source_assistant_turn_id: str, source_assistant_response_digest: str,
        serving_model_identity: Mapping[str, Any], generation_config_digest: str,
        task_commitment_digest: str, scoring_plan_digest: str,
        scorer_identity_digest: str, schedule_cohort_digest: str,
        randomization_seed_digest: str,
        randomization_seed_artifact_digest: str,
        retrieval_gate_binding: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Freeze exact prompts, serving identity, and independent scoring plan."""
    if not isinstance(prompt_bundle, Mapping):
        raise ValueError("ordinary_chat_history_protocol_prompt_bundle_invalid")
    prompts = prompt_bundle.get("prompts")
    verification = prompt_bundle.get("verification")
    verified_bundle = verify_ordinary_chat_history_intervention_prompt_bundle(
        prompts=prompts, verification=verification)
    if (not isinstance(serving_model_identity, Mapping)
            or not serving_model_identity):
        raise ValueError("ordinary_chat_history_protocol_model_identity_invalid")
    _validate_json_bound(dict(serving_model_identity), maximum_bytes=16_384,
        error_code="ordinary_chat_history_protocol_model_identity_invalid")
    semantic = {
        "schema_version": PROTOCOL_SCHEMA,
        "run_id": run_id,
        "session_id": session_id,
        "source_user_turn_id": source_user_turn_id,
        "source_assistant_turn_id": source_assistant_turn_id,
        "source_assistant_response_digest": source_assistant_response_digest,
        "serving_model_identity": dict(serving_model_identity),
        "serving_model_identity_digest": digest_payload(
            dict(serving_model_identity)),
        "generation_config_digest": generation_config_digest,
        "schedule_cohort_digest": schedule_cohort_digest,
        "condition_order_randomization_seed_digest":
            randomization_seed_digest,
        "condition_order_randomization_seed_artifact_digest":
            randomization_seed_artifact_digest,
        "condition_order_policy": verified_bundle[
            "verification"]["condition_order_policy"],
        "condition_order_seed_digest": verified_bundle[
            "verification"].get("condition_order_seed_digest"),
        "prompt_bundle_digest": verified_bundle["prompt_bundle_digest"],
        "condition_order": list(verified_bundle["condition_order"]),
        "condition_prompt_digests": dict(
            verified_bundle["condition_prompt_digests"]),
        "trial_index": verified_bundle["trial_index"],
        "task_commitment_digest": task_commitment_digest,
        "scoring_plan_digest": scoring_plan_digest,
        "scorer_identity_digest": scorer_identity_digest,
        "retrieval_gate_binding": (None if retrieval_gate_binding is None else
            _verify_retrieval_gate_binding_shape(retrieval_gate_binding)),
        "scoring_blinding_posture": "condition_blinded_independent_score:v1",
        "planned_comparisons": list(PLANNED_COMPARISONS),
        "non_claims": list(NON_CLAIMS),
        "authority": False,
        "claims_posture": "preregistered_no_effect_claim:v1",
    }
    _validate_json_bound(semantic, maximum_bytes=32_768,
        error_code="ordinary_chat_history_protocol_over_bound")
    digest = digest_payload(semantic)
    protocol = {**semantic, "protocol_id": PROTOCOL_ID_PREFIX + digest[:24],
        "protocol_digest": digest}
    verify_ordinary_chat_history_intervention_protocol(
        protocol, prompt_bundle=prompt_bundle)
    return protocol


class OrdinaryChatHistoryInterventionStore:
    """Persist immutable ordinary-chat protocols in the governed experiment store."""

    def __init__(self, state_root: Path) -> None:
        self._store = DevelopmentalExperimentStore(Path(state_root))

    def _build_retrieval_gate_binding(self, *, evaluation_artifact_id: str,
            scoring_plan: Mapping[str, Any],
            serving_model_identity: Mapping[str, Any]) -> dict[str, Any]:
        artifact = self._store.load_retrieval_comparison_evaluation(
            evaluation_artifact_id)
        evaluation = artifact["evaluation"]
        cohort = self._store.load_retrieval_comparison_cohort(
            artifact["cohort_id"])
        query_set = self._store.load_retrieval_query_set(cohort["query_set_id"])
        descriptor = scoring_plan.get("task_descriptor")
        question = descriptor.get("question") if isinstance(descriptor, Mapping) else None
        gate = evaluation.get("gate")
        gate_status = gate.get("status") if isinstance(gate, Mapping) else None
        gate_is_eligible = (gate_status == "retrieval_gate_passed"
            or (gate_status ==
                "retrieval_gate_passed_conditional_on_unverified_source_independence"
                and gate.get("qualification_posture") ==
                    "conditional_on_unverified_source_experience_independence"))
        if (not gate_is_eligible
                or evaluation.get("learning_established") is not False
                or evaluation.get("effect_established") is not False
                or artifact.get("artifact_id") != evaluation_artifact_id
                or cohort.get("cohort_id") != artifact.get("cohort_id")
                or evaluation.get("cohort_digest") != cohort.get("cohort_digest")
                or query_set.get("query_set_id") != cohort.get("query_set_id")
                or query_set.get("query_set_digest") != cohort.get("query_set_digest")
                or query_set.get("target_model_identity_digest") is None
                or query_set.get("target_model_identity_digest") !=
                    digest_payload(dict(serving_model_identity))
                or not isinstance(question, str) or not question.strip()):
            raise ValueError("ordinary_chat_history_retrieval_gate_not_eligible")
        heldout_question_digest = digest_payload({"question": question})
        if heldout_question_digest in query_set.get("question_digests", []):
            raise ValueError("ordinary_chat_history_response_task_not_held_out")
        qualification_posture = ("plain_gate_pass" if gate_status ==
            "retrieval_gate_passed" else
            "conditional_on_unverified_source_experience_independence")
        semantic = {"evaluation_artifact_id": evaluation_artifact_id,
            "evaluation_artifact_digest": artifact["artifact_digest"],
            "evaluation_digest": evaluation["evaluation_digest"],
            "gate_status": gate_status,
            "gate_qualification_posture": qualification_posture,
            "cohort_id": cohort["cohort_id"],
            "cohort_digest": cohort["cohort_digest"],
            "query_set_id": query_set["query_set_id"],
            "query_set_digest": query_set["query_set_digest"],
            "heldout_question_digest": heldout_question_digest,
            "target_model_identity_digest": query_set[
                "target_model_identity_digest"]}
        return _verify_retrieval_gate_binding_shape({**semantic,
            "binding_digest": digest_payload(semantic)})

    def _verify_retrieval_gate_binding(self, *, protocol: Mapping[str, Any],
            scoring_plan: Mapping[str, Any]) -> None:
        binding = protocol.get("retrieval_gate_binding")
        if binding is None:
            return
        schema = protocol.get("schema_version")
        if schema not in {PREVIOUS_GATE_PROTOCOL_SCHEMA,
                PREVIOUS_SCHEDULE_PROTOCOL_SCHEMA, PROTOCOL_SCHEMA}:
            raise ValueError("ordinary_chat_history_retrieval_gate_binding_protocol_invalid")
        expected = self._build_retrieval_gate_binding(
            evaluation_artifact_id=binding["evaluation_artifact_id"],
            scoring_plan=scoring_plan,
            serving_model_identity=protocol["serving_model_identity"])
        if schema == PREVIOUS_GATE_PROTOCOL_SCHEMA:
            legacy_semantic = {key: value for key, value in expected.items()
                if key not in {"gate_status", "gate_qualification_posture",
                    "binding_digest"}}
            expected = {**legacy_semantic,
                "binding_digest": digest_payload(legacy_semantic)}
        if expected != dict(binding):
            raise ValueError("ordinary_chat_history_retrieval_gate_binding_mismatch")

    def prepare_intervention(self, *, context_arguments: Mapping[str, Any],
            history_present: Mapping[str, Any] | None,
            history_withheld: Mapping[str, Any] | None,
            history_restored: Mapping[str, Any] | None,
            task: Any, run_id: str, session_id: str,
            source_user_turn_id: str, source_assistant_turn_id: str,
            source_assistant_response_digest: str,
            serving_model_identity: Mapping[str, Any],
            generation_config_digest: str,
            retrieval_evaluation_artifact_id: str | None = None) -> dict[str, Any]:
        """Build a no-inference preregistration, optionally gated by Phase A."""
        if not isinstance(context_arguments, Mapping):
            raise ValueError("ordinary_chat_history_preparation_context_invalid")
        scoring_plan = build_ordinary_chat_history_objective_scoring_plan(task)
        question = scoring_plan["task_descriptor"].get("question")
        if context_arguments.get("current_message") != question:
            raise ValueError("ordinary_chat_history_preparation_task_prompt_mismatch")
        initial_prompt_bundle = build_ordinary_chat_history_intervention_prompts(
            context_arguments=context_arguments,
            history_present=history_present,
            history_withheld=history_withheld,
            history_restored=history_restored,
            trial_index=0)
        if not isinstance(serving_model_identity, Mapping) or not serving_model_identity:
            raise ValueError("ordinary_chat_history_protocol_model_identity_invalid")
        model_identity_digest = digest_payload(dict(serving_model_identity))
        retrieval_gate_binding = (None if retrieval_evaluation_artifact_id is None
            else self._build_retrieval_gate_binding(
                evaluation_artifact_id=retrieval_evaluation_artifact_id,
                scoring_plan=scoring_plan,
                serving_model_identity=serving_model_identity))
        base_schedule_cohort_digest = _schedule_cohort_digest(
            session_id=session_id,
            task_commitment_digest=scoring_plan["task_commitment_digest"],
            serving_model_identity_digest=model_identity_digest,
            generation_config_digest=generation_config_digest,
            scoring_plan_digest=scoring_plan["scoring_plan_digest"],
            scorer_identity_digest=scoring_plan["scorer_identity_digest"],
            prompt_verification=initial_prompt_bundle["verification"],
            retrieval_gate_binding_digest=(None if retrieval_gate_binding is None
                else retrieval_gate_binding["binding_digest"]),
            protocol_schema=PROTOCOL_SCHEMA)
        seed_artifact = self._load_or_create_randomization_seed(
            base_schedule_cohort_digest)
        randomization_seed_digest = seed_artifact[
            "randomization_seed_digest"]
        schedule_cohort_digest = _randomized_schedule_cohort_digest(
            base_cohort_digest=base_schedule_cohort_digest,
            randomization_seed_digest=randomization_seed_digest)
        trial_index = self.next_trial_index(session_id=session_id,
            task_commitment_digest=scoring_plan["task_commitment_digest"],
            schedule_cohort_digest=schedule_cohort_digest)
        prompt_bundle = build_ordinary_chat_history_intervention_prompts(
            context_arguments=context_arguments,
            history_present=history_present,
            history_withheld=history_withheld,
            history_restored=history_restored,
            trial_index=trial_index,
            condition_order_seed_digest=schedule_cohort_digest)
        verify_ordinary_chat_history_objective_scoring_plan(
            scoring_plan, prompt_bundle=prompt_bundle)
        protocol = build_ordinary_chat_history_intervention_protocol(
            prompt_bundle=prompt_bundle, run_id=run_id, session_id=session_id,
            source_user_turn_id=source_user_turn_id,
            source_assistant_turn_id=source_assistant_turn_id,
            source_assistant_response_digest=source_assistant_response_digest,
            serving_model_identity=serving_model_identity,
            generation_config_digest=generation_config_digest,
            task_commitment_digest=scoring_plan["task_commitment_digest"],
            scoring_plan_digest=scoring_plan["scoring_plan_digest"],
            scorer_identity_digest=scoring_plan["scorer_identity_digest"],
            schedule_cohort_digest=schedule_cohort_digest,
            randomization_seed_digest=randomization_seed_digest,
            randomization_seed_artifact_digest=seed_artifact[
                "seed_artifact_digest"],
            retrieval_gate_binding=retrieval_gate_binding)
        protocol_id = self.persist_protocol(protocol,
            prompt_bundle=prompt_bundle, scoring_plan=scoring_plan)
        reloaded = self.load_protocol(protocol_id, prompt_bundle=prompt_bundle,
            require_schedule=True)
        persisted_plan = self.load_scoring_plan(protocol=reloaded,
            prompt_bundle=prompt_bundle)
        return {"protocol": reloaded, "prompt_bundle": prompt_bundle,
            "scoring_plan": persisted_plan,
            "schedule_claim": self.load_schedule_claim(protocol=reloaded),
            "inference_started": False, "authority": False}

    def _randomization_seed_path(self, base_cohort_digest: str) -> Path:
        if (not isinstance(base_cohort_digest, str)
                or _HEX_DIGEST.fullmatch(base_cohort_digest) is None):
            raise ValueError("ordinary_chat_history_randomization_seed_invalid")
        return self._store.protocols / (
            f"{RANDOMIZATION_SEED_ID_PREFIX}{base_cohort_digest}.json")

    def _load_or_create_randomization_seed(self,
            base_cohort_digest: str) -> dict[str, Any]:
        path = self._randomization_seed_path(base_cohort_digest)
        try:
            value = self._store._read_json(path)
        except FileNotFoundError:
            semantic = {"schema_version": RANDOMIZATION_SEED_SCHEMA,
                "base_schedule_cohort_digest": base_cohort_digest,
                "randomization_seed_digest": secrets.token_hex(32),
                "authority": False}
            candidate = {**semantic,
                "seed_artifact_digest": digest_payload(semantic)}
            try:
                self._store._write_immutable(path, candidate)
            except ValueError as exc:
                if str(exc) != "artifact_identity_collision":
                    raise
            try:
                value = self._store._read_json(path)
            except FileNotFoundError as exc:
                raise ValueError(
                    "ordinary_chat_history_randomization_seed_missing") from exc
        return _verify_randomization_seed_artifact(value,
            base_cohort_digest=base_cohort_digest)

    def _verify_randomization_seed_binding(self, *, protocol: Mapping[str, Any],
            prompt_bundle: Mapping[str, Any]) -> None:
        """Reload the immutable seed and bind it to the frozen protocol."""
        if protocol.get("schema_version") != PROTOCOL_SCHEMA:
            return
        verification = prompt_bundle.get("verification")
        binding = protocol.get("retrieval_gate_binding")
        base_digest = _schedule_cohort_digest(
            session_id=protocol["session_id"],
            task_commitment_digest=protocol["task_commitment_digest"],
            serving_model_identity_digest=protocol[
                "serving_model_identity_digest"],
            generation_config_digest=protocol["generation_config_digest"],
            scoring_plan_digest=protocol["scoring_plan_digest"],
            scorer_identity_digest=protocol["scorer_identity_digest"],
            prompt_verification=verification,
            retrieval_gate_binding_digest=(None if binding is None else
                binding["binding_digest"]),
            protocol_schema=PROTOCOL_SCHEMA)
        try:
            artifact_value = self._store._read_json(
                self._randomization_seed_path(base_digest))
        except FileNotFoundError as exc:
            raise ValueError(
                "ordinary_chat_history_randomization_seed_missing") from exc
        artifact = _verify_randomization_seed_artifact(artifact_value,
            base_cohort_digest=base_digest)
        if (artifact["randomization_seed_digest"] != protocol.get(
                    "condition_order_randomization_seed_digest")
                or artifact["seed_artifact_digest"] != protocol.get(
                    "condition_order_randomization_seed_artifact_digest")
                or _randomized_schedule_cohort_digest(
                    base_cohort_digest=base_digest,
                    randomization_seed_digest=artifact[
                        "randomization_seed_digest"])
                    != protocol.get("schedule_cohort_digest")):
            raise ValueError(
                "ordinary_chat_history_randomization_seed_binding_mismatch")

    def _schedule_path(self, session_id: str, task_commitment_digest: str,
            trial_index: int, *, schedule_cohort_digest: str | None = None) -> Path:
        schedule_id = (SCHEDULE_ID_PREFIX + _schedule_key(session_id,
            task_commitment_digest, cohort_digest=schedule_cohort_digest)
            + f"-{trial_index:08d}")
        return self._store.protocols / f"{schedule_id}.json"

    def _execution_path(self, protocol: Mapping[str, Any]) -> Path:
        protocol_digest = protocol.get("protocol_digest")
        if not isinstance(protocol_digest, str) or _HEX_DIGEST.fullmatch(
                protocol_digest) is None:
            raise ValueError("ordinary_chat_history_execution_protocol_invalid")
        return self._store.protocols / (
            f"{EXECUTION_ID_PREFIX}{protocol_digest[:24]}.json")

    def claim_execution(self, *, protocol: Mapping[str, Any],
            prompt_bundle: Mapping[str, Any]) -> dict[str, Any]:
        """Atomically claim the protocol's sole execution attempt before inference."""
        persisted = self.load_protocol(protocol.get("protocol_id"),
            prompt_bundle=prompt_bundle, require_schedule=True)
        if dict(persisted) != dict(protocol):
            raise ValueError("ordinary_chat_history_execution_protocol_not_persisted")
        claim = _build_execution_claim(protocol, nonce=secrets.token_hex(16))
        path = self._execution_path(protocol)
        try:
            self._store._write_immutable(path, claim)
        except ValueError as exc:
            if str(exc) == "artifact_identity_collision":
                raise ValueError(
                    "ordinary_chat_history_execution_already_claimed") from exc
            raise
        reloaded = self._store._read_json(path)
        checked = _verify_execution_claim(reloaded, protocol=protocol)
        if reloaded != claim:
            raise ValueError("ordinary_chat_history_execution_already_claimed")
        return {**checked, "claimed": True, "authority": False}

    def load_execution_claim(self, *, protocol: Mapping[str, Any]) -> dict[str, Any]:
        try:
            claim = self._store._read_json(self._execution_path(protocol))
        except FileNotFoundError as exc:
            raise ValueError("ordinary_chat_history_execution_not_claimed") from exc
        _verify_execution_claim(claim, protocol=protocol)
        return claim

    def _final_result_path(self, protocol: Mapping[str, Any]) -> Path:
        protocol_digest = protocol.get("protocol_digest")
        if not isinstance(protocol_digest, str) or _HEX_DIGEST.fullmatch(
                protocol_digest) is None:
            raise ValueError("ordinary_chat_history_final_result_protocol_invalid")
        return self._store.runs / (
            f"{FINAL_RESULT_ID_PREFIX}{protocol_digest[:24]}.json")

    def _evaluation_path(self, evaluation_id: str) -> Path:
        if (not isinstance(evaluation_id, str)
                or len(evaluation_id) != len(EVALUATION_ID_PREFIX) + 24
                or not evaluation_id.startswith(EVALUATION_ID_PREFIX)
                or re.fullmatch(r"[0-9a-f]{24}",
                    evaluation_id[len(EVALUATION_ID_PREFIX):]) is None):
            raise ValueError("ordinary_chat_history_evaluation_identity_invalid")
        return self._store.runs / f"{evaluation_id}.json"

    def _persist_evaluation_artifact(self,
            evaluation: Mapping[str, Any]) -> str:
        path = self._evaluation_path(evaluation["evaluation_id"])
        normalized = json.loads(json.dumps(dict(evaluation), sort_keys=True))
        self._store._write_immutable(path, evaluation)
        reloaded = self._store._read_json(path)
        if reloaded != normalized:
            raise ValueError("ordinary_chat_history_evaluation_persistence_mismatch")
        return evaluation["evaluation_id"]

    def _next_trial_index(self, session_id: str, task_commitment_digest: str, *,
            schedule_cohort_digest: str | None = None,
            retry_protocol_id: str | None = None) -> int:
        for trial_index in range(MAX_SCHEDULED_TRIALS):
            path = self._schedule_path(session_id, task_commitment_digest, trial_index,
                schedule_cohort_digest=schedule_cohort_digest)
            try:
                claim = self._store._read_json(path)
            except FileNotFoundError:
                return trial_index
            _verify_schedule_claim(claim)
            if (claim.get("session_id") != session_id
                    or claim.get("task_commitment_digest") != task_commitment_digest
                    or (schedule_cohort_digest is not None
                        and claim.get("schedule_cohort_digest") != schedule_cohort_digest)
                    or claim.get("trial_index") != trial_index):
                raise ValueError("ordinary_chat_history_schedule_sequence_invalid")
            if claim.get("protocol_id") == retry_protocol_id:
                return trial_index
            protocol_path = self._store.protocols / f"{claim['protocol_id']}.json"
            try:
                prior = self._store._read_json(protocol_path)
            except FileNotFoundError as exc:
                raise ValueError("ordinary_chat_history_schedule_predecessor_incomplete") from exc
            semantic = _semantic(prior)
            prior_digest = digest_payload(semantic)
            if (prior.get("protocol_id") != claim.get("protocol_id")
                    or prior.get("protocol_digest") != prior_digest
                    or prior.get("protocol_id") != PROTOCOL_ID_PREFIX + prior_digest[:24]
                    or prior.get("protocol_digest") != claim.get("protocol_digest")
                    or prior.get("session_id") != session_id
                    or prior.get("task_commitment_digest") != task_commitment_digest
                    or prior.get("schedule_cohort_digest") != claim.get(
                        "schedule_cohort_digest")
                    or prior.get("trial_index") != trial_index
                    or prior.get("condition_order") != claim.get("condition_order")):
                raise ValueError("ordinary_chat_history_schedule_protocol_binding_invalid")
            _verify_schedule_claim(claim, protocol=prior)
        raise ValueError("ordinary_chat_history_schedule_trial_limit_reached")

    def next_trial_index(self, *, session_id: str,
            task_commitment_digest: str,
            schedule_cohort_digest: str | None = None) -> int:
        """Return the next durable slot for the exact session/task/model/context."""
        if (not isinstance(session_id, str) or _SESSION_ID.fullmatch(session_id) is None
                or not isinstance(task_commitment_digest, str)
                or _HEX_DIGEST.fullmatch(task_commitment_digest) is None
                or (schedule_cohort_digest is not None
                    and (not isinstance(schedule_cohort_digest, str)
                        or _HEX_DIGEST.fullmatch(schedule_cohort_digest) is None))):
            raise ValueError("ordinary_chat_history_schedule_key_invalid")
        return self._next_trial_index(session_id, task_commitment_digest,
            schedule_cohort_digest=schedule_cohort_digest)

    def _persist_schedule_claim(self, protocol: Mapping[str, Any]) -> dict[str, Any]:
        claim = _build_schedule_claim(protocol)
        index = self._next_trial_index(protocol["session_id"],
            protocol["task_commitment_digest"],
            schedule_cohort_digest=protocol.get("schedule_cohort_digest"),
            retry_protocol_id=protocol["protocol_id"])
        if index != protocol["trial_index"]:
            raise ValueError("ordinary_chat_history_trial_index_not_next")
        path = self._schedule_path(protocol["session_id"],
            protocol["task_commitment_digest"], index,
            schedule_cohort_digest=protocol.get("schedule_cohort_digest"))
        self._store._write_immutable(path, claim)
        reloaded = self._store._read_json(path)
        _verify_schedule_claim(reloaded, protocol=protocol)
        return reloaded

    def load_schedule_claim(self, *, protocol: Mapping[str, Any]) -> dict[str, Any]:
        if type(protocol.get("trial_index")) is not int:
            raise ValueError("ordinary_chat_history_schedule_protocol_invalid")
        next_index = self._next_trial_index(protocol["session_id"],
            protocol["task_commitment_digest"],
            schedule_cohort_digest=protocol.get("schedule_cohort_digest"),
            retry_protocol_id=protocol["protocol_id"])
        if next_index != protocol["trial_index"]:
            raise ValueError("ordinary_chat_history_schedule_sequence_invalid")
        path = self._schedule_path(protocol["session_id"],
            protocol["task_commitment_digest"], protocol["trial_index"],
            schedule_cohort_digest=protocol.get("schedule_cohort_digest"))
        try:
            claim = self._store._read_json(path)
        except FileNotFoundError as exc:
            raise ValueError("ordinary_chat_history_schedule_claim_missing") from exc
        _verify_schedule_claim(claim, protocol=protocol)
        return claim

    def persist_scoring_plan(self, scoring_plan: Mapping[str, Any], *,
            protocol: Mapping[str, Any], prompt_bundle: Mapping[str, Any]) -> str:
        verify_ordinary_chat_history_intervention_protocol(
            protocol, prompt_bundle=prompt_bundle)
        verified = verify_ordinary_chat_history_objective_scoring_plan(
            scoring_plan, protocol=protocol, prompt_bundle=prompt_bundle)
        plan_id = SCORE_PLAN_ID_PREFIX + verified["scoring_plan_digest"][:24]
        path = self._store.protocols / f"{plan_id}.json"
        normalized = json.loads(json.dumps(dict(scoring_plan), sort_keys=True))
        self._store._write_immutable(path, scoring_plan)
        reloaded = self._store._read_json(path)
        verify_ordinary_chat_history_objective_scoring_plan(
            reloaded, protocol=protocol, prompt_bundle=prompt_bundle)
        if reloaded != normalized:
            raise ValueError("ordinary_chat_history_scoring_plan_persistence_mismatch")
        return plan_id

    def load_scoring_plan(self, *, protocol: Mapping[str, Any],
            prompt_bundle: Mapping[str, Any]) -> dict[str, Any]:
        verify_ordinary_chat_history_intervention_protocol(
            protocol, prompt_bundle=prompt_bundle)
        plan_id = SCORE_PLAN_ID_PREFIX + str(protocol["scoring_plan_digest"])[:24]
        try:
            plan = self._store._read_json(self._store.protocols / f"{plan_id}.json")
        except FileNotFoundError as exc:
            raise ValueError("ordinary_chat_history_scoring_plan_missing") from exc
        verified = verify_ordinary_chat_history_objective_scoring_plan(
            plan, protocol=protocol, prompt_bundle=prompt_bundle)
        if (verified["scoring_plan_digest"] != protocol["scoring_plan_digest"]
                or plan_id != SCORE_PLAN_ID_PREFIX
                    + verified["scoring_plan_digest"][:24]):
            raise ValueError("ordinary_chat_history_scoring_plan_identity_mismatch")
        return plan

    def persist_protocol(self, protocol: Mapping[str, Any], *,
            prompt_bundle: Mapping[str, Any],
            scoring_plan: Mapping[str, Any] | None = None) -> str:
        verified = verify_ordinary_chat_history_intervention_protocol(
            protocol, prompt_bundle=prompt_bundle)
        self._verify_randomization_seed_binding(protocol=protocol,
            prompt_bundle=prompt_bundle)
        if protocol.get("schema_version") in SCHEDULED_PROTOCOL_SCHEMAS:
            if scoring_plan is None:
                raise ValueError("ordinary_chat_history_preregistered_scoring_plan_required")
            self.persist_scoring_plan(scoring_plan, protocol=protocol,
                prompt_bundle=prompt_bundle)
            self._verify_retrieval_gate_binding(protocol=protocol,
                scoring_plan=scoring_plan)
        protocol_id = verified["protocol_id"]
        normalized = json.loads(json.dumps(dict(protocol), sort_keys=True))
        path = self._store.protocols / f"{protocol_id}.json"
        self._store._write_immutable(path, protocol)
        reloaded = self._store._read_json(path)
        verify_ordinary_chat_history_intervention_protocol(
            reloaded, prompt_bundle=prompt_bundle)
        if reloaded != normalized:
            raise ValueError("ordinary_chat_history_protocol_persistence_mismatch")
        if protocol.get("schema_version") in SCHEDULED_PROTOCOL_SCHEMAS:
            self._persist_schedule_claim(protocol)
        return protocol_id

    def load_protocol(self, protocol_id: str, *,
            prompt_bundle: Mapping[str, Any],
            require_schedule: bool = False) -> dict[str, Any]:
        prefix = PROTOCOL_ID_PREFIX
        if (not isinstance(protocol_id, str)
                or len(protocol_id) != len(prefix) + 24
                or not protocol_id.startswith(prefix)
                or re.fullmatch(r"[0-9a-f]{24}", protocol_id[len(prefix):]) is None):
            raise ValueError("ordinary_chat_history_protocol_identity_invalid")
        path = self._store.protocols / f"{protocol_id}.json"
        try:
            protocol = self._store._read_json(path)
        except FileNotFoundError as exc:
            raise ValueError("ordinary_chat_history_protocol_missing") from exc
        result = verify_ordinary_chat_history_intervention_protocol(
            protocol, prompt_bundle=prompt_bundle)
        self._verify_randomization_seed_binding(protocol=protocol,
            prompt_bundle=prompt_bundle)
        if result["protocol_id"] != protocol_id:
            raise ValueError("ordinary_chat_history_protocol_identity_mismatch")
        if protocol.get("schema_version") in SCHEDULED_PROTOCOL_SCHEMAS:
            scoring_plan = self.load_scoring_plan(protocol=protocol,
                prompt_bundle=prompt_bundle)
            self._verify_retrieval_gate_binding(protocol=protocol,
                scoring_plan=scoring_plan)
        if require_schedule:
            self.load_schedule_claim(protocol=protocol)
        return protocol

    def persist_score_artifact(self, artifact: Mapping[str, Any], *,
            protocol: Mapping[str, Any], prompt_bundle: Mapping[str, Any]) -> str:
        scoring_plan = self.load_scoring_plan(protocol=protocol,
            prompt_bundle=prompt_bundle)
        verified = verify_ordinary_chat_history_score_artifact(
            artifact, protocol=protocol, scoring_plan=scoring_plan,
            prompt_bundle=prompt_bundle)
        if verified["score_semantics_verified"] is not True:
            raise ValueError("ordinary_chat_history_score_semantics_unverified")
        score_id = verified["score_artifact_id"]
        path = self._store.runs / f"{score_id}.json"
        normalized = json.loads(json.dumps(dict(artifact), sort_keys=True))
        self._store._write_immutable(path, artifact)
        reloaded = self._store._read_json(path)
        verify_ordinary_chat_history_score_artifact(reloaded, protocol=protocol,
            scoring_plan=scoring_plan, prompt_bundle=prompt_bundle)
        if reloaded != normalized:
            raise ValueError("ordinary_chat_history_score_persistence_mismatch")
        return score_id

    def load_score_artifact(self, score_id: str, *, protocol: Mapping[str, Any],
            prompt_bundle: Mapping[str, Any]) -> dict[str, Any]:
        if (not isinstance(score_id, str)
                or len(score_id) != len(SCORE_ID_PREFIX) + 24
                or not score_id.startswith(SCORE_ID_PREFIX)
                or re.fullmatch(r"[0-9a-f]{24}", score_id[len(SCORE_ID_PREFIX):]) is None):
            raise ValueError("ordinary_chat_history_score_identity_invalid")
        scoring_plan = self.load_scoring_plan(protocol=protocol,
            prompt_bundle=prompt_bundle)
        try:
            artifact = self._store._read_json(self._store.runs / f"{score_id}.json")
        except FileNotFoundError as exc:
            raise ValueError("ordinary_chat_history_score_artifact_missing") from exc
        verified = verify_ordinary_chat_history_score_artifact(
            artifact, protocol=protocol, scoring_plan=scoring_plan,
            prompt_bundle=prompt_bundle)
        if verified["score_artifact_id"] != score_id:
            raise ValueError("ordinary_chat_history_score_identity_mismatch")
        return artifact

    def _score_artifacts_for_result(self, result: Mapping[str, Any], *,
            protocol: Mapping[str, Any], prompt_bundle: Mapping[str, Any]
            ) -> dict[str, Mapping[str, Any]]:
        score_ids = {result["conditions"][condition]["score_artifact_id"]
            for condition in CONDITIONS}
        return {score_id: self.load_score_artifact(score_id, protocol=protocol,
            prompt_bundle=prompt_bundle) for score_id in score_ids}

    def persist_result(self, result: Mapping[str, Any], *,
            protocol: Mapping[str, Any], prompt_bundle: Mapping[str, Any],
            invocation_receipt_verifier: Callable[..., Mapping[str, Any]] | None = None
            ) -> str:
        """Immutably persist a result packet after rechecking its protocol links."""
        if not callable(invocation_receipt_verifier):
            raise ValueError("ordinary_chat_history_result_receipt_verifier_required")
        execution_claim = self.load_execution_claim(protocol=protocol)
        # Validate links before following score references. Defer the external
        # receipt check to the combined result-and-score verification below.
        verification = verify_ordinary_chat_history_intervention_result(
            result, protocol=protocol, prompt_bundle=prompt_bundle)
        scores = self._score_artifacts_for_result(result, protocol=protocol,
            prompt_bundle=prompt_bundle)
        scoring_plan = self.load_scoring_plan(protocol=protocol,
            prompt_bundle=prompt_bundle)
        verify_ordinary_chat_history_intervention_result(result,
            protocol=protocol, prompt_bundle=prompt_bundle,
            score_artifacts=scores, scoring_plan=scoring_plan,
            invocation_receipt_verifier=invocation_receipt_verifier)
        result_id = verification["result_id"]
        normalized = json.loads(json.dumps(dict(result), sort_keys=True))
        path = self._store.runs / f"{result_id}.json"
        self._store._write_immutable(path, result)
        reloaded = self._store._read_json(path)
        reloaded_scores = self._score_artifacts_for_result(reloaded,
            protocol=protocol, prompt_bundle=prompt_bundle)
        verify_ordinary_chat_history_intervention_result(reloaded,
            protocol=protocol, prompt_bundle=prompt_bundle,
            score_artifacts=reloaded_scores, scoring_plan=scoring_plan,
            invocation_receipt_verifier=invocation_receipt_verifier)
        if reloaded != normalized:
            raise ValueError("ordinary_chat_history_result_persistence_mismatch")
        evaluation = build_ordinary_chat_history_intervention_evaluation(
            result=reloaded, protocol=protocol, prompt_bundle=prompt_bundle,
            scoring_plan=scoring_plan, score_artifacts=reloaded_scores)
        self._persist_evaluation_artifact(evaluation)
        index = _build_final_result_index(protocol,
            execution_claim=execution_claim, result=reloaded)
        index_path = self._final_result_path(protocol)
        try:
            self._store._write_immutable(index_path, index)
        except ValueError as exc:
            if str(exc) == "artifact_identity_collision":
                raise ValueError(
                    "ordinary_chat_history_protocol_result_already_finalized") from exc
            raise
        persisted_index = self._store._read_json(index_path)
        _verify_final_result_index(persisted_index, protocol=protocol,
            execution_claim=execution_claim, result=reloaded)
        if persisted_index != index:
            raise ValueError("ordinary_chat_history_protocol_result_already_finalized")
        return result_id

    def load_result(self, result_id: str, *, protocol: Mapping[str, Any],
            prompt_bundle: Mapping[str, Any],
            invocation_receipt_verifier: Callable[..., Mapping[str, Any]] | None = None
            ) -> dict[str, Any]:
        prefix = RESULT_ID_PREFIX
        if (not isinstance(result_id, str) or len(result_id) != len(prefix) + 24
                or not result_id.startswith(prefix)
                or re.fullmatch(r"[0-9a-f]{24}", result_id[len(prefix):]) is None):
            raise ValueError("ordinary_chat_history_result_identity_invalid")
        try:
            result = self._store._read_json(self._store.runs / f"{result_id}.json")
        except FileNotFoundError as exc:
            raise ValueError("ordinary_chat_history_result_missing") from exc
        # Validate links before following score references. Defer the external
        # receipt check to the combined result-and-score verification below.
        verification = verify_ordinary_chat_history_intervention_result(
            result, protocol=protocol, prompt_bundle=prompt_bundle)
        scores = self._score_artifacts_for_result(result, protocol=protocol,
            prompt_bundle=prompt_bundle)
        scoring_plan = self.load_scoring_plan(protocol=protocol,
            prompt_bundle=prompt_bundle)
        verify_ordinary_chat_history_intervention_result(result,
            protocol=protocol, prompt_bundle=prompt_bundle,
            score_artifacts=scores, scoring_plan=scoring_plan,
            invocation_receipt_verifier=invocation_receipt_verifier)
        try:
            execution_claim = self.load_execution_claim(protocol=protocol)
        except ValueError as exc:
            if str(exc) != "ordinary_chat_history_execution_not_claimed":
                raise
            execution_claim = None
        if execution_claim is not None:
            try:
                final_index = self._store._read_json(
                    self._final_result_path(protocol))
            except FileNotFoundError as exc:
                raise ValueError(
                    "ordinary_chat_history_protocol_result_not_finalized") from exc
            _verify_final_result_index(final_index, protocol=protocol,
                execution_claim=execution_claim, result=result)
        if verification["result_id"] != result_id:
            raise ValueError("ordinary_chat_history_result_identity_mismatch")
        return result

    def persist_evaluation(self, *, result_id: str,
            protocol: Mapping[str, Any], prompt_bundle: Mapping[str, Any],
            invocation_receipt_verifier: Callable[..., Mapping[str, Any]] | None = None
            ) -> str:
        """Persist the deterministic per-trial score comparison for a final result."""
        result = self.load_result(result_id, protocol=protocol,
            prompt_bundle=prompt_bundle,
            invocation_receipt_verifier=invocation_receipt_verifier)
        scoring_plan = self.load_scoring_plan(protocol=protocol,
            prompt_bundle=prompt_bundle)
        scores = self._score_artifacts_for_result(result, protocol=protocol,
            prompt_bundle=prompt_bundle)
        evaluation = build_ordinary_chat_history_intervention_evaluation(
            result=result, protocol=protocol, prompt_bundle=prompt_bundle,
            scoring_plan=scoring_plan, score_artifacts=scores)
        evaluation_id = self._persist_evaluation_artifact(evaluation)
        reloaded = self._store._read_json(self._evaluation_path(evaluation_id))
        verify_ordinary_chat_history_intervention_evaluation(reloaded,
            result=result, protocol=protocol, prompt_bundle=prompt_bundle,
            scoring_plan=scoring_plan, score_artifacts=scores)
        return evaluation_id

    def load_evaluation(self, evaluation_id: str, *,
            protocol: Mapping[str, Any], prompt_bundle: Mapping[str, Any],
            invocation_receipt_verifier: Callable[..., Mapping[str, Any]] | None = None
            ) -> dict[str, Any]:
        path = self._evaluation_path(evaluation_id)
        try:
            evaluation = self._store._read_json(path)
        except FileNotFoundError as exc:
            raise ValueError("ordinary_chat_history_evaluation_missing") from exc
        if not isinstance(evaluation, Mapping):
            raise ValueError("ordinary_chat_history_evaluation_invalid")
        result = self.load_result(evaluation.get("result_id"), protocol=protocol,
            prompt_bundle=prompt_bundle,
            invocation_receipt_verifier=invocation_receipt_verifier)
        scoring_plan = self.load_scoring_plan(protocol=protocol,
            prompt_bundle=prompt_bundle)
        scores = self._score_artifacts_for_result(result, protocol=protocol,
            prompt_bundle=prompt_bundle)
        verified = verify_ordinary_chat_history_intervention_evaluation(
            evaluation, result=result, protocol=protocol,
            prompt_bundle=prompt_bundle, scoring_plan=scoring_plan,
            score_artifacts=scores)
        if verified["evaluation_id"] != evaluation_id:
            raise ValueError("ordinary_chat_history_evaluation_identity_mismatch")
        return evaluation

    def _cohort_summary_path(self, summary_id: str) -> Path:
        if (not isinstance(summary_id, str)
                or len(summary_id) != len(COHORT_SUMMARY_ID_PREFIX) + 24
                or not summary_id.startswith(COHORT_SUMMARY_ID_PREFIX)
                or re.fullmatch(r"[0-9a-f]{24}",
                    summary_id[len(COHORT_SUMMARY_ID_PREFIX):]) is None):
            raise ValueError("ordinary_chat_history_cohort_summary_identity_invalid")
        return self._store.runs / f"{summary_id}.json"

    def _load_cohort_evaluations(self,
            trial_bindings: Sequence[Mapping[str, Any]], *,
            invocation_receipt_verifier: Callable[..., Mapping[str, Any]] | None = None
            ) -> list[dict[str, Any]]:
        if (not isinstance(trial_bindings, (list, tuple))
                or not 6 <= len(trial_bindings) <= 4096
                or len(trial_bindings) % 6 != 0):
            raise ValueError("ordinary_chat_history_cohort_incomplete_blocks")
        evaluations = []
        for binding in trial_bindings:
            if (not isinstance(binding, Mapping)
                    or set(binding) != {"evaluation_id", "protocol", "prompt_bundle"}
                    or not isinstance(binding.get("protocol"), Mapping)
                    or not isinstance(binding.get("prompt_bundle"), Mapping)):
                raise ValueError("ordinary_chat_history_cohort_trial_binding_invalid")
            evaluations.append(self.load_evaluation(
                binding["evaluation_id"], protocol=binding["protocol"],
                prompt_bundle=binding["prompt_bundle"],
                invocation_receipt_verifier=invocation_receipt_verifier))
        return evaluations

    def persist_cohort_summary(self, *,
            trial_bindings: Sequence[Mapping[str, Any]],
            invocation_receipt_verifier: Callable[..., Mapping[str, Any]] | None = None
            ) -> str:
        """Reverify a complete cohort of final results and save its summary."""
        evaluations = self._load_cohort_evaluations(trial_bindings,
            invocation_receipt_verifier=invocation_receipt_verifier)
        summary = build_ordinary_chat_history_intervention_cohort_summary(
            evaluations)
        path = self._cohort_summary_path(summary["summary_id"])
        normalized = json.loads(json.dumps(summary, sort_keys=True))
        self._store._write_immutable(path, summary)
        reloaded = self._store._read_json(path)
        verify_ordinary_chat_history_intervention_cohort_summary(
            reloaded, evaluations=evaluations)
        if reloaded != normalized:
            raise ValueError("ordinary_chat_history_cohort_summary_persistence_mismatch")
        return summary["summary_id"]

    def load_cohort_summary(self, summary_id: str, *,
            trial_bindings: Sequence[Mapping[str, Any]],
            invocation_receipt_verifier: Callable[..., Mapping[str, Any]] | None = None
            ) -> dict[str, Any]:
        path = self._cohort_summary_path(summary_id)
        try:
            summary = self._store._read_json(path)
        except FileNotFoundError as exc:
            raise ValueError("ordinary_chat_history_cohort_summary_missing") from exc
        evaluations = self._load_cohort_evaluations(trial_bindings,
            invocation_receipt_verifier=invocation_receipt_verifier)
        verification = verify_ordinary_chat_history_intervention_cohort_summary(
            summary, evaluations=evaluations)
        if verification["summary_id"] != summary_id:
            raise ValueError("ordinary_chat_history_cohort_summary_identity_mismatch")
        return summary
