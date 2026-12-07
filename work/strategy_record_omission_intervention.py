"""Freeze and score one-record contribution pairs from resident owner previews.

This CPU-only primitive does not invoke a model, mutate resident memory, or
grant a candidate retention or promotion authority. Scoring summaries are
descriptive; receipt verification belongs to the execution scorer.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any


SCHEMA_VERSION = "sentientos.strategy_record_omission_protocol:v1"
SCORE_SCHEMA_VERSION = "sentientos.strategy_record_omission_score:v1"
PREVIEW_SCHEMA_VERSION = (
    "sentientos.objective_strategy_record_omission_pair_preview:v1")
ARMS = ("record_included", "record_omitted")
_OWNER_ARMS = {"record_included": "included", "record_omitted": "omitted"}
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")


class StrategyRecordOmissionError(ValueError):
    """Invalid record-omission protocol or score evidence."""


def _canonical(value: Any) -> bytes:
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"),
            ensure_ascii=True, allow_nan=False).encode("ascii")
    except (TypeError, ValueError, UnicodeError) as exc:
        raise StrategyRecordOmissionError(
            "strategy_record_omission_noncanonical_value") from exc


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _require_digest(value: Any, code: str) -> str:
    if not isinstance(value, str) or _DIGEST.fullmatch(value) is None:
        raise StrategyRecordOmissionError(code)
    return value


def _normalized_digest(value: Any, code: str) -> str:
    if not isinstance(value, str):
        raise StrategyRecordOmissionError(code)
    normalized = value if value.startswith("sha256:") else "sha256:" + value
    return _require_digest(normalized, code)


def _verify_owner_protocol(owner: Mapping[str, Any], *, arm: str,
        task_digest: str, target_model_identity_digest: str,
        snapshot_id: str, snapshot_digest: str,
        generation_budget_digest: str, record_ids: list[str],
        record_digests: list[str]) -> str:
    protocol = owner.get("protocol")
    tick_id = owner.get("execution_tick_id")
    if (not isinstance(protocol, Mapping)
            or protocol.get("schema_version") not in {
                "sentientos.developmental_history_intervention_protocol:v14",
                "sentientos.developmental_history_intervention_protocol:v15"}
            or protocol.get("condition_order") not in
                (["history_present"], ("history_present",))
            or protocol.get("planned_comparisons") not in
                (["strategy_arm:included"], ("strategy_arm:included",))
            or protocol.get("objective_task_digest") != task_digest
            or protocol.get("active_model_identity_digest") !=
                target_model_identity_digest
            or protocol.get("snapshot_id") != snapshot_id
            or _normalized_digest(protocol.get("snapshot_digest"),
                "strategy_record_omission_owner_snapshot_digest_invalid") !=
                snapshot_digest
            or not isinstance(protocol.get("record_ids"), (list, tuple))
            or list(protocol.get("record_ids", ())) != record_ids
            or not isinstance(protocol.get("record_digests"), (list, tuple))
            or list(protocol.get("record_digests", ())) != record_digests
            or not isinstance(protocol.get("inference_budget"), Mapping)
            or _digest(dict(protocol["inference_budget"])) !=
                generation_budget_digest
            or protocol.get("condition_order_trial_index") is not None
            or not isinstance(tick_id, str) or not tick_id or len(tick_id) > 256
            or owner.get("protocol_id") != protocol.get("protocol_id")
            or owner.get("protocol_digest") != protocol.get("protocol_digest")
            or owner.get("protocol_id") != "devexp-protocol-" +
                str(protocol.get("protocol_digest", ""))[7:31]
            or not isinstance(owner.get("objective_task_plan_digest"), str)
            or not tick_id.endswith(
                ":record-preview:" + _OWNER_ARMS[arm])):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_owner_binding_invalid:" + arm)
    owner_protocol_digest = _require_digest(protocol.get("protocol_digest"),
        "strategy_record_omission_owner_protocol_digest_invalid")
    _require_digest(owner.get("objective_task_plan_digest"),
        "strategy_record_omission_owner_task_plan_digest_invalid")
    protocol_semantic = {key: value for key, value in protocol.items()
        if key not in {"protocol_id", "protocol_digest",
            "condition_order_trial_index"}}
    if protocol["schema_version"] == (
            "sentientos.developmental_history_intervention_protocol:v14"):
        protocol_semantic.pop("authority_map_policy_digest", None)
    else:
        protocol_semantic.pop("authority_map_digest", None)
    if (_digest(protocol_semantic) != owner_protocol_digest
            or protocol.get("protocol_id") !=
                "devexp-protocol-" + owner_protocol_digest[7:31]):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_owner_protocol_digest_mismatch:" + arm)
    return owner_protocol_digest


def _verify_preview(preview: Mapping[str, Any], *, task_digest: str,
        target_model_identity_digest: str) -> dict[str, Any]:
    if (preview.get("schema_version") != PREVIEW_SCHEMA_VERSION
            or preview.get("task_digest") != task_digest
            or preview.get("target_model_identity_digest") !=
                target_model_identity_digest
            or preview.get("exact_cycle_prompt_reconstructed") is not True
            or preview.get("prompt_pair_owner_composition_verified") is not True
            or preview.get("inference_performed") is not False
            or preview.get("learning_established") is not False
            or preview.get("authority") is not False):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_owner_preview_invalid")
    preview_digest = _require_digest(preview.get("pair_preview_digest"),
        "strategy_record_omission_preview_digest_invalid")
    semantic = {key: value for key, value in preview.items()
        if key != "pair_preview_digest"}
    if _digest(semantic) != preview_digest:
        raise StrategyRecordOmissionError(
            "strategy_record_omission_preview_digest_mismatch")

    target_record_id = preview.get("omitted_record_id")
    rosters: dict[str, tuple[list[str], list[str]]] = {}
    for arm, prefix in (("record_included", "included"),
            ("record_omitted", "omitted")):
        ids = preview.get(prefix + "_record_ids")
        digests = preview.get(prefix + "_record_digests")
        if (not isinstance(ids, list) or not ids
                or any(not isinstance(item, str) or not item for item in ids)
                or len(set(ids)) != len(ids)
                or not isinstance(digests, list) or len(digests) != len(ids)):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_history_roster_invalid:" + arm)
        for item in digests:
            _require_digest(item,
                "strategy_record_omission_record_digest_invalid")
        rosters[arm] = (ids, digests)
    included_ids, included_digests = rosters["record_included"]
    omitted_ids, omitted_digests = rosters["record_omitted"]
    if (not isinstance(target_record_id, str) or not target_record_id
            or target_record_id not in included_ids or target_record_id in omitted_ids
            or omitted_ids != [record_id for record_id in included_ids
                if record_id != target_record_id]
            or set(included_ids) - set(omitted_ids) != {target_record_id}
            or set(omitted_ids) - set(included_ids)):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_roster_difference_invalid")
    included_by_id = dict(zip(included_ids, included_digests, strict=True))
    omitted_by_id = dict(zip(omitted_ids, omitted_digests, strict=True))
    if any(included_by_id[record_id] != omitted_by_id[record_id]
            for record_id in omitted_ids):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_shared_record_digest_changed")
    if (preview.get("omitted_record_digest") !=
            included_by_id[target_record_id]
            or preview.get("history_record_ids") != included_ids
            or preview.get("history_record_digests") != included_digests):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_target_record_binding_invalid")
    _require_digest(preview.get("omitted_record_digest"),
        "strategy_record_omission_target_record_digest_invalid")

    for field in ("snapshot_digest", "generation_budget_digest"):
        _require_digest(preview.get(field),
            "strategy_record_omission_shared_binding_invalid")
    if (not isinstance(preview.get("snapshot_id"), str)
            or not preview["snapshot_id"]
            or not isinstance(preview.get("task_family_id"), str)
            or not preview["task_family_id"]
            or preview.get("changed_context_fields") not in (
                ["developmental_history"],
                ["developmental_history",
                    "task_family_accumulated_candidate_strategy"])):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_context_invalid")
    included_context_digest = _require_digest(
        preview.get("included_context_digest"),
        "strategy_record_omission_context_digest_invalid")
    omitted_context_digest = _require_digest(
        preview.get("omitted_context_digest"),
        "strategy_record_omission_context_digest_invalid")
    if included_context_digest == omitted_context_digest:
        raise StrategyRecordOmissionError(
            "strategy_record_omission_contexts_not_distinct")
    owners = preview.get("owner_protocols")
    if not isinstance(owners, Mapping) or set(owners) != set(_OWNER_ARMS.values()):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_owner_protocols_invalid")
    owner_protocol_digests: dict[str, str] = {}
    owner_plan_digests: dict[str, str] = {}
    for arm, owner_arm in _OWNER_ARMS.items():
        owner = owners[owner_arm]
        if not isinstance(owner, Mapping):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_owner_invalid:" + arm)
        ids, digests = rosters[arm]
        owner_protocol_digests[arm] = _verify_owner_protocol(owner,
            arm=arm, task_digest=task_digest,
            target_model_identity_digest=target_model_identity_digest,
            snapshot_id=preview["snapshot_id"],
            snapshot_digest=preview["snapshot_digest"],
            generation_budget_digest=preview["generation_budget_digest"],
            record_ids=ids, record_digests=digests)
        owner_plan_digests[arm] = owner["objective_task_plan_digest"]
    if (owners["included"].get("execution_tick_id") ==
                owners["omitted"].get("execution_tick_id")):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_owner_ticks_not_distinct")

    probes = preview.get("probe_binding_digests")
    if (not isinstance(probes, list) or not probes or len(probes) > 128
            or any(not isinstance(value, str) for value in probes)
            or len(set(probes)) != len(probes)):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_probe_bindings_invalid")
    for item in probes:
        _require_digest(item, "strategy_record_omission_probe_digest_invalid")
    candidate_included = preview.get("included_candidate_digest")
    _require_digest(candidate_included,
        "strategy_record_omission_included_candidate_digest_invalid")
    candidate_omitted = preview.get("omitted_candidate_digest")
    status = preview.get("omitted_candidate_status")
    if status == "available":
        _require_digest(candidate_omitted,
            "strategy_record_omission_omitted_candidate_digest_invalid")
    elif status == "candidate_unavailable":
        if candidate_omitted is not None:
            raise StrategyRecordOmissionError(
                "strategy_record_omission_unavailable_candidate_has_digest")
    else:
        raise StrategyRecordOmissionError(
            "strategy_record_omission_candidate_status_invalid")

    prompts = {arm: owners[owner_arm].get("prompt_digest")
        for arm, owner_arm in _OWNER_ARMS.items()}
    requests = {arm: owners[owner_arm].get("request_digest")
        for arm, owner_arm in _OWNER_ARMS.items()}
    for value in (*prompts.values(), *requests.values()):
        _require_digest(value, "strategy_record_omission_prompt_binding_invalid")
    if len(set(prompts.values())) != 2 or len(set(requests.values())) != 2:
        raise StrategyRecordOmissionError(
            "strategy_record_omission_prompts_not_distinct")
    prompt_chars = preview.get("prompt_chars_by_arm")
    if (not isinstance(prompt_chars, Mapping)
            or set(prompt_chars) != set(_OWNER_ARMS)
            or any(type(value) is not int or value <= 0
                for value in prompt_chars.values())
            or preview.get("prompt_length_delta_chars") !=
                prompt_chars["included"] - prompt_chars["omitted"]):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_prompt_length_invalid")

    return {
        "preview_digest": preview_digest,
        "owner_protocol_digests": owner_protocol_digests,
        "owner_task_plan_digests": owner_plan_digests,
        "prompt_digests": prompts,
        "request_digests": requests,
        "probe_binding_digests": probes,
        "rosters": rosters,
        "target_record_id": target_record_id,
        "target_record_digest": included_by_id[target_record_id],
        "included_candidate_digest": candidate_included,
        "omitted_candidate_digest": candidate_omitted,
        "omitted_candidate_status": status,
    }


def prepare_strategy_record_omission_protocol(*, owner_preview: Mapping[str, Any],
        target_model_identity_digest: str, task_digest: str,
        generation_config_digest: str, private_task_plan_digest: str,
        answer_key: Mapping[str, int],
        held_out_probe_overlap_audit_digest: str,
        held_out_probe_overlap_task_input_digest: str,
        arm_order: Sequence[str] = ARMS) -> dict[str, Any]:
    """Freeze a one-record contrast and bind it to held-out task evidence."""
    for value, code in (
            (target_model_identity_digest,
                "strategy_record_omission_model_identity_invalid"),
            (task_digest, "strategy_record_omission_task_digest_invalid"),
            (generation_config_digest,
                "strategy_record_omission_generation_config_invalid"),
            (private_task_plan_digest,
                "strategy_record_omission_private_task_plan_invalid"),
            (held_out_probe_overlap_audit_digest,
                "strategy_record_omission_overlap_audit_invalid"),
            (held_out_probe_overlap_task_input_digest,
                "strategy_record_omission_overlap_audit_task_digest_invalid")):
        _require_digest(value, code)
    if (not isinstance(owner_preview, Mapping)
            or not isinstance(answer_key, Mapping)
            or not isinstance(arm_order, (list, tuple))
            or tuple(arm_order) not in (ARMS, tuple(reversed(ARMS)))):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_protocol_inputs_invalid")
    verified = _verify_preview(owner_preview, task_digest=task_digest,
        target_model_identity_digest=target_model_identity_digest)
    probes = verified["probe_binding_digests"]
    if (set(answer_key) != set(probes)
            or any(type(value) is not int for value in answer_key.values())):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_answer_key_invalid")
    semantic = {
        "schema_version": SCHEMA_VERSION,
        "conditions": list(arm_order),
        "intervention": "remove_one_history_record_and_rederive_candidate",
        "changed_context_fields": owner_preview.get("changed_context_fields"),
        "target_model_identity_digest": target_model_identity_digest,
        "task_digest": task_digest,
        "private_task_plan_digest": private_task_plan_digest,
        "answer_key_digest": _digest(dict(answer_key)),
        "held_out_probe_overlap_audit_digest":
            held_out_probe_overlap_audit_digest,
        "held_out_probe_overlap_task_input_digest":
            held_out_probe_overlap_task_input_digest,
        "task_family_id": owner_preview["task_family_id"],
        "task_probe_input_digest": owner_preview[
            "task_probe_input_digest"],
        "snapshot_id": owner_preview["snapshot_id"],
        "snapshot_digest": owner_preview["snapshot_digest"],
        "generation_budget_digest": owner_preview[
            "generation_budget_digest"],
        "generation_config_digest": generation_config_digest,
        "target_record_id": verified["target_record_id"],
        "target_record_digest": verified["target_record_digest"],
        "record_ids_by_arm": {
            arm: list(verified["rosters"][arm][0]) for arm in ARMS},
        "record_digests_by_arm": {
            arm: list(verified["rosters"][arm][1]) for arm in ARMS},
        "history_set_digest_by_arm": {arm: _digest({
            "record_ids": list(verified["rosters"][arm][0]),
            "record_digests": list(verified["rosters"][arm][1])})
            for arm in ARMS},
        "context_digests_by_arm": {
            "record_included": owner_preview["included_context_digest"],
            "record_omitted": owner_preview["omitted_context_digest"]},
        "owner_protocol_digests": verified["owner_protocol_digests"],
        "owner_task_plan_digests": verified["owner_task_plan_digests"],
        "owner_execution_tick_ids": {arm: owner_preview["owner_protocols"][
            _OWNER_ARMS[arm]]["execution_tick_id"] for arm in ARMS},
        "owner_prompt_pair_preview_digest": verified["preview_digest"],
        "owner_prompt_pair_preview_schema": PREVIEW_SCHEMA_VERSION,
        "prompt_digests": verified["prompt_digests"],
        "request_digests": verified["request_digests"],
        "request_digest_binding_posture": (
            "request_semantics_with_rootless_session_custody_and_volatile_authority_map_digest_elided:v2"),
        "probe_binding_digests": probes,
        "included_candidate_digest": verified["included_candidate_digest"],
        "omitted_candidate_digest": verified["omitted_candidate_digest"],
        "omitted_candidate_status": verified["omitted_candidate_status"],
        "prompt_chars_by_arm": owner_preview["prompt_chars_by_arm"],
        "prompt_length_delta_chars": owner_preview[
            "prompt_length_delta_chars"],
        "exact_pair_verified": True,
        "inference_performed": False,
        "learning_established": False,
        "authority": False,
    }
    protocol = {**semantic, "protocol_digest": _digest(semantic)}
    validate_strategy_record_omission_protocol(protocol=protocol,
        target_model_identity_digest=target_model_identity_digest,
        task_digest=task_digest)
    return {"protocol": protocol}


def validate_strategy_record_omission_protocol(*, protocol: Mapping[str, Any],
        target_model_identity_digest: str | None = None,
        task_digest: str | None = None) -> None:
    """Validate all public bindings in a frozen record-omission protocol."""
    if (not isinstance(protocol, Mapping)
            or protocol.get("schema_version") != SCHEMA_VERSION
            or protocol.get("conditions") not in
                (list(ARMS), list(reversed(ARMS)))
            or protocol.get("intervention") !=
                "remove_one_history_record_and_rederive_candidate"
            or protocol.get("request_digest_binding_posture") !=
                "request_semantics_with_rootless_session_custody_and_volatile_authority_map_digest_elided:v2"
            or protocol.get("changed_context_fields") not in (
                ["developmental_history"],
                ["developmental_history",
                    "task_family_accumulated_candidate_strategy"])
            or protocol.get("owner_prompt_pair_preview_schema") !=
                PREVIEW_SCHEMA_VERSION
            or protocol.get("exact_pair_verified") is not True
            or protocol.get("inference_performed") is not False
            or protocol.get("learning_established") is not False
            or protocol.get("authority") is not False):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_protocol_invalid")
    semantic = {key: value for key, value in protocol.items()
        if key != "protocol_digest"}
    digest = _require_digest(protocol.get("protocol_digest"),
        "strategy_record_omission_protocol_digest_invalid")
    if _digest(semantic) != digest:
        raise StrategyRecordOmissionError(
            "strategy_record_omission_protocol_digest_mismatch")
    for field in ("target_model_identity_digest", "task_digest",
            "private_task_plan_digest", "answer_key_digest",
            "held_out_probe_overlap_audit_digest",
            "held_out_probe_overlap_task_input_digest", "snapshot_digest",
            "generation_budget_digest", "generation_config_digest",
            "owner_prompt_pair_preview_digest", "task_probe_input_digest",
            "target_record_digest",
            "included_candidate_digest"):
        _require_digest(protocol.get(field),
            "strategy_record_omission_protocol_binding_invalid")
    if ((target_model_identity_digest is not None
            and protocol.get("target_model_identity_digest") !=
                target_model_identity_digest)
            or (task_digest is not None
                and protocol.get("task_digest") != task_digest)):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_expected_binding_mismatch")
    ids_by_arm = protocol.get("record_ids_by_arm")
    digests_by_arm = protocol.get("record_digests_by_arm")
    if (not isinstance(ids_by_arm, Mapping) or set(ids_by_arm) != set(ARMS)
            or not isinstance(digests_by_arm, Mapping)
            or set(digests_by_arm) != set(ARMS)):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_rosters_invalid")
    for arm in ARMS:
        ids, digests = ids_by_arm[arm], digests_by_arm[arm]
        if (not isinstance(ids, list) or not ids
                or any(not isinstance(value, str) or not value for value in ids)
                or len(set(ids)) != len(ids)
                or not isinstance(digests, list) or len(digests) != len(ids)):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_roster_invalid:" + arm)
        for value in digests:
            _require_digest(value,
                "strategy_record_omission_record_digest_invalid")
    history_set_digests = protocol.get("history_set_digest_by_arm")
    contexts = protocol.get("context_digests_by_arm")
    if (not isinstance(history_set_digests, Mapping)
            or set(history_set_digests) != set(ARMS)
            or not isinstance(contexts, Mapping) or set(contexts) != set(ARMS)):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_context_bindings_invalid")
    for arm in ARMS:
        expected_history_digest = _digest({"record_ids": ids_by_arm[arm],
            "record_digests": digests_by_arm[arm]})
        if history_set_digests[arm] != expected_history_digest:
            raise StrategyRecordOmissionError(
                "strategy_record_omission_history_set_digest_mismatch")
        _require_digest(contexts[arm],
            "strategy_record_omission_context_digest_invalid")
    if contexts[ARMS[0]] == contexts[ARMS[1]]:
        raise StrategyRecordOmissionError(
            "strategy_record_omission_contexts_not_distinct")
    included = dict(zip(ids_by_arm[ARMS[0]], digests_by_arm[ARMS[0]], strict=True))
    omitted = dict(zip(ids_by_arm[ARMS[1]], digests_by_arm[ARMS[1]], strict=True))
    target_id = protocol.get("target_record_id")
    if (not isinstance(target_id, str) or not target_id
            or target_id not in included or target_id in omitted
            or ids_by_arm[ARMS[1]] != [record_id for record_id in
                ids_by_arm[ARMS[0]] if record_id != target_id]
            or set(included) - set(omitted) != {target_id}
            or set(omitted) - set(included)
            or any(included[key] != omitted[key] for key in omitted)
            or included[target_id] != protocol.get("target_record_digest")):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_roster_difference_invalid")
    probes = protocol.get("probe_binding_digests")
    if (not isinstance(probes, list) or not probes or any(
            not isinstance(value, str) for value in probes)
            or len(set(probes)) != len(probes)):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_probes_invalid")
    for value in probes:
        _require_digest(value, "strategy_record_omission_probe_digest_invalid")
    for field in ("owner_protocol_digests", "owner_task_plan_digests",
            "owner_execution_tick_ids", "prompt_digests", "request_digests"):
        values = protocol.get(field)
        if not isinstance(values, Mapping) or set(values) != set(ARMS):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_arm_bindings_invalid:" + field)
        for value in values.values():
            if field == "owner_execution_tick_ids":
                if not isinstance(value, str) or not value:
                    raise StrategyRecordOmissionError(
                        "strategy_record_omission_execution_tick_invalid")
            else:
                _require_digest(value,
                    "strategy_record_omission_arm_digest_invalid:" + field)
    if (len(set(protocol["owner_execution_tick_ids"].values())) != 2
            or len(set(protocol["prompt_digests"].values())) != 2
            or len(set(protocol["request_digests"].values())) != 2):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_arm_bindings_not_distinct")
    status = protocol.get("omitted_candidate_status")
    candidate = protocol.get("omitted_candidate_digest")
    if status == "available":
        _require_digest(candidate,
            "strategy_record_omission_omitted_candidate_invalid")
    elif status == "candidate_unavailable":
        if candidate is not None:
            raise StrategyRecordOmissionError(
                "strategy_record_omission_unavailable_candidate_has_digest")
    else:
        raise StrategyRecordOmissionError(
            "strategy_record_omission_candidate_status_invalid")


def score_strategy_record_omission_pair(*, protocol: Mapping[str, Any],
        answer_key: Mapping[str, int],
        predictions: Mapping[str, Mapping[str, int | None]]) -> dict[str, Any]:
    """Score an answer vector; callers must separately verify invocation receipts."""
    validate_strategy_record_omission_protocol(protocol=protocol)
    probes = protocol["probe_binding_digests"]
    if (not isinstance(answer_key, Mapping) or set(answer_key) != set(probes)
            or any(type(value) is not int for value in answer_key.values())
            or _digest(dict(answer_key)) != protocol["answer_key_digest"]
            or not isinstance(predictions, Mapping)
            or set(predictions) != set(ARMS)):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_score_inputs_invalid")
    rows: dict[str, list[dict[str, Any]]] = {}
    counts: dict[str, dict[str, int]] = {}
    for arm in ARMS:
        answers = predictions[arm]
        if (not isinstance(answers, Mapping) or set(answers) != set(probes)
                or any(value is not None and type(value) is not int
                    for value in answers.values())):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_answers_invalid:" + arm)
        arm_rows = []
        for probe in probes:
            answer = answers[probe]
            outcome = ("abstained" if answer is None else
                "correct" if answer == answer_key[probe] else "incorrect")
            arm_rows.append({"probe_binding_digest": probe, "outcome": outcome})
        rows[arm] = arm_rows
        counts[arm] = {outcome: sum(row["outcome"] == outcome
            for row in arm_rows) for outcome in ("correct", "incorrect", "abstained")}
    transitions = [{"probe_binding_digest": probe,
        "record_included": rows[ARMS[0]][index]["outcome"],
        "record_omitted": rows[ARMS[1]][index]["outcome"]}
        for index, probe in enumerate(probes)]
    body = {
        "schema_version": SCORE_SCHEMA_VERSION,
        "protocol_digest": protocol["protocol_digest"],
        "answer_key_digest": protocol["answer_key_digest"],
        "probe_count": len(probes),
        "counts_by_arm": counts,
        "coverage_by_arm": {arm: len(probes) - counts[arm]["abstained"]
            for arm in ARMS},
        "selective_accuracy_by_arm": {arm: (
            counts[arm]["correct"] / (len(probes) - counts[arm]["abstained"])
            if len(probes) > counts[arm]["abstained"] else None)
            for arm in ARMS},
        "paired_outcome_transitions": transitions,
        "output_receipts_verified": False,
        "inference_performed": True,
        "learning_established": False,
        "authority": False,
    }
    return {**body, "score_digest": _digest(body)}


def score_verified_strategy_record_omission_pair(*, protocol: Mapping[str, Any],
        answer_key: Mapping[str, int],
        invocation_receipts_by_arm: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """Verify resident invocation receipts, then score their bound outputs."""
    from sentientos.governed_local_model_invocation import validate_receipt
    from work.strategy_inclusion_intervention import (
        REQUEST_DIGEST_BINDING_POSTURE, _normalize_output_values,
        _objective_output_contract, _receipt_request_matches_preview,
        _receipt_request_semantics, _unique_output_object,
        _validate_inferred_relation_output)

    validate_strategy_record_omission_protocol(protocol=protocol)
    probes = protocol["probe_binding_digests"]
    if (not isinstance(answer_key, Mapping) or set(answer_key) != set(probes)
            or any(type(value) is not int for value in answer_key.values())
            or _digest(dict(answer_key)) != protocol["answer_key_digest"]
            or not isinstance(invocation_receipts_by_arm, Mapping)
            or set(invocation_receipts_by_arm) != set(ARMS)):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_verified_score_inputs_invalid")

    predictions: dict[str, dict[str, int | None]] = {}
    receipt_bindings: dict[str, dict[str, Any]] = {}
    for arm in ARMS:
        receipt = invocation_receipts_by_arm[arm]
        if not isinstance(receipt, Mapping):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_receipt_invalid:" + arm)
        valid, reasons = validate_receipt(receipt)
        if not valid:
            raise StrategyRecordOmissionError(
                "strategy_record_omission_receipt_invalid:" + arm + ":" +
                    ",".join(reasons))
        request = receipt.get("request")
        effects = receipt.get("effects")
        identity = request.get("active_model_identity") if isinstance(
            request, Mapping) else None
        upstream = request.get("upstream_evidence") if isinstance(
            request, Mapping) else None
        linkage = request.get("linkage") if isinstance(request, Mapping) else None
        expected_ids = protocol["record_ids_by_arm"][arm]
        expected_digests = protocol["record_digests_by_arm"][arm]
        projection = (upstream.get("task_family_history_prompt_projection")
            if isinstance(upstream, Mapping) else None)
        projection_rows = (projection.get("records")
            if isinstance(projection, Mapping) else None)
        projection_body = ({key: value for key, value in projection.items()
            if key != "projection_digest"}
            if isinstance(projection, Mapping) else {})
        expected_prompt = protocol["prompt_digests"][arm].removeprefix("sha256:")
        expected_task_plan = protocol["owner_task_plan_digests"][arm]
        if (receipt.get("status") != "admitted_completed"
                or receipt.get("purpose") !=
                    "resident_developmental_history_intervention_experiment"
                or receipt.get("output_truncated") is not False
                or receipt.get("fallback_occurred") is not False
                or not isinstance(effects, Mapping)
                or effects.get("local_model_inference") is not True
                or not isinstance(request, Mapping)
                or request.get("prompt_digest") != expected_prompt
                or not _receipt_request_matches_preview(request=request,
                    expected_preview_digest=protocol["request_digests"][arm],
                    request_digest_binding_posture=(
                        REQUEST_DIGEST_BINDING_POSTURE))
                or request.get("expected_output_format") != "json"
                or not isinstance(identity, Mapping)
                or _digest(dict(identity)) !=
                    protocol["target_model_identity_digest"]
                or not isinstance(receipt.get("generation_config"), Mapping)
                or _digest(dict(receipt["generation_config"])) !=
                    protocol["generation_config_digest"]
                or not isinstance(upstream, Mapping)
                or upstream.get("objective_task_digest") != protocol["task_digest"]
                or upstream.get("objective_task_plan_digest") != expected_task_plan
                or not isinstance(linkage, Mapping)
                or linkage.get("condition_id") != "history_present"
                or linkage.get("history_present") is not True
                or linkage.get("condition_group") != protocol[
                    "owner_execution_tick_ids"][arm] + ":retrieval-comparison"
                or not isinstance(request.get("budget"), Mapping)
                or _digest(dict(request["budget"])) !=
                    protocol["generation_budget_digest"]
                or not isinstance(projection, Mapping)
                or not isinstance(projection_rows, list)
                or projection.get("projection_digest") != _digest(projection_body)
                or projection.get("condition_id") != "history_present"
                or projection.get("treatment") != "present"
                or projection.get("task_family_id") != protocol["task_family_id"]
                or [row.get("record_id") for row in projection_rows
                    if isinstance(row, Mapping)] != expected_ids
                or [row.get("record_digest") for row in projection_rows
                    if isinstance(row, Mapping)] != expected_digests
                or projection.get("task_probe_input_count") != len(probes)
                or projection.get("task_probe_input_digest") !=
                    protocol["task_probe_input_digest"]
                or projection.get("governed_request_prompt_digest") !=
                    request.get("prompt_digest")):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_receipt_binding_mismatch:" + arm)
        output_text = receipt.get("output_text")
        if not isinstance(output_text, str):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_receipt_output_missing:" + arm)
        try:
            decoded = json.loads(output_text, object_pairs_hook=_unique_output_object,
                parse_constant=lambda value: (_ for _ in ()).throw(
                    ValueError("non_json_constant:" + value)))
        except (json.JSONDecodeError, TypeError, ValueError) as exc:
            raise StrategyRecordOmissionError(
                "strategy_record_omission_receipt_output_invalid:" + arm) from exc
        if not isinstance(decoded, Mapping):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_receipt_output_shape_invalid:" + arm)
        allow_abstention, include_confidence, include_relation = (
            _objective_output_contract(request.get("structured_output_schema"),
                len(probes)))
        expected_fields = {"answers"}
        if include_confidence:
            expected_fields.add("confidence_basis_points")
        if include_relation:
            expected_fields.add("inferred_relation")
        if set(decoded) != expected_fields:
            raise StrategyRecordOmissionError(
                "strategy_record_omission_receipt_output_shape_invalid:" + arm)
        answers = _normalize_output_values(decoded["answers"], probes,
            field="answers", allow_null=allow_abstention)
        if include_confidence:
            confidence = _normalize_output_values(
                decoded["confidence_basis_points"], probes,
                field="confidence", allow_null=True)
            if (any(value is not None and not 0 <= value <= 10000
                    for value in confidence.values())
                    or any((answers[probe] is None) !=
                        (confidence[probe] is None) for probe in probes)):
                raise StrategyRecordOmissionError(
                    "strategy_record_omission_receipt_confidence_invalid:" + arm)
        if include_relation:
            _validate_inferred_relation_output(decoded["inferred_relation"],
                arm=arm)
        predictions[arm] = answers
        receipt_bindings[arm] = {
            "receipt_id": receipt.get("receipt_id"),
            "receipt_digest": receipt.get("receipt_digest"),
            "request_id": request.get("request_id"),
            "request_digest": request.get("request_digest"),
            "prompt_digest": request.get("prompt_digest"),
            "output_digest": receipt.get("output_digest"),
        }
        for field in ("receipt_id", "receipt_digest", "request_id",
                "output_digest"):
            value = receipt_bindings[arm][field]
            if not isinstance(value, str) or not value:
                raise StrategyRecordOmissionError(
                    "strategy_record_omission_receipt_identity_invalid:" + arm)

    score = score_strategy_record_omission_pair(protocol=protocol,
        answer_key=answer_key, predictions=predictions)
    body = {key: value for key, value in score.items() if key != "score_digest"}
    body.update({
        "invocation_receipts_by_arm": receipt_bindings,
        "output_receipts_verified": True,
        "scoring_posture": "private_answer_key_and_governed_receipt_replay",
        "independent_scorer_attested": False,
    })
    return {**body, "score_digest": _digest(body)}


def derive_strategy_record_omission_request_bindings(*, protocol: Mapping[str, Any],
        objective_task: Any) -> dict[str, dict[str, str]]:
    """Derive unique staging request identities for the frozen owner ticks."""
    if (not callable(getattr(objective_task, "specification", None))
            or not callable(getattr(objective_task, "public_descriptor", None))):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_executor_task_invalid")
    descriptor = objective_task.public_descriptor()
    if (not isinstance(descriptor, Mapping)
            or descriptor.get("task_digest") != protocol.get("task_digest")):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_executor_task_mismatch")
    validate_strategy_record_omission_protocol(protocol=protocol,
        task_digest=descriptor["task_digest"])
    from sentientos.resident_developmental_cognition import (
        objective_request_payload,
    )
    bindings: dict[str, dict[str, str]] = {}
    for arm in ARMS:
        request_id = ("strategy-record-omission:" +
            protocol["protocol_digest"].removeprefix("sha256:") + ":" + arm)
        payload = objective_request_payload(request_id=request_id,
            task=objective_task)
        bindings[arm] = {"request_id": request_id,
            "request_digest": payload["request_digest"]}
    return bindings


def verify_strategy_record_omission_score_artifact(*, score_artifact: Mapping[str, Any],
        protocol: Mapping[str, Any], answer_key: Mapping[str, int],
        invocation_receipts_by_arm: Mapping[str, Mapping[str, Any]]) -> None:
    """Reconstruct a stored answer-free report from its frozen key and receipts."""
    if not isinstance(score_artifact, Mapping):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_score_artifact_invalid")
    reconstructed = score_verified_strategy_record_omission_pair(
        protocol=protocol, answer_key=answer_key,
        invocation_receipts_by_arm=invocation_receipts_by_arm)
    if dict(score_artifact) != reconstructed:
        raise StrategyRecordOmissionError(
            "strategy_record_omission_score_artifact_reconstruction_mismatch")


class StrategyRecordOmissionJournal:
    """Immutable protocol, one-shot arm claims, receipts, and score journal."""

    def __init__(self, *, store: Any) -> None:
        if (not callable(getattr(store, "_write_immutable", None))
                or not callable(getattr(store, "_read_json", None))
                or not hasattr(store, "protocols")
                or not hasattr(store, "runs")):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_journal_store_invalid")
        from work.historical_examples_intervention import (
            HistoricalExamplesPairJournal,
        )
        self._store = store
        self._task_journal = HistoricalExamplesPairJournal(store=store)

    def _identifier(self, value: Any, code: str) -> str:
        return _require_digest(value, code)[7:31]

    def _publish(self, path: Any, semantic: Mapping[str, Any]) -> dict[str, Any]:
        value = {**dict(semantic), "journal_record_digest": _digest(dict(semantic))}
        try:
            self._store._write_immutable(path, value)
            stored = self._store._read_json(path)
        except Exception as exc:
            raise StrategyRecordOmissionError(
                "strategy_record_omission_journal_publish_failed") from exc
        if stored != value:
            raise StrategyRecordOmissionError(
                "strategy_record_omission_journal_readback_mismatch")
        return dict(stored)

    def _load(self, path: Any) -> dict[str, Any] | None:
        try:
            value = self._store._read_json(path)
        except FileNotFoundError:
            return None
        except Exception as exc:
            raise StrategyRecordOmissionError(
                "strategy_record_omission_journal_read_failed") from exc
        if not isinstance(value, Mapping):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_journal_record_invalid")
        semantic = {key: item for key, item in value.items()
            if key != "journal_record_digest"}
        if value.get("journal_record_digest") != _digest(semantic):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_journal_record_digest_mismatch")
        return dict(value)

    def _protocol_path(self, protocol_digest: str) -> Any:
        identifier = self._identifier(protocol_digest,
            "strategy_record_omission_protocol_digest_invalid")
        return self._store.protocols / (
            f"devexp-record-omission-protocol-{identifier}.json")

    def _audit_path(self, protocol_digest: str) -> Any:
        identifier = self._identifier(protocol_digest,
            "strategy_record_omission_protocol_digest_invalid")
        return self._store.protocols / (
            f"devexp-record-omission-audit-{identifier}.json")

    def _event_path(self, protocol_digest: str, arm: str, event: str) -> Any:
        if arm not in ARMS or event not in {"claim", "result", "score"}:
            raise StrategyRecordOmissionError(
                "strategy_record_omission_journal_event_invalid")
        identity = _digest({"domain":
            "sentientos.strategy_record_omission_journal_event:v1",
            "protocol_digest": protocol_digest, "arm": arm,
            "event": event})[7:31]
        return self._store.runs / f"devexp-record-omission-{identity}.json"

    def persist_private_task_plan(self, *, objective_task: Any) -> str:
        return self._task_journal.persist_private_task_plan(
            objective_task=objective_task)

    def load_private_task_plan(self, *, task_digest: str,
            task_plan_digest: str) -> Any:
        return self._task_journal.load_private_task_plan(
            task_digest=task_digest, task_plan_digest=task_plan_digest)

    def persist_preflight_audit(self, *, protocol: Mapping[str, Any],
            audit: Mapping[str, Any]) -> dict[str, Any]:
        validate_strategy_record_omission_protocol(protocol=protocol)
        from work.historical_examples_intervention import (
            verify_historical_examples_probe_history_overlap_audit,
        )
        try:
            checked = verify_historical_examples_probe_history_overlap_audit(audit)
        except (TypeError, ValueError) as exc:
            raise StrategyRecordOmissionError(
                "strategy_record_omission_overlap_audit_invalid") from exc
        audit_digest = _digest(checked)
        if (audit_digest != protocol["held_out_probe_overlap_audit_digest"]
                or checked.get("task_probe_count") != len(
                    protocol["probe_binding_digests"])
                or checked.get("task_probe_input_digest") !=
                    protocol["held_out_probe_overlap_task_input_digest"]):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_overlap_audit_protocol_mismatch")
        semantic = {"schema_version":
                "sentientos.strategy_record_omission_preflight_audit:v1",
            "protocol_digest": protocol["protocol_digest"],
            "audit_digest": audit_digest, "audit": checked,
            "authority": False}
        self._publish(self._audit_path(protocol["protocol_digest"]), semantic)
        return self.load_preflight_audit(protocol_digest=protocol[
            "protocol_digest"], expected_audit_digest=audit_digest)

    def load_preflight_audit(self, *, protocol_digest: str,
            expected_audit_digest: str) -> dict[str, Any]:
        _require_digest(expected_audit_digest,
            "strategy_record_omission_overlap_audit_digest_invalid")
        value = self._load(self._audit_path(protocol_digest))
        if value is None:
            raise StrategyRecordOmissionError(
                "strategy_record_omission_overlap_audit_missing")
        semantic = {key: item for key, item in value.items()
            if key != "journal_record_digest"}
        if (semantic.get("schema_version") !=
                "sentientos.strategy_record_omission_preflight_audit:v1"
                or semantic.get("protocol_digest") != protocol_digest
                or semantic.get("audit_digest") != expected_audit_digest
                or semantic.get("authority") is not False
                or not isinstance(semantic.get("audit"), Mapping)
                or _digest(dict(semantic["audit"])) != expected_audit_digest):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_overlap_audit_binding_invalid")
        from work.historical_examples_intervention import (
            verify_historical_examples_probe_history_overlap_audit,
        )
        try:
            checked = verify_historical_examples_probe_history_overlap_audit(
                semantic["audit"])
        except (TypeError, ValueError) as exc:
            raise StrategyRecordOmissionError(
                "strategy_record_omission_overlap_audit_invalid") from exc
        if _digest(checked) != expected_audit_digest:
            raise StrategyRecordOmissionError(
                "strategy_record_omission_overlap_audit_digest_mismatch")
        return checked

    def persist_protocol(self, *, protocol: Mapping[str, Any]) -> dict[str, Any]:
        validate_strategy_record_omission_protocol(protocol=protocol)
        self.load_private_task_plan(task_digest=protocol["task_digest"],
            task_plan_digest=protocol["private_task_plan_digest"])
        audit = self.load_preflight_audit(
            protocol_digest=protocol["protocol_digest"],
            expected_audit_digest=protocol[
                "held_out_probe_overlap_audit_digest"])
        if (audit.get("task_probe_count") != len(
                    protocol["probe_binding_digests"])
                or audit.get("task_probe_input_digest") !=
                    protocol["held_out_probe_overlap_task_input_digest"]):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_overlap_audit_protocol_mismatch")
        semantic = {"schema_version":
                "sentientos.strategy_record_omission_journal_protocol:v1",
            "protocol_digest": protocol["protocol_digest"],
            "protocol": dict(protocol), "authority": False}
        self._publish(self._protocol_path(protocol["protocol_digest"]), semantic)
        return self.load_protocol(protocol_digest=protocol["protocol_digest"])

    def load_protocol(self, *, protocol_digest: str) -> dict[str, Any]:
        value = self._load(self._protocol_path(protocol_digest))
        if value is None:
            raise StrategyRecordOmissionError(
                "strategy_record_omission_journal_protocol_missing")
        semantic = {key: item for key, item in value.items()
            if key != "journal_record_digest"}
        protocol = semantic.get("protocol")
        if (set(value) != {"schema_version", "protocol_digest", "protocol",
                "authority", "journal_record_digest"}
                or semantic.get("schema_version") !=
                    "sentientos.strategy_record_omission_journal_protocol:v1"
                or semantic.get("protocol_digest") != protocol_digest
                or semantic.get("authority") is not False
                or not isinstance(protocol, Mapping)
                or protocol.get("protocol_digest") != protocol_digest):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_journal_protocol_binding_invalid")
        validate_strategy_record_omission_protocol(protocol=protocol)
        self.load_private_task_plan(task_digest=protocol["task_digest"],
            task_plan_digest=protocol["private_task_plan_digest"])
        audit = self.load_preflight_audit(protocol_digest=protocol_digest,
            expected_audit_digest=protocol[
                "held_out_probe_overlap_audit_digest"])
        if (audit.get("task_probe_count") != len(
                    protocol["probe_binding_digests"])
                or audit.get("task_probe_input_digest") !=
                    protocol["held_out_probe_overlap_task_input_digest"]):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_overlap_audit_protocol_mismatch")
        return dict(protocol)

    def arm_state(self, *, protocol_digest: str, arm: str) -> dict[str, Any]:
        protocol = self.load_protocol(protocol_digest=protocol_digest)
        if arm not in protocol["conditions"]:
            raise StrategyRecordOmissionError(
                "strategy_record_omission_journal_arm_invalid")
        claim = self._load(self._event_path(protocol_digest, arm, "claim"))
        result = self._load(self._event_path(protocol_digest, arm, "result"))
        if claim is None:
            if result is not None:
                raise StrategyRecordOmissionError(
                    "strategy_record_omission_result_without_claim")
            return {"status": "not_started", "protocol_digest": protocol_digest,
                "arm": arm}
        claim_semantic = {key: value for key, value in claim.items()
            if key != "journal_record_digest"}
        if (claim_semantic != {"schema_version":
                    "sentientos.strategy_record_omission_arm_claim:v1",
                "protocol_digest": protocol_digest, "arm": arm,
                "invoke_once": True, "authority": False}):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_claim_invalid")
        if result is None:
            return {"status": "claimed_without_receipt", "claim": claim_semantic,
                "protocol_digest": protocol_digest, "arm": arm}
        result_semantic = {key: value for key, value in result.items()
            if key != "journal_record_digest"}
        receipt = result_semantic.get("receipt")
        if (set(result) != {"schema_version", "protocol_digest", "arm",
                "receipt", "receipt_id", "receipt_digest", "authority",
                "journal_record_digest"}
                or result_semantic.get("schema_version") !=
                    "sentientos.strategy_record_omission_arm_result:v1"
                or result_semantic.get("protocol_digest") != protocol_digest
                or result_semantic.get("arm") != arm
                or result_semantic.get("authority") is not False
                or not isinstance(receipt, Mapping)
                or result_semantic.get("receipt_id") != receipt.get("receipt_id")
                or result_semantic.get("receipt_digest") !=
                    receipt.get("receipt_digest")):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_result_invalid")
        from sentientos.governed_local_model_invocation import validate_receipt
        valid, reasons = validate_receipt(receipt)
        if not valid:
            raise StrategyRecordOmissionError(
                "strategy_record_omission_archived_receipt_invalid:" +
                    ",".join(reasons))
        return {"status": "completed", "receipt": dict(receipt),
            "protocol_digest": protocol_digest, "arm": arm}

    def claim_arm(self, *, protocol_digest: str, arm: str) -> dict[str, Any]:
        protocol = self.load_protocol(protocol_digest=protocol_digest)
        if arm not in protocol["conditions"]:
            raise StrategyRecordOmissionError(
                "strategy_record_omission_journal_arm_invalid")
        if self.arm_state(protocol_digest=protocol_digest, arm=arm)[
                "status"] != "not_started":
            raise StrategyRecordOmissionError(
                "strategy_record_omission_arm_already_claimed")
        semantic = {"schema_version":
                "sentientos.strategy_record_omission_arm_claim:v1",
            "protocol_digest": protocol_digest, "arm": arm,
            "invoke_once": True, "authority": False}
        path = self._event_path(protocol_digest, arm, "claim")
        try:
            created = self._store._write_immutable(path,
                {**semantic, "journal_record_digest": _digest(semantic)})
        except Exception as exc:
            raise StrategyRecordOmissionError(
                "strategy_record_omission_claim_publish_failed") from exc
        if not created:
            raise StrategyRecordOmissionError(
                "strategy_record_omission_arm_already_claimed")
        return semantic

    def complete_arm(self, *, protocol: Mapping[str, Any], arm: str,
            receipt: Mapping[str, Any]) -> dict[str, Any]:
        protocol_digest = protocol.get("protocol_digest")
        state = self.arm_state(protocol_digest=protocol_digest, arm=arm)
        if state["status"] not in {"claimed_without_receipt", "completed"}:
            raise StrategyRecordOmissionError(
                "strategy_record_omission_arm_claim_required")
        if state["status"] == "completed":
            if dict(state["receipt"]) != dict(receipt):
                raise StrategyRecordOmissionError(
                    "strategy_record_omission_receipt_collision")
            return {"receipt_id": receipt.get("receipt_id"),
                "receipt_digest": receipt.get("receipt_digest")}
        from sentientos.governed_local_model_invocation import validate_receipt
        valid, reasons = validate_receipt(receipt)
        if not valid:
            raise StrategyRecordOmissionError(
                "strategy_record_omission_receipt_invalid:" + ",".join(reasons))
        semantic = {"schema_version":
                "sentientos.strategy_record_omission_arm_result:v1",
            "protocol_digest": protocol_digest, "arm": arm,
            "receipt": dict(receipt),
            "receipt_id": receipt.get("receipt_id"),
            "receipt_digest": receipt.get("receipt_digest"),
            "authority": False}
        self._publish(self._event_path(protocol_digest, arm, "result"), semantic)
        self.arm_state(protocol_digest=protocol_digest, arm=arm)
        return {"receipt_id": semantic["receipt_id"],
            "receipt_digest": semantic["receipt_digest"]}

    def _answer_key(self, protocol: Mapping[str, Any]) -> dict[str, int]:
        task = self.load_private_task_plan(task_digest=protocol["task_digest"],
            task_plan_digest=protocol["private_task_plan_digest"])
        descriptor = task.public_descriptor()
        specification = task.specification()
        probes = descriptor.get("probe_inputs")
        multiplier, offset = (specification.get("multiplier"),
            specification.get("offset"))
        if (not isinstance(probes, (list, tuple))
                or len(probes) != len(protocol["probe_binding_digests"])
                or type(multiplier) is not int or type(offset) is not int):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_private_task_invalid")
        answer_key = {_digest({
            "schema_version": "sentientos.objective_probe_binding:v1",
            "task_digest": descriptor["task_digest"],
            "probe_index": index, "probe_input": probe}):
                multiplier * probe + offset
            for index, probe in enumerate(probes)}
        if answer_key.keys() != set(protocol["probe_binding_digests"]):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_private_probe_binding_mismatch")
        return answer_key

    def persist_score(self, *, protocol_digest: str,
            score: Mapping[str, Any]) -> dict[str, Any]:
        protocol = self.load_protocol(protocol_digest=protocol_digest)
        receipts: dict[str, Mapping[str, Any]] = {}
        for arm in protocol["conditions"]:
            state = self.arm_state(protocol_digest=protocol_digest, arm=arm)
            if state["status"] != "completed":
                raise StrategyRecordOmissionError(
                    "strategy_record_omission_score_before_both_arms")
            receipts[arm] = state["receipt"]
        verify_strategy_record_omission_score_artifact(score_artifact=score,
            protocol=protocol, answer_key=self._answer_key(protocol),
            invocation_receipts_by_arm=receipts)
        semantic = {"schema_version":
                "sentientos.strategy_record_omission_pair_score:v1",
            "protocol_digest": protocol_digest, "score": dict(score),
            "authority": False}
        self._publish(self._event_path(protocol_digest, ARMS[0], "score"),
            semantic)
        return dict(score)

    def load_score(self, *, protocol_digest: str) -> dict[str, Any]:
        protocol = self.load_protocol(protocol_digest=protocol_digest)
        receipts: dict[str, Mapping[str, Any]] = {}
        for arm in protocol["conditions"]:
            state = self.arm_state(protocol_digest=protocol_digest, arm=arm)
            if state["status"] != "completed":
                raise StrategyRecordOmissionError(
                    "strategy_record_omission_score_before_both_arms")
            receipts[arm] = state["receipt"]
        value = self._load(self._event_path(protocol_digest, ARMS[0], "score"))
        if value is None:
            raise StrategyRecordOmissionError(
                "strategy_record_omission_score_missing")
        semantic = {key: item for key, item in value.items()
            if key != "journal_record_digest"}
        score = semantic.get("score")
        if (set(value) != {"schema_version", "protocol_digest", "score",
                "authority", "journal_record_digest"}
                or semantic.get("schema_version") !=
                    "sentientos.strategy_record_omission_pair_score:v1"
                or semantic.get("protocol_digest") != protocol_digest
                or semantic.get("authority") is not False
                or not isinstance(score, Mapping)):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_saved_score_invalid")
        verify_strategy_record_omission_score_artifact(score_artifact=score,
            protocol=protocol, answer_key=self._answer_key(protocol),
            invocation_receipts_by_arm=receipts)
        return dict(score)


def freeze_strategy_record_omission_pair(*, journal: StrategyRecordOmissionJournal,
        owner_preview: Mapping[str, Any], objective_task: Any,
        generation_config_digest: str, held_out_probe_overlap_audit: Mapping[str, Any],
        arm_order: Sequence[str] = ARMS) -> dict[str, Any]:
    """Persist the private task/key and overlap proof, then freeze the protocol."""
    if (not callable(getattr(objective_task, "specification", None))
            or not callable(getattr(objective_task, "public_descriptor", None))
            or not isinstance(owner_preview, Mapping)):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_freeze_inputs_invalid")
    descriptor = objective_task.public_descriptor()
    specification = objective_task.specification()
    _require_digest(generation_config_digest,
        "strategy_record_omission_generation_config_invalid")
    probes = descriptor.get("probe_inputs") if isinstance(descriptor, Mapping) else None
    multiplier = specification.get("multiplier") if isinstance(
        specification, Mapping) else None
    offset = specification.get("offset") if isinstance(specification, Mapping) else None
    if (not isinstance(descriptor, Mapping)
            or descriptor.get("task_digest") != owner_preview.get("task_digest")
            or not isinstance(probes, (list, tuple)) or not probes
            or any(type(probe) is not int for probe in probes)
            or type(multiplier) is not int or type(offset) is not int):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_private_task_invalid")
    _verify_preview(owner_preview,
        task_digest=descriptor["task_digest"],
        target_model_identity_digest=owner_preview.get(
            "target_model_identity_digest"))
    _require_digest(owner_preview.get("target_model_identity_digest"),
        "strategy_record_omission_model_identity_invalid")
    expected_probe_bindings = [_digest({
        "schema_version": "sentientos.objective_probe_binding:v1",
        "task_digest": descriptor["task_digest"],
        "probe_index": index, "probe_input": probe})
        for index, probe in enumerate(probes)]
    if (owner_preview.get("probe_binding_digests") != expected_probe_bindings
            or owner_preview.get("task_probe_input_digest") !=
                _digest({"probe_inputs": list(probes)})):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_task_probe_bindings_mismatch")
    from work.historical_examples_intervention import (
        verify_historical_examples_probe_history_overlap_audit,
    )
    try:
        checked_audit = verify_historical_examples_probe_history_overlap_audit(
            held_out_probe_overlap_audit)
    except (TypeError, ValueError) as exc:
        raise StrategyRecordOmissionError(
            "strategy_record_omission_overlap_audit_invalid") from exc
    if (checked_audit.get("task_probe_count") != len(probes)
            or checked_audit.get("task_probe_input_digest") !=
                _digest(list(probes))):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_overlap_audit_task_mismatch")
    private_task_plan_digest = journal.persist_private_task_plan(
        objective_task=objective_task)
    answer_key = {_digest({
        "schema_version": "sentientos.objective_probe_binding:v1",
        "task_digest": descriptor["task_digest"],
        "probe_index": index, "probe_input": probe}):
            multiplier * probe + offset
        for index, probe in enumerate(probes)}
    protocol = prepare_strategy_record_omission_protocol(
        owner_preview=owner_preview,
        target_model_identity_digest=owner_preview.get(
            "target_model_identity_digest"),
        task_digest=descriptor["task_digest"],
        generation_config_digest=generation_config_digest,
        private_task_plan_digest=private_task_plan_digest,
        answer_key=answer_key,
        held_out_probe_overlap_audit_digest=_digest(checked_audit),
        held_out_probe_overlap_task_input_digest=checked_audit[
            "task_probe_input_digest"],
        arm_order=arm_order)["protocol"]
    journal.persist_preflight_audit(protocol=protocol, audit=checked_audit)
    return journal.persist_protocol(protocol=protocol)


def execute_strategy_record_omission_pair_once(*, journal: StrategyRecordOmissionJournal,
        protocol: Mapping[str, Any], answer_key: Mapping[str, int] | None = None,
        execute_arm: Any) -> dict[str, Any]:
    """Execute only unclaimed arms; ambiguous claims stop without a retry."""
    validate_strategy_record_omission_protocol(protocol=protocol)
    effective_answer_key = (journal._answer_key(protocol)
        if answer_key is None else answer_key)
    if (not callable(execute_arm) or not isinstance(effective_answer_key, Mapping)
            or _digest(dict(effective_answer_key)) !=
                protocol.get("answer_key_digest")):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_runner_inputs_invalid")
    persisted = journal.persist_protocol(protocol=protocol)
    receipts: dict[str, Mapping[str, Any]] = {}
    for arm in persisted["conditions"]:
        state = journal.arm_state(protocol_digest=persisted[
            "protocol_digest"], arm=arm)
        if state["status"] == "claimed_without_receipt":
            raise StrategyRecordOmissionError(
                "strategy_record_omission_ambiguous_claim_requires_recovery:" + arm)
        if state["status"] == "completed":
            receipts[arm] = state["receipt"]
            continue
        journal.claim_arm(protocol_digest=persisted["protocol_digest"], arm=arm)
        receipt = execute_arm(arm, persisted)
        if not isinstance(receipt, Mapping):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_runner_receipt_missing:" + arm)
        journal.complete_arm(protocol=persisted, arm=arm, receipt=receipt)
        receipts[arm] = dict(receipt)
    score = score_verified_strategy_record_omission_pair(
        protocol=persisted, answer_key=effective_answer_key,
        invocation_receipts_by_arm=receipts)
    return journal.persist_score(protocol_digest=persisted[
        "protocol_digest"], score=score)


def build_resident_strategy_record_omission_arm_executor(*, owner: Any,
        snapshot: Any, objective_task: Any
        ) -> Any:
    """Execute one frozen arm while guarding the selected history inventory."""
    if (not callable(getattr(owner, "run_objective_intervention_once", None))
            or not callable(getattr(owner, "verified_cognition_observation", None))
            or not callable(getattr(owner,
                "verified_cognition_invocation_receipt", None))
            or not callable(getattr(objective_task, "specification", None))
            or not callable(getattr(objective_task, "public_descriptor", None))):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_resident_executor_dependencies_invalid")
    history_store = getattr(getattr(owner, "writeback", None), "store", None)
    read_records = getattr(history_store, "records", None)
    read_receipts = getattr(history_store, "receipts", None)
    lock_factory = getattr(owner, "_composition_lock", None)
    if (not callable(read_records) or not callable(read_receipts)
            or not callable(lock_factory)):
        raise StrategyRecordOmissionError(
            "strategy_record_omission_history_inventory_unavailable")

    request_bindings: dict[str, dict[str, str]] | None = None
    baseline_inventory: str | None = None

    def history_inventory(protocol: Mapping[str, Any]) -> str:
        with lock_factory():
            records = read_records()
            receipts = read_receipts()
        if not isinstance(records, (list, tuple)):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_history_inventory_invalid")
        record_rows: list[dict[str, str]] = []
        record_digests: dict[str, str] = {}
        for record in records:
            record_id = getattr(record, "record_id", None)
            record_digest = getattr(record, "record_digest", None)
            if (not isinstance(record_id, str) or not record_id
                    or not isinstance(record_digest, str)
                    or record_id in record_digests):
                raise StrategyRecordOmissionError(
                    "strategy_record_omission_history_inventory_invalid")
            normalized = _normalized_digest(record_digest,
                "strategy_record_omission_history_inventory_invalid")
            record_digests[record_id] = normalized
            record_rows.append({"record_id": record_id,
                "record_digest": normalized})
        expected_all: dict[str, str] = {}
        for arm in ARMS:
            expected_all.update(dict(zip(protocol["record_ids_by_arm"][arm],
                protocol["record_digests_by_arm"][arm], strict=True)))
        if any(record_digests.get(record_id) != record_digest
                for record_id, record_digest in expected_all.items()):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_selected_history_changed")
        if not isinstance(receipts, (list, tuple)):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_history_receipts_invalid")
        receipt_rows: list[dict[str, str]] = []
        covered_record_ids: set[str] = set()
        for receipt in receipts:
            receipt_id = getattr(receipt, "receipt_id", None)
            receipt_digest = getattr(receipt, "receipt_digest", None)
            record_id = getattr(receipt, "record_id", None)
            record_digest = getattr(receipt, "record_digest", None)
            if (not isinstance(receipt_id, str) or not receipt_id
                    or not isinstance(receipt_digest, str)
                    or not isinstance(record_id, str)
                    or not isinstance(record_digest, str)):
                raise StrategyRecordOmissionError(
                    "strategy_record_omission_history_receipt_invalid")
            normalized_receipt = _normalized_digest(receipt_digest,
                "strategy_record_omission_history_receipt_invalid")
            normalized_record = _normalized_digest(record_digest,
                "strategy_record_omission_history_receipt_invalid")
            if record_digests.get(record_id) != normalized_record:
                raise StrategyRecordOmissionError(
                    "strategy_record_omission_history_receipt_record_mismatch")
            if record_id in expected_all:
                covered_record_ids.add(record_id)
            receipt_rows.append({"receipt_id": receipt_id,
                "receipt_digest": normalized_receipt})
        if not set(expected_all).issubset(covered_record_ids):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_selected_history_receipts_missing")
        return _digest({
            "record_inventory_digest": _digest(sorted(record_rows,
                key=lambda row: row["record_id"])),
            "receipt_inventory_digest": _digest(sorted(receipt_rows,
                key=lambda row: row["receipt_id"])),
        })

    def execute(arm: str, protocol: Mapping[str, Any]) -> Mapping[str, Any]:
        nonlocal request_bindings, baseline_inventory
        if arm not in ARMS or not isinstance(protocol, Mapping):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_resident_executor_arm_invalid")
        validate_strategy_record_omission_protocol(protocol=protocol,
            task_digest=objective_task.public_descriptor().get("task_digest"))
        if request_bindings is None:
            request_bindings = derive_strategy_record_omission_request_bindings(
                protocol=protocol, objective_task=objective_task)
        observed_baseline = history_inventory(protocol)
        if baseline_inventory is None:
            baseline_inventory = observed_baseline
        elif observed_baseline != baseline_inventory:
            raise StrategyRecordOmissionError(
                "strategy_record_omission_history_mutated_between_arms")
        tick_id = protocol["owner_execution_tick_ids"][arm]
        try:
            result = owner.run_objective_intervention_once(
                snapshot=snapshot, tick_id=tick_id,
                objective_task=objective_task,
                request_id=request_bindings[arm]["request_id"],
                request_digest=request_bindings[arm]["request_digest"],
                history_record_allowlist=tuple(
                    protocol["record_ids_by_arm"][arm]),
                accumulated_strategy_inclusion="included",
                strategy_pair_protocol=protocol)
        finally:
            after_inventory = history_inventory(protocol)
            if after_inventory != observed_baseline:
                raise StrategyRecordOmissionError(
                    "strategy_record_omission_history_mutated_during_arm")
        observation_ids = getattr(result, "cognition_observation_ids", ())
        if (getattr(result, "status", None) !=
                "objective_strategy_arm_completed"
                or getattr(result, "tick_id", None) != tick_id
                or not isinstance(observation_ids, (list, tuple))
                or len(observation_ids) != 1
                or not isinstance(observation_ids[0], str)):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_resident_executor_result_invalid")
        observation = owner.verified_cognition_observation(observation_ids[0])
        if (not isinstance(observation, Mapping)
                or observation.get("tick_id") != tick_id
                or observation.get("condition_id") != "history_present"
                or observation.get("observation_id") != observation_ids[0]
                or not isinstance(observation.get("observation_digest"), str)):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_resident_observation_invalid")
        receipt = owner.verified_cognition_invocation_receipt(
            observation_ids[0], observation["observation_digest"])
        if not isinstance(receipt, Mapping):
            raise StrategyRecordOmissionError(
                "strategy_record_omission_resident_receipt_invalid")
        return dict(receipt)

    return execute
