"""Capture matched resident-owner prompts for the independent transfer study.

CPU-only: archives and validates source cycles, reconstructs isolated owners,
captures the ordinary-chat prompt boundary, and stops before inference.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
from typing import Any, Mapping, Sequence

from sentientos.config import GenerationConfig
from scripts.preflight_resident_strategy_inclusion_pair import _copy_without_symlinks
from work.bind_ordinary_chat_independent_transfer_preflight import bind_preflight
from work.build_ordinary_chat_independent_transfer_plan import (
    ARMS, SESSIONS, TASK_FAMILY_ID, TIERS, OUTPUT_CONSTRAINT, _canonical_digest,
    validate_prior_exposure_inventory,
)
from work.collect_ordinary_chat_transfer_support_claims import collect_source_claims
from sentientos.local_model_authority import digest_payload
from work.ordinary_chat_transfer_model_identity import (
    MODEL_ARTIFACT_SIZE_BYTES, MODEL_CONTENT_SHA256, validate_target_model_identity,
)
from work.preflight_ordinary_chat_retention import (
    _CapturedRequest, _owner, _service_request, _source_kinds_from_history,
)
from work.ordinary_chat_transfer_source_precommit import (
    verify_plan_source_precommit,
)
from work.strategy_preflight_publication import (
    StrategyPreflightPairError, publish_fresh_private_bytes,
    reserve_fresh_private_destination,
)
from scripts.preflight_resident_strategy_inclusion_pair import _read_receipt


CAPTURE_SOURCE_FILES = (
    "work/capture_ordinary_chat_independent_transfer_preflight.py",
    "work/ordinary_chat_transfer_source_precommit.py",
    "work/ordinary_chat_transfer_model_identity.py",
    "work/collect_ordinary_chat_transfer_support_claims.py",
    "work/build_ordinary_chat_independent_transfer_plan.py",
    "work/bind_ordinary_chat_independent_transfer_preflight.py",
    "work/strategy_preflight_publication.py",
    "work/preflight_ordinary_chat_retention.py",
    "work/preflight_sibling_chat_histories.py",
    "scripts/preflight_resident_strategy_inclusion_pair.py",
    "sentientos/cognition_retrieval.py",
    "sentientos/chat_service.py",
    "sentientos/conversation_session.py",
    "sentientos/resident_developmental_cognition.py",
    "work/run_ordinary_chat_independent_transfer.py",
    "work/run_sibling_chat_recall.py",
    "work/score_ordinary_chat_independent_transfer.py",
    "sentientos/canonical_memory.py",
    "sentientos/config.py",
    "sentientos/developmental_companion_bridge.py",
    "sentientos/governed_local_model_invocation.py",
    "sentientos/local_model.py",
    "sentientos/local_model_authority.py",
    "sentientos/rootless_experimental_local_model.py",
)

GENERATION_FIELDS = frozenset({
    "max_new_tokens", "temperature", "top_p", "top_k",
    "repetition_penalty", "seed",
})


def _generation_settings(value: Mapping[str, Any]) -> tuple[GenerationConfig, int]:
    """Validate the exact settings accepted by the frozen inference runner."""
    if not isinstance(value, Mapping) or set(value) != GENERATION_FIELDS:
        raise ValueError("preflight generation settings must pin every sampling field and seed")
    max_new_tokens = value["max_new_tokens"]
    temperature = value["temperature"]
    top_p = value["top_p"]
    top_k = value["top_k"]
    repetition_penalty = value["repetition_penalty"]
    seed = value["seed"]
    if (type(max_new_tokens) is not int or max_new_tokens <= 0
            or type(seed) is not int or not 0 <= seed <= 2**31 - 1
            or type(temperature) not in (int, float)
            or not math.isfinite(temperature) or temperature < 0
            or type(top_p) not in (int, float)
            or not math.isfinite(top_p) or not 0 < top_p <= 1
            or (top_k is not None and (type(top_k) is not int or top_k < 0))
            or (repetition_penalty is not None
                and (type(repetition_penalty) not in (int, float)
                    or not math.isfinite(repetition_penalty)
                    or repetition_penalty <= 0))):
        raise ValueError("preflight generation settings contain invalid sampling values")
    generation = GenerationConfig(max_new_tokens=max_new_tokens,
        temperature=temperature, top_p=top_p, top_k=top_k,
        repetition_penalty=repetition_penalty)
    return generation, seed


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _question(probes: Sequence[int]) -> str:
    joined = ",".join(str(value) for value in probes)
    return f"Number-prediction inputs: {joined}; null if history insufficient."


class _StrictJsonCapture:
    def __init__(self, identity: Mapping[str, Any]):
        self.identity = identity

    def current_conversation_model_identity(self):
        return self.identity

    def generate(self, *, prompt: str, caller_linkage: Mapping[str, Any], **kwargs):
        if "[RESPONSE_FORMAT_CONSTRAINT]" in prompt:
            raise ValueError("ordinary chat already contains the response constraint")
        frozen_prompt = prompt.rstrip() + "\n\n" + OUTPUT_CONSTRAINT
        raise _CapturedRequest(frozen_prompt, caller_linkage)


def build_trial_owner(task_id: str, arm: str, cycle: Path,
        source_capture_root: Path, trial_root: Path):
    """Rebuild one isolated treatment owner from its authenticated source archive."""
    if arm not in ARMS:
        raise ValueError("unknown transfer treatment arm")
    _, invocation_receipt = _read_receipt(cycle)
    invocation_request = invocation_receipt.get("request")
    if not isinstance(invocation_request, Mapping):
        raise ValueError("source-cycle invocation identity is unavailable")

    resident_root = trial_root / "resident-cognition"
    source_root = source_capture_root / f"task-{int(task_id[-2:]):02d}" / "resident-cognition"
    if arm == "empty_history":
        resident_root.mkdir(parents=True, exist_ok=False)
    else:
        resident_root.parent.mkdir(parents=True, exist_ok=False)
        _copy_without_symlinks(source_root, resident_root)
        source_receipts = source_root.parent / "inference-custody" / "receipts"
        _copy_without_symlinks(source_receipts,
            resident_root.parent / "inference-custody" / "receipts")
    kinds = _source_kinds_from_history(source_root / "history")
    owner = _owner(resident_root, kinds, cycle, invocation_request)
    if arm in {"derived_rule", "sham_rule"}:
        owner.include_affine_rule_guidance = True
        owner.blind_affine_rule_provenance = True
        if arm == "derived_rule":
            owner.include_affine_rule_hypothesis = True
        else:
            owner.include_affine_rule_negative_control = True
    return owner


def capture_preflight(plan: Mapping[str, Any], cycle_paths: Sequence[Path],
        scratch_root: Path, *, model_identity: Mapping[str, Any],
        model_identity_bridge_audit_path: Path,
        generation_config: Mapping[str, Any], context_window_tokens: int,
        prompt_char_limit: int) -> dict[str, Any]:
    """Capture all 24 prompts through the real owner without invoking inference."""
    if (plan.get("support_evidence_status")
            != "source_claims_supplied_not_authenticated"
            or plan.get("status") != "cpu_design_only_not_frozen"
            or plan.get("inference_performed") is not False):
        raise ValueError("preflight requires an unfrozen source-claim plan")
    if plan.get("schema") == (
            "sentientos.ordinary_chat_independent_transfer_plan_draft:v3"):
        verify_plan_source_precommit(plan=plan,
            repository_root=Path(__file__).resolve().parents[1])
    validate_prior_exposure_inventory(dict(plan), require_supplied=False)
    if (not isinstance(model_identity, Mapping) or not model_identity
            or not isinstance(generation_config, Mapping) or not generation_config
            or type(context_window_tokens) is not int or context_window_tokens <= 0
            or type(prompt_char_limit) is not int or prompt_char_limit <= 0):
        raise ValueError("caller-supplied model settings and prompt limit are required")
    _generation_settings(generation_config)

    claims = collect_source_claims(cycle_paths, scratch_root,
        model_identity_bridge_audit_path)
    validate_target_model_identity(model_identity)
    target_model_content = model_identity.get("model_content_sha256")
    if (target_model_content != MODEL_CONTENT_SHA256
            or any(claim.get("source_model_content_sha256")
                != "sha256:" + target_model_content
                or claim.get("source_semantic_artifact_identity")
                    != model_identity.get("semantic_artifact_identity")
                or claim.get("source_model_artifact_size_bytes")
                    != MODEL_ARTIFACT_SIZE_BYTES
                for claim in claims)):
        raise ValueError("source and target model content digests differ")
    target_identity_digest = "sha256:" + digest_payload(dict(model_identity))
    tasks = {row["task_id"]: row for row in plan["tasks"]}
    if len(tasks) != 3:
        raise ValueError("transfer preflight requires exactly three task instances")
    for index, task in enumerate(plan["tasks"], start=1):
        claim = claims[index - 1]
        binding = task.get("support_record_binding")
        if (not isinstance(binding, Mapping)
                or any(binding.get(key) != claim.get(key) for key in (
                    "record_id", "record_digest", "receipt_digest", "source_run_id",
                    "source_run_digest", "source_score_digest", "task_family_id",
                    "source_cycle_id", "source_cycle_preregistration_digest",
                    "source_cycle_terminal_digest", "source_history_manifest_digest",
                    "source_active_model_identity_digest",
                    "source_model_content_sha256", "source_manifest_sha256",
                    "source_semantic_artifact_identity", "source_configuration_digest",
                    "source_legacy_model_content_sha256",
                    "source_legacy_artifact_size_bytes",
                    "source_model_artifact_size_bytes",
                    "source_model_identity_normalization",
                    "model_artifact_identity_bridge_audit_sha256"))
                or task.get("support_examples") != claim.get("examples")):
            raise ValueError("frozen task support differs from authenticated source cycle")

    cycle_by_task = {task["task_id"]: cycle_paths[index]
        for index, task in enumerate(plan["tasks"])}
    captures = []
    for trial in plan["trial_order"]:
        task_id, session, arm = trial["task_id"], trial["session"], trial["arm"]
        task = tasks[task_id]
        probes = [value for tier in TIERS
            for value in task["probe_inputs"][session][tier]]
        cycle = cycle_by_task[task_id]
        trial_root = scratch_root / "owner-captures" / task_id / session / arm
        owner = build_trial_owner(task_id, arm, cycle, scratch_root, trial_root)

        record_binding = task.get("support_record_binding")
        allowlist = ((record_binding["record_id"],)
            if arm != "empty_history" and isinstance(record_binding, Mapping)
            else None)
        digest_allowlist = ({record_binding["record_id"]:
            record_binding["record_digest"]} if allowlist is not None else None)
        base, captured = _service_request(owner,
            trial_root / "prompt-capture", model_identity, _question(probes),
            bind_invocation=True,
            capture_adapter=_StrictJsonCapture(model_identity),
            history_record_allowlist=allowlist,
            history_record_digest_allowlist=digest_allowlist)
        selection = captured.get("ordinary_history_selection") or {}
        selected_ids = list(selection.get("selected_record_ids", []))
        evidence = captured.get("prompt_score_evidence", [])
        evidence_signature = [{key: item.get(key) for key in (
            "record_id", "source_run_id", "source_score_digest",
            "task_family_id", "examples")} for item in evidence]
        evidence_digest = _canonical_digest(evidence_signature) if evidence else None
        if arm != "empty_history" and evidence_digest != task[
                "score_bound_evidence_digest"]:
            raise ValueError("resident owner selected evidence outside the task binding")
        hypotheses = captured.get("derived_rule_hypotheses", [])
        if arm in {"derived_rule", "sham_rule"}:
            if (len(hypotheses) != 1 or hypotheses[0].get("record_id")
                    != task["support_record_binding"]["record_id"]
                    or hypotheses[0].get("hypothesis_kind") != "candidate"):
                raise ValueError("resident owner did not emit one blinded candidate hypothesis")
            affine_hypothesis = hypotheses[0].get("hypothesis")
            affine_label = "candidate"
        else:
            affine_hypothesis = None
            affine_label = None

        captures.append({
            **trial,
            "probe_inputs": probes,
            "active_model_identity": dict(model_identity),
            "generation_config": dict(generation_config),
            "context_window_tokens": context_window_tokens,
            "output_constraint_sha256": plan["output_constraint_sha256"],
            "prompt_char_limit": prompt_char_limit,
            "prompt_char_count": captured["prompt_chars"],
            "prompt_sha256": captured["prompt_sha256"],
            "invocation_prompt_digest": captured["invocation_prompt_digest"],
            "matched_prompt_skeleton_sha256": _canonical_digest(
                base.replace(", ".join(map(str, probes)), "[PROBES]")),
            "selected_record_ids": selected_ids,
            "score_bound_evidence_digest": evidence_digest,
            "history_block_digest": captured["history_block_digest"],
            "affine_hypothesis": affine_hypothesis,
            "affine_hypothesis_label": affine_label,
        })

    binding = bind_preflight(plan, captures)
    repository_root = Path(__file__).resolve().parents[1]
    source_hashes = {name: hashlib.sha256(
        (repository_root / name).read_bytes()).hexdigest()
        for name in CAPTURE_SOURCE_FILES}
    is_source_precommitted = plan.get("schema") == (
        "sentientos.ordinary_chat_independent_transfer_plan_draft:v3")
    result = {
        "schema": ("sentientos.ordinary_chat_independent_transfer_owner_preflight:v3"
            if is_source_precommitted else
            "sentientos.ordinary_chat_independent_transfer_owner_preflight:v2"),
        "status": "owner_prompts_captured_no_inference",
        "plan_digest": _canonical_digest(dict(plan)),
        "prior_exposure_inputs_digest": plan[
            "prior_exposure_inputs_digest"],
        "prior_exposure_source_manifest_digest": plan[
            "prior_exposure_source_manifest_digest"],
        "prior_exposure_inventory_status": plan[
            "prior_exposure_inventory_status"],
        "source_claim_bundle_digest": _canonical_digest(claims),
        "source_model_identity_digests": sorted({claim[
            "source_active_model_identity_digest"] for claim in claims}),
        "source_model_content_sha256": "sha256:" + target_model_content,
        "target_model_identity_digest": target_identity_digest,
        "source_target_model_content_digest_match": True,
        "capture_binding": binding,
        "capture_source_sha256": source_hashes,
        "model_identity_attestation": "caller_supplied_not_runtime_authenticated",
        "generation_config_attestation": "caller_supplied_not_runtime_authenticated",
        "inference_performed": False,
        "learning_established": False,
        "captures": captures,
    }
    if is_source_precommitted:
        result["source_precommit_digest"] = plan["source_precommit"][
            "receipt_digest"]
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--model-identity", type=Path, required=True,
        help="JSON object describing the intended inference identity")
    parser.add_argument("--model-identity-bridge-audit", type=Path, required=True,
        help="private audited legacy-to-layer model identity transition receipt")
    parser.add_argument("--generation", type=Path, required=True,
        help="JSON object describing the intended generation settings")
    parser.add_argument("--context-window-tokens", type=int, required=True)
    parser.add_argument("--prompt-char-limit", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("cycles", nargs=3, type=Path)
    args = parser.parse_args()
    with reserve_fresh_private_destination(args.output):
        result = capture_preflight(_read_json(args.plan), args.cycles,
            args.scratch,
            model_identity=_read_json(args.model_identity),
            model_identity_bridge_audit_path=(
                args.model_identity_bridge_audit.expanduser()),
            generation_config=_read_json(args.generation),
            context_window_tokens=args.context_window_tokens,
            prompt_char_limit=args.prompt_char_limit)
        raw = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode("utf-8")
        publish_fresh_private_bytes(args.output, raw, max_bytes=4_000_000)


if __name__ == "__main__":
    main()
