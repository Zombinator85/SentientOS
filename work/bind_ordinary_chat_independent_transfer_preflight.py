"""Bind owner-generated prompt captures for a CPU-preflighted transfer plan."""
from __future__ import annotations

import hashlib
import re
from typing import Any, Mapping, Sequence

from work.build_ordinary_chat_independent_transfer_plan import (
    ARMS, SESSIONS, TIERS, OUTPUT_CONSTRAINT, _canonical_digest,
    _score_bound_evidence_digest, validate_prior_exposure_inventory,
)
from sentientos.cognition_retrieval import (
    derive_ordinary_chat_integer_affine_hypothesis_from_correct_rows,
    derive_ordinary_chat_integer_affine_negative_control,
)
from sentientos.local_model_authority import digest_payload
from work.ordinary_chat_transfer_model_identity import (
    LEGACY_IDENTITY_NORMALIZATION, MODEL_ARTIFACT_BRIDGE_AUDIT_SHA256,
    LEGACY_MANIFEST_SIZE_BYTES, MODEL_ARTIFACT_SIZE_BYTES, MODEL_CONTENT_SHA256,
    MODEL_MANIFEST_SHA256,
)
from sentientos.developmental_model_replacement_experiment import (
    FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS,
    FIXED_OBJECTIVE_TASK_FAMILY_PROBE_RANGES,
)


_HEX_DIGEST = re.compile(r"(?:sha256:)?[0-9a-f]{64}")


def bind_preflight(plan: Mapping[str, Any],
        captures: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Validate 24 prompt captures without invoking or loading a model."""
    plan_schema = plan.get("schema")
    source_precommit = plan.get("source_precommit")
    is_source_precommitted = plan_schema == (
        "sentientos.ordinary_chat_independent_transfer_plan_draft:v3")
    if (plan_schema not in {
                "sentientos.ordinary_chat_independent_transfer_plan_draft:v2",
                "sentientos.ordinary_chat_independent_transfer_plan_draft:v3"}
            or plan.get("status") != "cpu_design_only_not_frozen"
            or plan.get("support_evidence_status")
                not in {"synthetic_fixture_only_not_score_bound",
                    "source_claims_supplied_not_authenticated"}
            or plan.get("inference_performed") is not False
            or plan.get("output_constraint") != OUTPUT_CONSTRAINT
            or plan.get("output_constraint_sha256") != _output_constraint_digest()
            or len(captures) != plan.get("call_count")
            or (is_source_precommitted and (
                not isinstance(source_precommit, Mapping)
                or not isinstance(source_precommit.get("receipt_digest"), str)
                or plan.get("source_precommit_verified_before_target_generation")
                    is not True))):
        raise ValueError("draft plan or prompt capture count is invalid")
    validate_prior_exposure_inventory(dict(plan), require_supplied=False)

    expected_order = [(
        row["task_id"], row["session"], row["arm"])
        for row in plan["trial_order"]]
    if any(not isinstance(row, Mapping) for row in captures):
        raise ValueError("prompt capture row is invalid")
    actual_order = [(row.get("task_id"), row.get("session"), row.get("arm"))
        for row in captures]
    if actual_order != expected_order:
        raise ValueError("prompt capture order differs from the randomized plan")

    tasks = {row["task_id"]: row for row in plan["tasks"]}
    source_claims = plan.get("support_evidence_status") == (
        "source_claims_supplied_not_authenticated")
    bound_record_ids: set[str] = set()
    bound_run_ids: set[str] = set()
    source_model_identity_digests: set[str] = set()
    source_model_content_digests: set[str] = set()
    digest_fields = ("record_digest", "receipt_digest", "source_run_digest",
        "source_score_digest", "source_cycle_preregistration_digest",
        "source_cycle_terminal_digest", "source_history_manifest_digest",
        "source_active_model_identity_digest", "source_model_content_sha256",
        "source_manifest_sha256", "source_legacy_model_content_sha256",
        "model_artifact_identity_bridge_audit_sha256",
        "source_semantic_artifact_identity",
        "source_configuration_digest")
    for task_id, task in tasks.items():
        binding = task.get("support_record_binding")
        if source_claims:
            if (not isinstance(binding, Mapping)
                    or not isinstance(binding.get("record_id"), str)
                    or not binding["record_id"]
                    or binding["record_id"] in bound_record_ids
                    or not isinstance(binding.get("source_run_id"), str)
                    or not binding["source_run_id"]
                    or binding["source_run_id"] in bound_run_ids
                    or binding.get("task_family_id")
                        not in FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS
                    or FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS.get(
                        binding.get("task_family_id")) != (2, 1)
                    or not isinstance(binding.get("source_cycle_id"), str)
                    or not binding["source_cycle_id"]
                    or any(not isinstance(binding.get(name), str)
                        or _HEX_DIGEST.fullmatch(binding[name]) is None
                        for name in digest_fields)
                    or binding.get("source_model_content_sha256")
                        != "sha256:" + MODEL_CONTENT_SHA256
                    or binding.get("source_manifest_sha256")
                        != "sha256:" + MODEL_MANIFEST_SHA256
                    or binding.get("source_semantic_artifact_identity")
                        != "sha256:" + MODEL_MANIFEST_SHA256
                    or binding.get("source_legacy_model_content_sha256")
                        != "sha256:" + MODEL_MANIFEST_SHA256
                    or binding.get("source_legacy_artifact_size_bytes")
                        != LEGACY_MANIFEST_SIZE_BYTES
                    or binding.get("source_model_artifact_size_bytes")
                        != MODEL_ARTIFACT_SIZE_BYTES
                    or binding.get("model_artifact_identity_bridge_audit_sha256")
                        != "sha256:" + MODEL_ARTIFACT_BRIDGE_AUDIT_SHA256
                    or binding.get("source_model_identity_normalization")
                        != LEGACY_IDENTITY_NORMALIZATION):
                raise ValueError("source record claims are absent or duplicated")
            bound_record_ids.add(binding["record_id"])
            bound_run_ids.add(binding["source_run_id"])
            source_model_identity_digests.add(
                binding["source_active_model_identity_digest"])
            source_model_content_digests.add(binding["source_model_content_sha256"])
        elif binding is not None:
            raise ValueError("synthetic fixture unexpectedly carries source record claims")
        examples = task.get("support_examples")
        source_family = (binding.get("task_family_id")
            if isinstance(binding, Mapping) else task.get("task_family_id"))
        if source_claims:
            source_range = FIXED_OBJECTIVE_TASK_FAMILY_PROBE_RANGES[
                source_family][0]
            source_inputs = [row.get("probe_input") for row in examples
                if isinstance(row, Mapping)] if isinstance(examples, list) else []
            if (len(source_inputs) != len(examples)
                    or any(type(value) is not int for value in source_inputs)
                    or len(set(source_inputs)) != len(source_inputs)
                    or any(not source_range[0] <= value <= source_range[1]
                        for value in source_inputs)):
                raise ValueError("source examples fall outside their registered acquisition range")
        correct_examples = ([row for row in examples
            if isinstance(row, Mapping)
            and row.get("evaluator_correct") is True
            and row.get("abstained") is False]
            if isinstance(examples, list) else [])
        candidate = derive_ordinary_chat_integer_affine_hypothesis_from_correct_rows(
            source_family, examples)
        sham = derive_ordinary_chat_integer_affine_negative_control(
            source_family, correct_examples)
        if (candidate is None or sham is None
                or candidate != task.get("candidate_hypothesis")
                or sham != task.get("sham_hypothesis")
                or task.get("score_bound_evidence_digest")
                    != _score_bound_evidence_digest(binding, source_family,
                        task.get("support_examples"))):
            raise ValueError("plan hypotheses do not reproduce from its support rows")
    if source_claims and len(source_model_content_digests) != 1:
        raise ValueError("source claims do not share one model content digest")
    first = captures[0]
    identity = first.get("active_model_identity")
    generation = first.get("generation_config")
    context_window = first.get("context_window_tokens")
    context_limit = first.get("prompt_char_limit")
    if (not isinstance(identity, Mapping) or not identity
            or not isinstance(generation, Mapping) or not generation
            or type(context_window) is not int or context_window <= 0
            or type(context_limit) is not int or context_limit <= 0):
        raise ValueError("model-bound generation and context identity are required")
    model_identity_digest = _canonical_digest(dict(identity))
    target_identity_digest = "sha256:" + digest_payload(dict(identity))
    target_model_content = identity.get("model_content_sha256")
    if (source_claims and (not isinstance(target_model_content, str)
            or len(target_model_content) != 64
            or any(character not in "0123456789abcdef"
                for character in target_model_content)
            or source_model_content_digests != {"sha256:" + target_model_content})):
        raise ValueError("source and target model content digests differ")
    generation_digest = _canonical_digest(dict(generation))
    capture_rows = []
    by_block: dict[tuple[str, str], dict[str, Mapping[str, Any]]] = {}
    for row in captures:
        task_id, session, arm = actual_order[len(capture_rows)]
        task = tasks.get(task_id)
        expected_inputs = [value for tier in TIERS
            for value in task["probe_inputs"][session][tier]] if task else None
        prompt_digest = row.get("prompt_sha256")
        invocation_digest = row.get("invocation_prompt_digest")
        skeleton_digest = row.get("matched_prompt_skeleton_sha256")
        char_count = row.get("prompt_char_count")
        selected_ids = row.get("selected_record_ids")
        evidence_digest = row.get("score_bound_evidence_digest")
        history_digest = row.get("history_block_digest")
        if (task is None or row.get("probe_inputs") != expected_inputs
                or row.get("active_model_identity") != identity
                or row.get("generation_config") != generation
                or row.get("context_window_tokens") != context_window
                or row.get("output_constraint_sha256")
                    != plan.get("output_constraint_sha256")
                or row.get("prompt_char_limit") != context_limit
                or type(char_count) is not int or not 0 <= char_count <= context_limit
                or not isinstance(prompt_digest, str)
                or _HEX_DIGEST.fullmatch(prompt_digest) is None
                or not isinstance(invocation_digest, str)
                or _HEX_DIGEST.fullmatch(invocation_digest) is None
                or not isinstance(skeleton_digest, str)
                or _HEX_DIGEST.fullmatch(skeleton_digest) is None
                or not isinstance(selected_ids, list)
                or any(not isinstance(value, str) or not value for value in selected_ids)
                or len(set(selected_ids)) != len(selected_ids)):
            raise ValueError("prompt capture is malformed or model settings changed")
        if (arm == "empty_history" and (selected_ids or evidence_digest is not None
                or history_digest is not None
                or row.get("affine_hypothesis") is not None
                or row.get("affine_hypothesis_label") is not None)):
            raise ValueError("empty-history prompt exposed developmental evidence")
        if arm != "empty_history" and (not selected_ids
                or len(selected_ids) != 1
                or not isinstance(evidence_digest, str)
                or _HEX_DIGEST.fullmatch(evidence_digest) is None
                or evidence_digest != task["score_bound_evidence_digest"]
                or not isinstance(history_digest, str)
                or _HEX_DIGEST.fullmatch(history_digest) is None):
            raise ValueError("history treatment lacks its exact selected score-bound evidence")
        source_binding = task.get("support_record_binding")
        if source_binding is not None and arm != "empty_history" and (
                selected_ids != [source_binding.get("record_id")]):
            raise ValueError("selected resident record differs from the source-record binding")
        if arm in {"derived_rule", "sham_rule"}:
            expected_hypothesis = task["candidate_hypothesis"] if arm == "derived_rule" \
                else task["sham_hypothesis"]
            if (row.get("affine_hypothesis") != expected_hypothesis
                    or row.get("affine_hypothesis_label") != "candidate"):
                raise ValueError("affine-hypothesis prompt differs from its bound treatment")
        if arm == "raw_history" and (row.get("affine_hypothesis") is not None
                or row.get("affine_hypothesis_label") is not None):
            raise ValueError("raw-history prompt contains an explicit rule treatment")
        by_block.setdefault((task_id, session), {})[arm] = row
        capture_rows.append({
            "task_id": task_id, "session": session, "arm": arm,
            "prompt_sha256": prompt_digest,
            "invocation_prompt_digest": invocation_digest,
            "matched_prompt_skeleton_sha256": skeleton_digest,
            "history_block_digest": history_digest,
            "selected_record_ids": list(selected_ids),
            "score_bound_evidence_digest": evidence_digest,
            "prompt_char_count": char_count,
            "output_constraint_sha256": row["output_constraint_sha256"],
        })

    for (task_id, session), arms in by_block.items():
        if set(arms) != set(ARMS):
            raise ValueError("a task/session block lacks a planned treatment")
        if len({arms[arm]["matched_prompt_skeleton_sha256"] for arm in ARMS}) != 1:
            raise ValueError("treatment prompts differ outside history content")
        history_arms = ARMS[:-1]
        selected_sets = {tuple(arms[arm]["selected_record_ids"])
            for arm in history_arms}
        evidence_digests = {arms[arm]["score_bound_evidence_digest"]
            for arm in history_arms}
        if len(selected_sets) != 1 or len(evidence_digests) != 1:
            raise ValueError("history arms do not share the same score-bound evidence")

    independent_record_ids = []
    independent_evidence_digests = []
    for task_id in tasks:
        immediate = by_block[(task_id, "immediate")]
        later = by_block[(task_id, "later")]
        independent_record_ids.extend(immediate["raw_history"]["selected_record_ids"])
        independent_evidence_digests.append(
            immediate["raw_history"]["score_bound_evidence_digest"])
        for arm in ARMS[:-1]:
            if immediate[arm]["selected_record_ids"] != later[arm]["selected_record_ids"]:
                raise ValueError("later session did not retrieve the same admitted history")
            if (immediate[arm]["score_bound_evidence_digest"]
                    != later[arm]["score_bound_evidence_digest"]):
                raise ValueError("later session changed the score-bound support evidence")
    if (len(set(independent_record_ids)) != len(independent_record_ids)
            or len(set(independent_evidence_digests)) != len(independent_evidence_digests)):
        raise ValueError("independent task instances share history records or support evidence")

    result = {
        "schema": "sentientos.ordinary_chat_independent_transfer_preflight:v1",
        "status": "matched_capture_fixture_no_inference",
        "capture_attestation": "caller_supplied_not_owner_authenticated",
        "model_identity_attestation": "caller_supplied_not_runtime_authenticated",
        "support_evidence_eligibility": (
            "synthetic_fixture_only" if plan.get("support_evidence_status")
                == "synthetic_fixture_only_not_score_bound" else
            "source_claims_bound_but_not_authenticated"),
        "plan_digest": _canonical_digest(dict(plan)),
        "model_identity_digest": model_identity_digest,
        "source_model_identity_digests": (
            sorted(source_model_identity_digests) if source_claims else []),
        "source_model_content_sha256": (
            next(iter(source_model_content_digests)) if source_claims else None),
        "target_model_identity_digest": target_identity_digest,
        "source_target_model_content_digest_match": source_claims,
        "generation_config_digest": generation_digest,
        "context_window_tokens": context_window,
        "prompt_char_limit": context_limit,
        "capture_count": len(capture_rows),
        "all_calls_share_model_and_generation": True,
        "all_treatments_share_matched_prompt_skeletons": True,
        "history_arms_share_score_bound_evidence": True,
        "later_session_retrieval_reproduced": True,
        "inference_performed": False,
        "learning_established": False,
        "captures": capture_rows,
    }
    if is_source_precommitted:
        result["source_precommit_digest"] = source_precommit["receipt_digest"]
    return result


def _output_constraint_digest() -> str:
    return hashlib.sha256(OUTPUT_CONSTRAINT.encode("utf-8")).hexdigest()
