"""Score v8 after validating four bound 32-call session-shard receipts."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
from typing import Any

from work.context_bound_history_v8_protocol import (
    MODEL_BLOB_DIGEST,
    MODEL_MANIFEST_DIGEST,
    SESSION_CALL_LIMIT,
    TEMPLATE_DIGEST,
    digest,
    freeze_plan,
)
from work.context_bound_history_v8_scoring import (
    ARMS,
    parse_response_for,
    score_responses,
    score_responses_v3,
    summarize_task_results,
)
from work.freeze_context_bound_history_v8_precommit import (
    _object,
    _private_read,
)


def _model_authority_id(model_identity: dict[str, Any]) -> str | None:
    """Rebuild the opaque authority ID from the bound artifact identity."""
    engine = model_identity.get("engine")
    semantic_artifact = model_identity.get("semantic_artifact_identity")
    configuration_digest = model_identity.get("configuration_digest")
    if (not isinstance(engine, str) or not engine
            or not isinstance(semantic_artifact, str) or not semantic_artifact
            or not isinstance(configuration_digest, str)
            or not configuration_digest):
        return None
    from sentientos.local_model_authority import digest_payload
    record_seed = {
        "engine": engine,
        "semantic_artifact_identity": semantic_artifact,
        "configuration_digest": configuration_digest,
        "sidecar_metadata_digest": model_identity.get(
            "sidecar_metadata_digest"),
    }
    return "lma-" + digest_payload(record_seed)[:24]


def _paired_tasks_per_shard() -> int:
    if not ARMS or SESSION_CALL_LIMIT % len(ARMS):
        raise ValueError("v8_score_shard_not_divisible_into_task_pairs")
    return SESSION_CALL_LIMIT // len(ARMS)


def _history_selected_from_pair(pair_row: Any) -> bool:
    return (isinstance(pair_row, dict)
        and pair_row.get("history_selected") is True)


def _private_directory(path: Path) -> Path:
    absolute = Path(os.path.abspath(path))
    if any(parent.is_symlink() for parent in (absolute, *absolute.parents)):
        raise ValueError("v8_score_directory_symlink")
    resolved = absolute.resolve(strict=True)
    if (not resolved.is_dir()
            or stat.S_IMODE(resolved.stat().st_mode) & 0o077):
        raise ValueError("v8_score_directory_not_private")
    return resolved


def _load(path: Path, *, maximum: int = 32_000_000
        ) -> tuple[dict[str, Any], bytes]:
    raw = _private_read(path, maximum=maximum)
    return _object(raw, "v8_score_json_invalid"), raw


def _write_new(path: Path, value: dict[str, Any]) -> bytes:
    if any(parent.is_symlink() for parent in (path, *path.parents)):
        raise ValueError("v8_score_output_symlink")
    _private_directory(path.parent)
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    parent_fd = os.open(path.parent, os.O_RDONLY
        | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    try:
        os.fsync(parent_fd)
    finally:
        os.close(parent_fd)
    return raw


def _execution_receipt_body(receipt: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in receipt.items()
        if key != "execution_receipt_digest"}


def _validate_model_receipt(*, call_record: dict[str, Any],
        planned: dict[str, Any], plan: dict[str, Any],
        model_identity: dict[str, Any],
        expected_session_binding: dict[str, Any],
        persisted_root: Path, expected_prompt_digest: str,
        expected_prompt_size: int) -> str:
    if (call_record.get("schema_version")
            != "sentientos.context_bound_history_v8_call_record:v1"
            or call_record.get("planned_call") != planned
            or call_record.get("sequence") != planned.get("sequence")
            or call_record.get("execution_plan_digest")
                != plan["execution_plan_digest"]
            or call_record.get("scoring_keys_read") is not False
            or call_record.get("target_outputs_read") is not False
            or call_record.get("candidate_authority") is not False
            or call_record.get("resident_integration") is not False
            or call_record.get("response_contract_valid") is not True):
        raise ValueError("v8_score_call_record_binding_invalid")
    invocation = call_record.get("invocation_receipt")
    if not isinstance(invocation, dict):
        raise ValueError("v8_score_invocation_receipt_missing")
    receipt_id = call_record.get("receipt_id")
    if (not isinstance(receipt_id, str) or not receipt_id.startswith("lmrec-")
            or Path(receipt_id).name != receipt_id or len(receipt_id) > 180
            or invocation.get("receipt_id") != receipt_id
            or invocation.get("receipt_digest")
                != call_record.get("receipt_digest")):
        raise ValueError("v8_score_persisted_receipt_identity_invalid")
    persisted, _raw = _load(persisted_root / (receipt_id + ".json"))
    if persisted != invocation:
        raise ValueError("v8_score_persisted_receipt_mismatch")
    from sentientos.governed_local_model_invocation import validate_receipt
    valid, reasons = validate_receipt(invocation)
    if (not valid or invocation.get("status") != "admitted_completed"
            or invocation.get("output_truncated") is not False
            or invocation.get("fallback_occurred") is not False
            or not isinstance(invocation.get("effects"), dict)
            or invocation["effects"].get("local_model_inference") is not True):
        raise ValueError("v8_score_governed_receipt_invalid:" + ",".join(reasons))
    request = invocation.get("request")
    linkage = request.get("linkage") if isinstance(request, dict) else None
    budget = request.get("budget") if isinstance(request, dict) else None
    actual_generation = invocation.get("generation_config", {}).get(
        "actual_generation_parameters") if isinstance(
            invocation.get("generation_config"), dict) else None
    from sentientos.local_model_authority import (
        ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES,
    )
    expected_purpose = ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES[0]
    if (not isinstance(request, dict) or not isinstance(linkage, dict)
            or invocation.get("purpose")
                != expected_purpose
            or request.get("purpose") != expected_purpose
            or request.get("caller")
                != "sentientos_v8_context_bound_history"
            or request.get("lifecycle_phase")
                != "experimental_target_evaluation"
            or request.get("expected_output_format") != "json"
            or linkage.get("sequence") != planned["sequence"]
            or linkage.get("session_shard_index")
                != planned.get("session_shard_index")
            or linkage.get("session_sequence")
                != planned.get("session_sequence")
            or linkage.get("rootless_experimental_session")
                != expected_session_binding
            or linkage.get("experiment_run_id")
                != expected_session_binding.get("run_id")
            or linkage.get("arm") != planned["arm"]
            or linkage.get("prompt_digest") != planned["prompt_sha256"]
            or linkage.get("target_task_digest") != planned["task_digest"]
            or linkage.get("execution_plan_digest")
                != plan["execution_plan_digest"]
            or linkage.get("answer_keys_included") is not False
            or linkage.get("candidate_authority") is not False
            or linkage.get("resident_integration") is not False
            or request.get("upstream_evidence") != {
                "execution_plan_digest": plan["execution_plan_digest"],
                "prompt_pair_digest": planned["prompt_pair_digest"],
                "target_task_digest": planned["task_digest"],
            }
            or request.get("prompt_digest") != expected_prompt_digest
            or request.get("prompt_size") != expected_prompt_size
            or request.get("active_model_identity") != model_identity
            or request.get("model_id") != _model_authority_id(model_identity)
            or request.get("model_artifact_digest")
                != MODEL_BLOB_DIGEST.removeprefix("sha256:")
            or request.get("structured_output_schema")
                != plan.get("output_schema")
            or budget != plan.get("invocation_budget")
            or not isinstance(actual_generation, dict)
            or actual_generation.get("max_new_tokens")
                != plan["generation"]["max_new_tokens"]):
        raise ValueError("v8_score_invocation_linkage_invalid")
    output = invocation.get("output_text")
    if not isinstance(output, str) or not output.strip():
        raise ValueError("v8_score_model_output_missing")
    parse_response_for(output, plan["response_contract_version"])
    return output


def _validate_execution(*, execution_receipt: dict[str, Any],
        execution_root: Path, plan: dict[str, Any],
        prompt_identity: dict[tuple[str, str], tuple[str, int]]
        ) -> tuple[dict[str, dict[str, str]], list[dict[str, Any]]]:
    body = _execution_receipt_body(execution_receipt)
    if (execution_receipt.get("execution_receipt_digest")
                != _semantic_digest(body)
            or execution_receipt.get("schema_version")
                != "sentientos.context_bound_history_v8_execution_receipt:v1"
            or execution_receipt.get("status")
                != "all_32_session_shard_calls_completed_no_retry"
            or execution_receipt.get("execution_plan_digest")
                != plan["execution_plan_digest"]
            or execution_receipt.get("planned_call_count") != SESSION_CALL_LIMIT
            or execution_receipt.get("attempted_call_count") != SESSION_CALL_LIMIT
            or execution_receipt.get("completed_call_count") != SESSION_CALL_LIMIT
            or execution_receipt.get("control_tasks_inferred") is not False
            or execution_receipt.get("scoring_keys_read") is not False
            or execution_receipt.get("target_outputs_read") is not False
            or execution_receipt.get("model_inference_performed") is not True
            or execution_receipt.get("candidate_authority") is not False
            or execution_receipt.get("resident_integration") is not False):
        raise ValueError("v8_score_execution_receipt_invalid")
    model_identity = execution_receipt.get("model_identity")
    shard_index = execution_receipt.get("session_shard_index")
    if type(shard_index) is not int or not 0 <= shard_index < 4:
        raise ValueError("v8_score_session_shard_index_invalid")
    if (not isinstance(model_identity, dict)
            or model_identity.get("engine") != "ollama"
            or model_identity.get("model_content_sha256")
                != MODEL_BLOB_DIGEST.removeprefix("sha256:")
            or model_identity.get("semantic_artifact_identity")
                != MODEL_MANIFEST_DIGEST
            or model_identity.get("fallback") is not False):
        raise ValueError("v8_score_model_identity_invalid")
    preregistration, _ = _load(execution_root / "preregistration.json",
        maximum=2_000_000)
    prereg_body = {key: value for key, value in preregistration.items()
        if key != "preregistration_digest"}
    prereg_digest = preregistration.get("preregistration_digest")
    if (not isinstance(prereg_digest, str)
            or prereg_digest != _semantic_digest(prereg_body)
            or prereg_digest != execution_receipt.get(
                "run_preregistration_digest")
            or preregistration.get("run_id")
                != execution_receipt.get("run_id")
            or preregistration.get("session_id")
                != execution_receipt.get("session_id")
            or preregistration.get("status")
                != "frozen_32_call_session_shard_before_inference"
            or preregistration.get("execution_plan_digest")
                != plan.get("execution_plan_digest")
            or preregistration.get("precommit_digest")
                != plan.get("precommit_digest")
            or preregistration.get("prompt_pair_manifest_digest")
                != plan.get("prompt_pair_manifest_digest")
            or preregistration.get("fit_receipt_digest")
                != plan.get("fit_receipt_digest")
            or preregistration.get("runtime_version")
                != plan.get("runtime_version")
            or preregistration.get("output_schema_digest")
                != plan.get("output_schema_digest")
            or preregistration.get("call_count") != SESSION_CALL_LIMIT
            or preregistration.get("session_shard_index") != shard_index
            or preregistration.get("model_identity") != model_identity
            or preregistration.get("model_manifest_digest")
                != MODEL_MANIFEST_DIGEST.removeprefix("sha256:")
            or preregistration.get("template_digest") != TEMPLATE_DIGEST
            or preregistration.get("control_tasks_inferred") is not False
            or preregistration.get("target_scoring_keys_read") is not False
            or preregistration.get("target_outputs_read") is not False):
        raise ValueError("v8_score_preregistration_invalid")
    plan_copy, _ = _load(execution_root / "execution-plan-copy.json",
        maximum=8_000_000)
    if plan_copy != {**plan,
            "run_preregistration_digest": prereg_digest}:
        raise ValueError("v8_score_execution_plan_copy_invalid")
    session_prereg, _ = _load(
        execution_root / "session-preregistration.json",
        maximum=1_000_000)
    if (session_prereg.get("schema_version")
                != "sentientos.rootless_experimental_cognition_session_preregistration:v1"
            or session_prereg.get("run_id") != execution_receipt.get("run_id")
            or session_prereg.get("session_id")
                != execution_receipt.get("session_id")
            or session_prereg.get("model_identity") != model_identity
            or session_prereg.get("execution_plan_digest") != prereg_digest
            or session_prereg.get("planned_call_count") != SESSION_CALL_LIMIT
            or session_prereg.get("session_shard_index") != shard_index
            or session_prereg.get("answer_keys_read") is not False
            or session_prereg.get("candidate_authority") is not False
            or session_prereg.get("resident_integration") is not False):
        raise ValueError("v8_score_session_preregistration_invalid")
    binding, _ = _load(execution_root / "session-binding.json",
        maximum=1_000_000)
    runtime_bundle = binding.get("runtime_bundle")
    runtime_digest = binding.get("runtime_bundle_digest")
    from sentientos.local_model_authority import digest_payload
    if (not isinstance(runtime_bundle, dict)
            or runtime_bundle.get("backend") != "ollama-loopback"
            or runtime_bundle.get("model_manifest_digest")
                != MODEL_MANIFEST_DIGEST.removeprefix("sha256:")
            or binding.get("session_id")
                != execution_receipt.get("session_id")
            or binding.get("run_id") != execution_receipt.get("run_id")
            or binding.get("preregistration_digest") != prereg_digest
            or binding.get("active_model_identity_digest")
                != digest_payload({"identity": model_identity})
            or binding.get("runtime_bundle_digest") != preregistration.get(
                "runtime_bundle_digest")
            or runtime_digest != preregistration.get("runtime_bundle_digest")
            or runtime_digest != _semantic_digest(runtime_bundle)):
        raise ValueError("v8_score_session_binding_invalid")
    expected_session_binding = {key: value for key, value in binding.items()
        if key != "runtime_bundle"}
    persisted_root = _private_directory(Path(
        execution_receipt["persisted_receipt_directory"]))
    expected_persisted_root = _private_directory(
        execution_root / "inference-custody" / "receipts")
    if persisted_root != expected_persisted_root:
        raise ValueError("v8_score_persisted_receipts_outside_shard")
    call_rows = execution_receipt.get("calls")
    full_roster = plan.get("call_roster")
    roster = [row for row in full_roster
        if isinstance(row, dict)
        and row.get("session_shard_index") == shard_index]
    if (not isinstance(call_rows, list)
            or len(call_rows) != SESSION_CALL_LIMIT
            or len(roster) != SESSION_CALL_LIMIT
            or [row.get("session_sequence") for row in roster]
                != list(range(1, SESSION_CALL_LIMIT + 1))):
        raise ValueError("v8_score_call_roster_count_invalid")
    outputs: dict[str, dict[str, str]] = {}
    call_evidence: list[dict[str, Any]] = []
    for planned, row in zip(roster, call_rows, strict=True):
        if (not isinstance(row, dict)
                or row.get("sequence") != planned.get("sequence")
                or row.get("task_digest") != planned.get("task_digest")
                or row.get("arm") != planned.get("arm")
                or row.get("session_shard_index") != shard_index
                or row.get("session_sequence")
                    != planned.get("session_sequence")
                or row.get("status")
                    != "admitted_completed_valid_response"):
            raise ValueError("v8_score_execution_call_binding_invalid")
        filename = row.get("call_record_file")
        if (filename != f"call-{planned['sequence']:03d}.json"
                or Path(filename).name != filename):
            raise ValueError("v8_score_call_record_path_invalid")
        call_path = execution_root / filename
        call_raw = _private_read(call_path, maximum=16_000_000)
        if hashlib.sha256(call_raw).hexdigest() != row.get(
                "call_record_sha256"):
            raise ValueError("v8_score_call_record_changed")
        call_record = _object(call_raw, "v8_score_call_record_invalid")
        if (row.get("receipt_id") != call_record.get("receipt_id")
                or row.get("receipt_digest")
                    != call_record.get("receipt_digest")):
            raise ValueError("v8_score_execution_receipt_call_digest_mismatch")
        output = _validate_model_receipt(call_record=call_record,
            planned=planned, plan=plan, model_identity=model_identity,
            expected_session_binding=expected_session_binding,
            persisted_root=persisted_root,
            expected_prompt_digest=prompt_identity[(
                planned["task_digest"], planned["arm"])][0],
            expected_prompt_size=prompt_identity[(
                planned["task_digest"], planned["arm"])][1])
        outputs.setdefault(planned["task_digest"], {})[
            planned["arm"]] = output
        call_evidence.append({
            "sequence": planned["sequence"],
            "session_shard_index": shard_index,
            "session_sequence": planned["session_sequence"],
            "task_digest": planned["task_digest"],
            "arm": planned["arm"],
            "call_record_sha256": row["call_record_sha256"],
            "invocation_receipt_digest": row["receipt_digest"],
        })
    if (len(outputs) != _paired_tasks_per_shard()
            or any(set(row) != set(ARMS) for row in outputs.values())):
        raise ValueError("v8_score_outputs_incomplete")
    return outputs, call_evidence


def _semantic_digest(value: Any) -> str:
    from sentientos.local_runtime_provisioning import semantic_digest
    return semantic_digest(value)


def _verify_target_key_commitment(*, key: dict[str, Any],
        request: dict[str, Any], expected_task_digest: str) -> None:
    """Recompute the public task commitment from the private scoring key."""
    probes = key.get("probe_inputs")
    context_id = key.get("recurrence_context_id")
    context_status = key.get("recurrence_context_status")
    if (not isinstance(probes, list) or len(probes) != 12
            or any(type(value) is not int for value in probes)
            or not isinstance(context_id, str)
            or not isinstance(context_status, str)):
        raise ValueError("v8_score_target_key_commitment_invalid")
    try:
        from sentientos.developmental_model_replacement_experiment import (
            ObjectivePredictionTask,
        )
        from work.build_context_bound_history_response_pair import _v8_question
        task = ObjectivePredictionTask(
            multiplier=key.get("multiplier"), offset=key.get("offset"),
            probe_input=probes[0], additional_probe_inputs=tuple(probes[1:]),
            task_family_id="integer_affine_prediction",
            requires_task_family_history=False, family_contract_version=8,
            response_contract_version=(3 if key.get("schema_version")
                == "sentientos.affine_verified_guideline_key:v3" else 2),
            commitment_nonce=key.get(
                "commitment_nonce"), recurrence_context_id=context_id,
            recurrence_context_status=context_status)
        descriptor = task.public_descriptor()
        descriptor["question"] = _v8_question(probes=probes,
            context_id=context_id, context_status=context_status)
    except (TypeError, ValueError, KeyError) as exc:
        raise ValueError("v8_score_target_key_commitment_invalid") from exc
    if (descriptor.get("task_digest") != expected_task_digest
            or descriptor != request.get("task_descriptor")):
        raise ValueError("v8_score_target_key_commitment_mismatch")


def score(*, target_root: Path, precommit_path: Path, plan_path: Path,
        execution_roots: list[Path], execution_receipt_paths: list[Path],
        output_path: Path) -> dict[str, Any]:
    if os.name != "posix":
        raise ValueError("v8_score_requires_posix_custody")
    target_root = _private_directory(target_root)
    if len(execution_roots) != 4 or len(execution_receipt_paths) != 4:
        raise ValueError("v8_score_requires_all_four_session_shards")
    execution_roots = [_private_directory(path) for path in execution_roots]
    precommit, _ = _load(precommit_path, maximum=1_000_000)
    plan, _ = _load(plan_path, maximum=8_000_000)
    pair_manifest, _ = _load(target_root / "prompt-pair-manifest.json")
    fit_receipt, _ = _load(target_root / "prompt-fit-receipt.json")
    if freeze_plan(precommit=precommit,
            prompt_pair_manifest=pair_manifest, fit_receipt=fit_receipt) != plan:
        raise ValueError("v8_score_execution_plan_rebuild_mismatch")
    validated_shards: dict[int, tuple[dict[str, Any], str]] = {}
    shard_run_ids: set[str] = set()
    shard_session_ids: set[str] = set()
    for execution_root, execution_receipt_path in zip(
            execution_roots, execution_receipt_paths, strict=True):
        if execution_receipt_path.resolve(strict=True).parent != execution_root:
            raise ValueError("v8_score_execution_receipt_outside_run")
        execution_receipt, _ = _load(execution_receipt_path)
        shard_index = execution_receipt.get("session_shard_index")
        if type(shard_index) is not int or shard_index in validated_shards:
            raise ValueError("v8_score_session_shard_duplicate_or_invalid")
        run_id = execution_receipt.get("run_id")
        session_id = execution_receipt.get("session_id")
        if (not isinstance(run_id, str) or run_id in shard_run_ids
                or not isinstance(session_id, str)
                or session_id in shard_session_ids):
            raise ValueError("v8_score_session_shard_identity_reused")
        shard_run_ids.add(run_id)
        shard_session_ids.add(session_id)
        validated_shards[shard_index] = (execution_receipt,
            str(execution_root))
    if set(validated_shards) != set(range(4)):
        raise ValueError("v8_score_session_shard_roster_incomplete")

    pair_rows = pair_manifest.get("pairs")
    if not isinstance(pair_rows, list) or len(pair_rows) != 67:
        raise ValueError("v8_score_prompt_pair_roster_invalid")
    from work.context_bound_history_v8_owner_gate import verify_v8_pair_record
    from sentientos.local_model_authority import digest_payload
    prompt_identity: dict[tuple[str, str], tuple[str, int]] = {}
    pair_owner_bindings: dict[str, tuple[str, str]] = {}
    for pair in pair_rows:
        if not isinstance(pair, dict) or pair.get(
                "context_condition") != "recurring":
            continue
        pair_relative = Path(pair.get("pair_directory", ""))
        if (pair_relative.is_absolute() or ".." in pair_relative.parts
                or len(pair_relative.parts) != 2):
            raise ValueError("v8_score_prompt_pair_path_invalid")
        pair_dir = target_root / pair_relative
        verification, verification_raw = _load(
            pair_dir / "pair-verification.json", maximum=2_000_000)
        verified_pair = verify_v8_pair_record(verification)
        if (hashlib.sha256(verification_raw).hexdigest()
                != pair.get("pair_verification_sha256")
                or verified_pair.get("verification_digest")
                    != pair.get("verification_digest")
                or verified_pair.get("prompt_pair_digest")
                    != pair.get("prompt_pair_digest")
                or verification.get("target_owner_proof_digest")
                    != pair.get("target_owner_proof_digest")
                or verification.get("source_owner_proof_digest")
                    != pair.get("source_owner_proof_digest")
                or verification.get("retrieval_decision_digest")
                    != pair.get("retrieval_decision_digest")
                or verification.get("certificate", {}).get(
                    "target_task_digest") != pair.get("task_digest")
                or verified_pair.get("history_selected") is not True):
            raise ValueError("v8_score_pair_verification_changed")
        certificate = verification["certificate"]
        pair_owner_bindings[pair["task_digest"]] = (
            certificate["target_request_digest"],
            certificate["target_owner_receipt_digest"])
        for arm, name in (("current_only", "current-only.prompt"),
                ("history_enabled", "history-enabled.prompt")):
            raw_prompt = _private_read(pair_dir / name, maximum=100_000)
            raw_sha = "sha256:" + hashlib.sha256(raw_prompt).hexdigest()
            expected_sha = pair["current_only_prompt_sha256" if arm
                == "current_only" else "history_enabled_prompt_sha256"]
            if (raw_sha != expected_sha
                    or raw_sha != verification["pair"][
                        "prompt_digests"][arm]):
                raise ValueError("v8_score_frozen_prompt_changed")
            prompt_text = raw_prompt.decode("utf-8", "strict")
            prompt_identity[(pair["task_digest"], arm)] = (
                digest_payload({"prompt": prompt_text}),
                len(prompt_text.encode("utf-8")))
    if len(prompt_identity) != 128:
        raise ValueError("v8_score_prompt_identity_roster_invalid")

    # Validate every shard's bound session and all 128 persisted receipts
    # before a target scoring key is opened.
    outputs: dict[str, dict[str, str]] = {}
    call_evidence: list[dict[str, Any]] = []
    execution_receipt_digests: list[dict[str, Any]] = []
    cohort_model_identity: dict[str, Any] | None = None
    for shard_index in range(4):
        execution_receipt, root_text = validated_shards[shard_index]
        if cohort_model_identity is None:
            cohort_model_identity = execution_receipt.get("model_identity")
        elif execution_receipt.get("model_identity") != cohort_model_identity:
            raise ValueError("v8_score_session_shard_model_identity_changed")
        shard_outputs, shard_evidence = _validate_execution(
            execution_receipt=execution_receipt,
            execution_root=Path(root_text), plan=plan,
            prompt_identity=prompt_identity)
        if set(outputs) & set(shard_outputs):
            raise ValueError("v8_score_session_shard_task_overlap")
        outputs.update(shard_outputs)
        call_evidence.extend(shard_evidence)
        execution_receipt_digests.append({
            "session_shard_index": shard_index,
            "execution_receipt_digest": execution_receipt[
                "execution_receipt_digest"],
        })
    if len(call_evidence) != 128:
        raise ValueError("v8_score_all_session_shard_calls_required")
    target_manifest, _ = _load(target_root / "cohort-manifest.json")
    target_manifest_body = {key: value for key, value in target_manifest.items()
        if key != "manifest_digest"}
    target_rows = target_manifest.get("target_task_rows")
    pair_rows = pair_manifest.get("pairs")
    if (target_manifest.get("manifest_digest") != digest(target_manifest_body)
            or target_manifest.get("schema_version")
                != "sentientos.context_bound_history_v8_target_manifest:v1"
            or target_manifest.get("status")
                != "v8_single_memory_targets_generated_support_free"
            or target_manifest.get("precommit_digest")
                != precommit.get("precommit_digest")
            or pair_manifest.get("target_manifest_digest")
                != target_manifest.get("manifest_digest")
            or target_manifest.get("target_scoring_keys_read") is not False
            or target_manifest.get("target_outputs_read") is not False
            or target_manifest.get("model_inference_performed") is not False
            or target_manifest.get("source_outputs_read") is not False
            or target_manifest.get("candidate_records_read") is not False
            or target_manifest.get("source_task_plan_count_read") != 54
            or target_manifest.get("source_target_probe_overlap_count") != 0
            or not isinstance(target_rows, list) or len(target_rows) != 67
            or not isinstance(pair_rows, list) or len(pair_rows) != 67):
        raise ValueError("v8_score_target_roster_invalid")
    recurring = {row["task_digest"]: row for row in pair_rows
        if isinstance(row, dict) and row.get("context_condition") == "recurring"}
    task_plans = {row["task_digest"]: row for row in target_rows
        if isinstance(row, dict) and row.get("context_condition") == "recurring"}
    if (len(recurring) != 64 or len(task_plans) != 64
            or set(outputs) != set(recurring)
            or set(outputs) != set(task_plans)):
        raise ValueError("v8_score_recurring_task_roster_invalid")

    scored_rows: list[dict[str, Any]] = []
    key_evidence: list[dict[str, str]] = []
    for task_digest in sorted(outputs):
        row = task_plans[task_digest]
        plan_relative = Path(row.get("target_plan_relative_path", ""))
        if (plan_relative.is_absolute() or ".." in plan_relative.parts
                or plan_relative.name != "target-plan.json"):
            raise ValueError("v8_score_target_plan_path_invalid")
        task_root = target_root / plan_relative.parent
        target_plan, plan_raw = _load(target_root / plan_relative,
            maximum=1_000_000)
        request_relative = Path(target_plan.get(
            "target_request_relative_path", ""))
        key_relative = Path(target_plan.get(
            "target_scoring_key_relative_path", ""))
        receipt_relative = Path(target_plan.get(
            "owner_receipt_relative_path", ""))
        if any(path.is_absolute() or ".." in path.parts for path in (
                request_relative, key_relative, receipt_relative)):
            raise ValueError("v8_score_target_artifact_path_invalid")
        if any((target_root / path).parent.parent != task_root for path in (
                request_relative, key_relative, receipt_relative)):
            raise ValueError("v8_score_target_artifact_path_binding_invalid")
        if (request_relative.name != "request.json"
                or key_relative.parts[-2:] != ("scoring-key", "answer-key.json")
                or receipt_relative.parts[-2:] != (
                    "owner-receipt", "owner-receipt.json")):
            raise ValueError("v8_score_target_artifact_name_invalid")
        if (target_plan.get("plan_digest") != digest({
                key: value for key, value in target_plan.items()
                if key != "plan_digest"})
                or hashlib.sha256(plan_raw).hexdigest()
                    != row.get("target_plan_sha256")
                or target_plan.get("task_digest") != task_digest
                or target_plan.get("context_condition") != "recurring"
                or target_plan.get("target_scoring_key_sha256")
                    != row.get("target_scoring_key_sha256")
                or target_plan.get("owner_receipt_digest")
                    != row.get("owner_receipt_digest")
                or not _history_selected_from_pair(recurring.get(task_digest))):
            raise ValueError("v8_score_target_plan_binding_invalid")
        request, request_raw = _load(target_root / request_relative,
            maximum=1_000_000)
        if (hashlib.sha256(request_raw).hexdigest()
                != target_plan.get("target_request_sha256")
                or hashlib.sha256(request_raw).hexdigest()
                    != row.get("target_request_sha256")
                or request.get("task_descriptor", {}).get("task_digest")
                    != task_digest):
            raise ValueError("v8_score_target_request_binding_invalid")
        if (pair_owner_bindings.get(task_digest, (None, None))[0]
                != digest(request)):
            raise ValueError("v8_score_pair_target_request_binding_invalid")

        owner_receipt, owner_receipt_raw = _load(
            target_root / receipt_relative, maximum=1_000_000)
        owner_receipt_body = {key: value for key, value
            in owner_receipt.items() if key != "receipt_digest"}
        if (hashlib.sha256(owner_receipt_raw).hexdigest()
                != target_plan.get("owner_receipt_sha256")
                or owner_receipt.get("schema_version")
                    != "sentientos.affine_v8_target_owner_receipt:v1"
                or owner_receipt.get("status")
                    != "v8_support_free_target_issued_by_bound_builder"
                or owner_receipt.get("receipt_digest")
                    != target_plan.get("owner_receipt_digest")
                or owner_receipt.get("receipt_digest")
                    != row.get("owner_receipt_digest")
                or owner_receipt.get("receipt_digest")
                    != pair_owner_bindings.get(task_digest, (None, None))[1]
                or owner_receipt.get("receipt_digest")
                    != digest(owner_receipt_body)
                or owner_receipt.get("task_digest") != task_digest
                or owner_receipt.get("target_request_digest")
                    != digest(request)
                or owner_receipt.get("target_request_sha256")
                    != hashlib.sha256(request_raw).hexdigest()
                or owner_receipt.get("context_condition")
                    != row.get("context_condition")
                or owner_receipt.get("candidate_source_pair_id")
                    != row.get("candidate_source_pair_id")
                or owner_receipt.get("context_owner_pair_id")
                    != row.get("context_owner_pair_id")
                or owner_receipt.get("precommit_digest")
                    != precommit.get("precommit_digest")):
            raise ValueError("v8_score_target_owner_receipt_binding_invalid")

        # This point is reached only after every invocation receipt and every
        # output has passed validation. Open the 64 recurring target keys now.
        key_path = target_root / key_relative
        key_raw = _private_read(key_path, maximum=1_000_000)
        key_hash = hashlib.sha256(key_raw).hexdigest()
        if key_hash != row.get("target_scoring_key_sha256"):
            raise ValueError("v8_score_target_key_file_changed")
        key = _object(key_raw, "v8_score_target_key_invalid")
        expected_key_schema = ("sentientos.affine_verified_guideline_key:v3"
            if plan.get("response_contract_version") == 3 else
            "sentientos.affine_verified_guideline_key:v2")
        if (key.get("schema_version") != expected_key_schema
                or set(key) != {
                    "schema_version", "task_digest", "multiplier", "offset",
                    "commitment_nonce", "probe_inputs",
                    "expected_probe_outputs", "recurrence_context_id",
                    "recurrence_context_status"}
                or key.get("task_digest") != task_digest
                or key.get("probe_inputs") != request.get(
                    "task_descriptor", {}).get("probe_inputs")
                or key.get("recurrence_context_id")
                    != request.get("task_descriptor", {}).get(
                        "recurrence_context_id")
                or key.get("recurrence_context_status")
                    != request.get("task_descriptor", {}).get(
                        "recurrence_context_status")):
            raise ValueError("v8_score_target_key_binding_invalid")
        _verify_target_key_commitment(key=key, request=request,
            expected_task_digest=task_digest)
        expected = key.get("expected_probe_outputs")
        relation = {
            "multiplier": key.get("multiplier"),
            "offset": key.get("offset"),
        }
        score_pair = (score_responses_v3 if
            plan.get("response_contract_version") == 3 else score_responses)
        metrics = score_pair(expected=expected, probes=key["probe_inputs"],
            responses=outputs[task_digest], true_relation=relation)
        scored_rows.append({
            "task_digest": task_digest,
            "current_only_correct_count": metrics["per_arm"][
                "current_only"]["correct_count"],
            "history_enabled_correct_count": metrics["per_arm"][
                "history_enabled"]["correct_count"],
            "metrics": metrics,
        })
        key_evidence.append({
            "task_digest": task_digest,
            "answer_key_sha256": key_hash,
        })
    task_summary = summarize_task_results(scored_rows)
    aggregate = {arm: {
        field: sum(row["metrics"]["per_arm"][arm][field]
            for row in scored_rows)
        for field in ("probe_count", "answered_count", "abstention_count",
            "correct_count", "wrong_count", "input_copy_count",
            "input_copy_wrong_count")
    } for arm in ARMS}
    score_body = {
        "schema_version": "sentientos.context_bound_history_v8_score_receipt:v3",
        "status": "64_task_cohort_scored_after_all_four_sessions_and_128_receipts_validated",
        "execution_plan_digest": plan["execution_plan_digest"],
        "response_contract_version": plan["response_contract_version"],
        "response_schema_digest": plan["output_schema_digest"],
        "execution_receipt_digests": execution_receipt_digests,
        "precommit_digest": plan["precommit_digest"],
        "prompt_pair_manifest_digest": plan[
            "prompt_pair_manifest_digest"],
        "fit_receipt_digest": plan["fit_receipt_digest"],
        "validated_call_count": len(call_evidence),
        "validated_calls": call_evidence,
        "recurring_scoring_key_count": len(key_evidence),
        "answer_key_sha256": key_evidence,
        "task_summary": task_summary,
        "aggregate_arm_counts": aggregate,
        "per_task_metrics": scored_rows,
        "control_tasks_inferred": False,
        "target_scoring_keys_read": True,
        "target_outputs_read": True,
        "model_inference_performed": True,
        "candidate_authority": False,
        "resident_integration": False,
        "cross_memory_generalization_claimed": False,
    }
    result = {**score_body, "score_receipt_digest": digest(score_body)}
    raw = _write_new(output_path, result)
    return {
        "status": result["status"],
        "score_receipt_digest": result["score_receipt_digest"],
        "history_wins": task_summary["history_wins"],
        "history_losses": task_summary["history_losses"],
        "ties": task_summary["ties"],
        "sign_test_p": task_summary["sign_test"]["p_value"],
        "score_receipt_sha256": hashlib.sha256(raw).hexdigest(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target-root", type=Path, required=True)
    parser.add_argument("--precommit", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--execution-root", type=Path, action="append",
        required=True)
    parser.add_argument("--execution-receipt", type=Path, action="append",
        required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = score(target_root=args.target_root,
        precommit_path=args.precommit, plan_path=args.plan,
        execution_roots=args.execution_root,
        execution_receipt_paths=args.execution_receipt,
        output_path=args.output)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
