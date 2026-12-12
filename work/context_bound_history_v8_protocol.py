"""Frozen execution values for the owner-verified history v8 cohort."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from work.v7_context_bound_history_pair_protocol import (
    CONTEXT_TOKENS,
    GPU_LAYERS,
    MAX_INPUT_CHARS,
    MAX_NEW_TOKENS,
    MAX_OUTPUT_CHARS,
    MODEL_BLOB_DIGEST,
    MODEL_MANIFEST_DIGEST,
    MODEL_TAG,
    TEMPLATE_DIGEST,
    TIMEOUT_SECONDS,
    digest,
)
from work.context_bound_history_v8_scoring import (
    ARMS,
    output_schema_for,
    output_schema_digest_for,
)
from work.freeze_context_bound_history_v8_precommit import (
    PRIOR_EXPOSED_TARGET_PROBE_RANGES,
    TARGET_INPUT_RANGE,
    _analysis_plan,
)


SCHEMA = "sentientos.context_bound_history_v8_execution_plan:v3"
FIT_SCHEMA = "sentientos.context_bound_history_v8_prompt_fit:v1"
PROMPT_PAIR_SCHEMA = "sentientos.context_bound_history_v8_prompt_pair_roster:v1"
PRECOMMIT_SCHEMA = "sentientos.context_bound_history_v8_precommit:v3"
PRECOMMIT_STATUS = (
    "v8_response_v3_source_archived_precommitted_before_generation")
RECURRING_COUNT = 64
SESSION_CALL_LIMIT = 32
CONTROL_CONDITIONS = frozenset({"changed", "unseen", "foreign_recurring"})
GENERATION = {
    "context_tokens": CONTEXT_TOKENS,
    "max_new_tokens": MAX_NEW_TOKENS,
    "temperature": 0.6,
    "top_p": 0.9,
    "repetition_penalty": 1.1,
    "seed": 42,
    "gpu_layers": GPU_LAYERS,
}
INVOCATION_BUDGET = {
    "max_input_chars": MAX_INPUT_CHARS,
    "max_output_chars": MAX_OUTPUT_CHARS,
    "max_new_tokens": MAX_NEW_TOKENS,
    "timeout_seconds": TIMEOUT_SECONDS,
    "max_calls_per_correlation": 1,
}
def call_roster(*, precommit_digest: str,
        pairs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    selected = [row for row in pairs
        if row.get("context_condition") == "recurring"]
    if (len(selected) != RECURRING_COUNT
            or any(row.get("history_selected") is not True
                for row in selected)
            or len({row.get("task_digest") for row in selected})
                != RECURRING_COUNT):
        raise ValueError("v8_protocol_recurring_pair_roster_invalid")
    selected.sort(key=lambda row: hashlib.sha256((
        "sentientos-v8-task-order|" + precommit_digest + "|"
        + row["task_digest"]).encode("utf-8")).digest())
    calls: list[dict[str, Any]] = []
    for task_index, row in enumerate(selected, 1):
        task_digest = row["task_digest"]
        arms = sorted(ARMS, key=lambda arm: hashlib.sha256((
            "sentientos-v8-arm-order|" + precommit_digest + "|"
            + task_digest + "|" + arm).encode("utf-8")).digest())
        for pair_sequence, arm in enumerate(arms, 1):
            calls.append({
                "sequence": len(calls) + 1,
                "task_index": task_index,
                "task_digest": task_digest,
                "arm": arm,
                "pair_sequence": pair_sequence,
                "prompt_sha256": row[
                    "current_only_prompt_sha256" if arm == "current_only"
                    else "history_enabled_prompt_sha256"],
                "prompt_pair_digest": row["prompt_pair_digest"],
                "pair_verification_sha256": row[
                    "pair_verification_sha256"],
            })
    if len(calls) != 128 or len(calls) % SESSION_CALL_LIMIT:
        raise ValueError("v8_protocol_session_shard_roster_invalid")
    for index, call in enumerate(calls):
        call["session_shard_index"] = index // SESSION_CALL_LIMIT
        call["session_sequence"] = index % SESSION_CALL_LIMIT + 1
    return calls


def freeze_plan(*, precommit: dict[str, Any],
        prompt_pair_manifest: dict[str, Any], fit_receipt: dict[str, Any]
        ) -> dict[str, Any]:
    from work.freeze_context_bound_history_v8_precommit import (
        _implementation_hashes,
    )
    from work.context_bound_history_v8_source_bundle import (
        verify_source_bundle_file,
    )
    current_precommit_implementation = _implementation_hashes(
        Path(__file__).resolve().parents[1])
    precommit_body = {key: value for key, value in precommit.items()
        if key != "precommit_digest"}
    pair_body = {key: value for key, value in prompt_pair_manifest.items()
        if key != "prompt_pair_manifest_digest"}
    fit_body = {key: value for key, value in fit_receipt.items()
        if key != "fit_receipt_digest"}
    if (precommit.get("schema_version") != PRECOMMIT_SCHEMA
            or precommit.get("status")
                != PRECOMMIT_STATUS
            or precommit.get("precommit_digest") != digest(precommit_body)
            or precommit.get("implementation_sha256")
                != current_precommit_implementation
            or prompt_pair_manifest.get("schema_version")
                != PROMPT_PAIR_SCHEMA
            or prompt_pair_manifest.get("prompt_pair_manifest_digest")
                != digest(pair_body)
            or prompt_pair_manifest.get("precommit_digest")
                != precommit.get("precommit_digest")
            or prompt_pair_manifest.get("status")
                != "all_v8_target_pairs_owner_reverified_and_rendered"
            or prompt_pair_manifest.get("target_task_count") != 67
            or prompt_pair_manifest.get("condition_counts") != {
                "recurring": 64, "changed": 1, "unseen": 1,
                "foreign_recurring": 1}
            or prompt_pair_manifest.get("history_selected_count") != 64
            or prompt_pair_manifest.get("withheld_prompt_pairs_byte_identical")
                is not True
            or prompt_pair_manifest.get("selected_prompt_pairs_differ")
                is not True
            or prompt_pair_manifest.get("target_scoring_keys_read") is not False
            or prompt_pair_manifest.get("target_outputs_read") is not False
            or prompt_pair_manifest.get("model_inference_performed") is not False):
        raise ValueError("v8_protocol_prompt_pair_manifest_invalid")
    if (fit_receipt.get("schema_version") != FIT_SCHEMA
            or fit_receipt.get("fit_receipt_digest") != digest(fit_body)
            or fit_receipt.get("status")
                != "all_target_rendered_prompts_fit_context_and_reserve"
            or fit_receipt.get("precommit_digest")
                != precommit.get("precommit_digest")
            or fit_receipt.get("prompt_pair_manifest_digest")
                != prompt_pair_manifest.get("prompt_pair_manifest_digest")
            or fit_receipt.get("model_tag") != MODEL_TAG
            or fit_receipt.get("model_manifest_digest")
                != MODEL_MANIFEST_DIGEST
            or fit_receipt.get("model_blob_digest") != MODEL_BLOB_DIGEST
            or fit_receipt.get("template_digest") != TEMPLATE_DIGEST
            or fit_receipt.get("context_tokens") != CONTEXT_TOKENS
            or fit_receipt.get("generation_settings_proposed_not_executed")
                != GENERATION
            or fit_receipt.get("generation_reserve_tokens")
                != MAX_NEW_TOKENS
            or fit_receipt.get("tokenizer_gpu_used") is not False
            or not isinstance(fit_receipt.get("tokenizer_identity"), dict)
            or fit_receipt["tokenizer_identity"].get("gpu_layers") != 0
            or fit_receipt["tokenizer_identity"].get("cpu_threads") != 1
            or fit_receipt["tokenizer_identity"].get("model_blob_sha256")
                != MODEL_BLOB_DIGEST.removeprefix("sha256:")
            or fit_receipt["tokenizer_identity"].get("model_manifest_sha256")
                != MODEL_MANIFEST_DIGEST.removeprefix("sha256:")
            or fit_receipt["tokenizer_identity"].get("template_digest")
                != TEMPLATE_DIGEST
            or fit_receipt.get("tokenizer_identity_sha256")
                != "sha256:" + hashlib.sha256(json.dumps(
                    fit_receipt["tokenizer_identity"], sort_keys=True,
                    separators=(",", ":")).encode("utf-8")).hexdigest()
            or fit_receipt.get("scoring_keys_read") is not False
            or fit_receipt.get("target_outputs_read") is not False
            or fit_receipt.get("model_inference_performed") is not False):
        raise ValueError("v8_protocol_prompt_fit_receipt_invalid")
    source_bundle = precommit.get("implementation_source_bundle")
    if not isinstance(source_bundle, dict):
        raise ValueError("v8_plan_source_bundle_missing")
    workspace = Path(str(precommit.get("workspace_path", ""))).resolve(
        strict=True)
    target_cohort = Path(str(precommit.get("target_cohort_path", ""))).resolve(
        strict=True)
    custody = (workspace / "sentientos-data"
        / "rootless-experimental").resolve(strict=True)
    verify_source_bundle_file(
        path=Path(str(source_bundle.get("archive_path", ""))),
        descriptor=source_bundle,
        expected_hashes=precommit["implementation_sha256"],
        custody_root=custody,
        expected_parent=target_cohort.parent)
    fit_pairs = fit_receipt.get("pairs")
    pairs = prompt_pair_manifest.get("pairs")
    if (not isinstance(pairs, list) or len(pairs) != 67
            or any(not isinstance(row, dict) for row in pairs)
            or not isinstance(fit_pairs, list)
            or len(fit_pairs) != 67):
        raise ValueError("v8_protocol_fit_pair_count_invalid")
    actual_counts = {condition: sum(row.get("context_condition") == condition
        for row in pairs) for condition in (
            "recurring", "changed", "unseen", "foreign_recurring")}
    if (actual_counts != {"recurring": 64, "changed": 1, "unseen": 1,
                "foreign_recurring": 1}
            or any(row.get("history_selected") is not
                (row.get("context_condition") == "recurring")
                for row in pairs)
            or any((row.get("current_only_prompt_sha256")
                    == row.get("history_enabled_prompt_sha256"))
                != (row.get("context_condition") != "recurring")
                for row in pairs)
            or len({row.get("source_context_binding_receipt_digest")
                for row in pairs}) != 1):
        raise ValueError("v8_protocol_pair_treatment_invalid")
    recurring = {row["task_digest"]: row for row in pairs
        if row.get("context_condition") == "recurring"}
    all_pairs = {row["task_digest"]: row for row in pairs}
    if len(recurring) != RECURRING_COUNT or len(all_pairs) != 67:
        raise ValueError("v8_protocol_fit_pair_count_invalid")
    fit_by_task: dict[str, dict[str, Any]] = {}
    for fit in fit_pairs:
        if not isinstance(fit, dict):
            raise ValueError("v8_protocol_fit_pair_invalid")
        task_digest = fit.get("task_digest")
        if task_digest in fit_by_task or task_digest not in all_pairs:
            raise ValueError("v8_protocol_fit_pair_binding_invalid")
        pair = all_pairs[task_digest]
        if (fit.get("prompt_sha256") != {
                "current_only": pair["current_only_prompt_sha256"],
                "history_enabled": pair["history_enabled_prompt_sha256"]}
                or fit.get("fits_context_and_reserve") is not True
                or not isinstance(fit.get("token_count"), dict)
                or set(fit["token_count"]) != set(ARMS)
                or any(type(value) is not int or value < 0
                    or value + MAX_NEW_TOKENS > CONTEXT_TOKENS
                    for value in fit["token_count"].values())):
            raise ValueError("v8_protocol_fit_pair_binding_invalid")
        fit_by_task[task_digest] = fit
    if set(fit_by_task) != set(all_pairs):
        raise ValueError("v8_protocol_fit_task_roster_invalid")

    target_generation = precommit.get("target_generation")
    analysis_plan = precommit.get("analysis_plan")
    response_contract_version = (target_generation.get(
        "response_contract_version") if isinstance(target_generation, dict)
        else None)
    if (response_contract_version != 3
            or precommit.get("target_generation", {}).get(
                "response_schema_digest")
                != output_schema_digest_for(response_contract_version)):
        raise ValueError("v8_protocol_response_contract_version_invalid")
    successor_binding = precommit.get("successor_binding")
    is_disjoint_successor = (isinstance(successor_binding, dict)
        and isinstance(target_generation, dict))
    if is_disjoint_successor:
        target_range = target_generation.get("probe_input_range_exclusive")
        prior_ranges = target_generation.get(
            "prior_exposed_target_probe_ranges_exclusive")
        hash_fields = (
            "successor_precommit_digest", "score_receipt_file_sha256")
        source_fields = (
            "successor_precommit_file_sha256",
            "target_sampler_source_sha256")
        if (any(not isinstance(successor_binding.get(field), str)
                or not re.fullmatch(r"sha256:[0-9a-f]{64}",
                    successor_binding[field]) for field in hash_fields)
                or any(not isinstance(successor_binding.get(field), str)
                    or not re.fullmatch(r"[0-9a-f]{64}",
                        successor_binding[field]) for field in source_fields)
                or not isinstance(target_range, list)
                or len(target_range) != 2
                or any(type(value) is not int for value in target_range)
                or target_range[0] >= target_range[1]
                or not isinstance(prior_ranges, list)
                or any(not isinstance(bounds, list) or len(bounds) != 2
                    or any(type(value) is not int for value in bounds)
                    or bounds[0] >= bounds[1] for bounds in prior_ranges)
                or target_generation.get("probe_sampling") != (
                    "simple_random_sample_without_replacement_across_all_67_"
                    "task_blocks; each_block_contains_12_unique_probes_after_"
                    "source_and_prior_range_exclusions")
                or target_generation.get(
                    "all_target_task_probe_sets_disjoint") is not True):
            raise ValueError("v8_protocol_successor_binding_invalid")
    if (not isinstance(target_generation, dict)
            or target_generation.get("profile")
                != "single_owner_verified_memory_64_independent_task_blocks"
            or (not is_disjoint_successor and
                target_generation.get("probe_input_range_exclusive")
                    != TARGET_INPUT_RANGE)
            or target_generation.get("runtime_version") != "0.40.21"
            or (not is_disjoint_successor and
                target_generation.get("probe_sampling") != (
                    "independent_uniform_blocks_with_replacement_across_tasks_"
                    "and_without_replacement_within_task_after_source_and_prior_"
                    "range_exclusions"))
            or (not is_disjoint_successor and
                target_generation.get(
                    "prior_exposed_target_probe_ranges_exclusive")
                    != PRIOR_EXPOSED_TARGET_PROBE_RANGES)
            or analysis_plan != _analysis_plan()):
        raise ValueError("v8_protocol_target_generation_invalid")
    calls = call_roster(precommit_digest=precommit["precommit_digest"],
        pairs=pairs)
    body = {
        "schema_version": SCHEMA,
        "status": "v8_response_v3_128_call_roster_four_sessions_frozen_before_inference",
        "precommit_digest": precommit["precommit_digest"],
        "prompt_pair_manifest_digest": prompt_pair_manifest[
            "prompt_pair_manifest_digest"],
        "fit_receipt_digest": fit_receipt["fit_receipt_digest"],
        "source_context_binding_receipt_digest":
            prompt_pair_manifest["source_context_binding_receipt_digest"],
        "model": {
            "tag": MODEL_TAG,
            "manifest_digest": MODEL_MANIFEST_DIGEST,
            "blob_digest": MODEL_BLOB_DIGEST,
            "template_digest": TEMPLATE_DIGEST,
        },
        "generation": GENERATION,
        "invocation_budget": INVOCATION_BUDGET,
        "response_contract_version": response_contract_version,
        "output_schema": output_schema_for(response_contract_version),
        "output_schema_digest": output_schema_digest_for(
            response_contract_version),
        "runtime_version": precommit["target_generation"][
            "runtime_version"],
        "target_generation": target_generation,
        "analysis_plan": analysis_plan,
        "call_count": len(calls),
        "session_shard_count": len(calls) // SESSION_CALL_LIMIT,
        "session_call_limit": SESSION_CALL_LIMIT,
        "session_sharding": "four_contiguous_32_call_sessions_no_retry",
        "call_roster": calls,
        "task_count": RECURRING_COUNT,
        "task_analysis_unit": "paired_target_task",
        "primary_test": "one_sided_exact_sign_test",
        "alpha": 0.025,
        "task_order_and_arm_order": (
            "deterministic_precommit_digest_hash_order_independent_of_outputs"),
        "retry_count": 0,
        "failure_policy": "stop_after_first_failed_or_invalid_receipt_no_retry",
        "control_tasks_inferred": False,
        "target_scoring_keys_read": False,
        "target_outputs_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
        "implementation_sha256": precommit["implementation_sha256"],
    }
    return {**body, "execution_plan_digest": digest(body)}
