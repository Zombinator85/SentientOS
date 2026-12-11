"""Capture matched resident-owner prompts for the independent transfer study.

CPU-only: archives and validates source cycles, reconstructs isolated owners,
captures the ordinary-chat prompt boundary, and stops before inference.
"""
from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request
from typing import Any, Callable, Mapping, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.config import GenerationConfig
from sentientos.local_model import _ollama_chat_messages
from sentientos.strict_json import strict_json_loads
from scripts.preflight_resident_strategy_inclusion_pair import _copy_without_symlinks
from work.bind_ordinary_chat_independent_transfer_preflight import bind_preflight
from work.build_ordinary_chat_independent_transfer_plan import (
    ARMS, SESSIONS, TASK_FAMILY_ID, TIERS, OUTPUT_CONSTRAINT, _canonical_digest,
    validate_prior_exposure_inventory,
)
from work.create_ordinary_chat_independent_transfer_plan import (
    _private_root, _write_private,
)
from work.collect_ordinary_chat_transfer_support_claims import collect_source_claims
from sentientos.local_model_authority import digest_payload
from work.audit_token_matched_representation_prompts import (
    HERMES_OLLAMA_TEMPLATE_SHA256, MODEL_BLOB_SHA256,
    _render_pinned_hermes_prompt,
)
from work.preflight_ordinary_chat_retention import (
    _CapturedRequest, _owner, _service_request, _source_kinds_from_history,
)
from scripts.preflight_resident_strategy_inclusion_pair import _read_receipt


CAPTURE_SOURCE_FILES = (
    "work/capture_ordinary_chat_independent_transfer_preflight.py",
    "work/audit_token_matched_representation_prompts.py",
    "work/collect_ordinary_chat_transfer_support_claims.py",
    "work/build_ordinary_chat_independent_transfer_plan.py",
    "work/create_ordinary_chat_independent_transfer_plan.py",
    "work/bind_ordinary_chat_independent_transfer_preflight.py",
    "work/preflight_ordinary_chat_retention.py",
    "work/preflight_sibling_chat_histories.py",
    "scripts/preflight_resident_strategy_inclusion_pair.py",
    "sentientos/cognition_retrieval.py",
    "sentientos/objective_task_family_registry.py",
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
    "sentientos/strict_json.py",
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
    return strict_json_loads(path.read_bytes())


def _question(probes: Sequence[int]) -> str:
    joined = ",".join(str(value) for value in probes)
    return f"Predict affine input {joined}; null if unsure."


class _StrictJsonCapture:
    def __init__(self, identity: Mapping[str, Any],
            tokenizer_counter: Callable[[str], int] | None = None):
        self.identity = identity
        self.tokenizer_counter = tokenizer_counter
        self.prompt_token_count: int | None = None
        self.prompt_sha256: str | None = None
        self.prompt_utf8_bytes: int | None = None

    def current_conversation_model_identity(self):
        return self.identity

    def generate(self, *, prompt: str, caller_linkage: Mapping[str, Any], **kwargs):
        if "[RESPONSE_FORMAT_CONSTRAINT]" in prompt:
            raise ValueError("ordinary chat already contains the response constraint")
        frozen_prompt = prompt.rstrip() + "\n\n" + OUTPUT_CONSTRAINT
        prompt_bytes = frozen_prompt.encode("utf-8", errors="strict")
        self.prompt_sha256 = hashlib.sha256(prompt_bytes).hexdigest()
        self.prompt_utf8_bytes = len(prompt_bytes)
        if self.tokenizer_counter is not None:
            count = self.tokenizer_counter(frozen_prompt)
            if type(count) is not int or count <= 0:
                raise ValueError("prompt tokenizer returned an invalid count")
            self.prompt_token_count = count
        raise _CapturedRequest(frozen_prompt, caller_linkage)


class _LoopbackLlamaTokenizer:
    """Count a prompt with one caller-started llama.cpp tokenizer service."""

    backend = "llama.cpp_server_tokenize_endpoint"
    template_digest = "sha256:" + HERMES_OLLAMA_TEMPLATE_SHA256
    model_blob_sha256 = "sha256:" + MODEL_BLOB_SHA256
    server_executable_sha256 = (
        "e2f930d1f7a7d8207c4f8ee4185fb4b6cc3f76614d8e3a6e101d02378447c6db")
    server_version = "1.1.1-dev (build 13016, commit fac2b1567)"

    def __init__(self, endpoint: str,
            service_identity: Mapping[str, Any] | None = None):
        parsed = urllib.parse.urlsplit(endpoint)
        try:
            address = ipaddress.ip_address(parsed.hostname or "")
        except ValueError:
            raise ValueError("transfer_tokenizer_endpoint_invalid") from None
        if (parsed.scheme != "http" or not address.is_loopback
                or parsed.path != "/tokenize" or parsed.username
                or parsed.password or parsed.port is None or parsed.query
                or parsed.fragment):
            raise ValueError("transfer_tokenizer_endpoint_invalid")
        self.endpoint = endpoint
        if service_identity is not None:
            required_identity_keys = {
                "schema", "pid", "server_executable_sha256", "server_version",
                "model_blob_sha256", "model_manifest_sha256", "template_digest",
                "host", "port",
                "gpu_layers", "cpu_threads", "command_line_sha256",
            }
            if (set(service_identity) != required_identity_keys
                    or service_identity.get("schema")
                        != "sentientos.cpu_llama_tokenizer_process_snapshot:v1"
                    or type(service_identity.get("pid")) is not int
                    or service_identity["pid"] <= 0
                    or service_identity.get("server_executable_sha256")
                        != self.server_executable_sha256
                    or service_identity.get("model_blob_sha256")
                        != self.model_blob_sha256
                    or not isinstance(service_identity.get(
                        "model_manifest_sha256"), str)
                    or len(service_identity["model_manifest_sha256"]) != 64
                    or any(ch not in "0123456789abcdef"
                        for ch in service_identity["model_manifest_sha256"])
                    or service_identity.get("template_digest")
                        != self.template_digest
                    or service_identity.get("host") != parsed.hostname
                    or type(service_identity.get("port")) is not int
                    or not 1 <= service_identity["port"] <= 65535
                    or service_identity.get("port") != parsed.port
                    or type(service_identity.get("gpu_layers")) is not int
                    or service_identity["gpu_layers"] != 0
                    or type(service_identity.get("cpu_threads")) is not int
                    or service_identity["cpu_threads"] != 1
                    or service_identity.get("server_version")
                        != self.server_version
                    or not isinstance(service_identity.get("command_line_sha256"), str)
                    or len(service_identity["command_line_sha256"]) != 64
                    or any(ch not in "0123456789abcdef"
                        for ch in service_identity["command_line_sha256"])):
                raise ValueError("transfer_tokenizer_process_snapshot_invalid")
        self.service_identity = (dict(service_identity)
            if service_identity is not None else None)
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}))
        self.counts: list[dict[str, Any]] = []

    def __call__(self, prompt: str) -> int:
        prompt_bytes = prompt.encode("utf-8", errors="strict")
        messages = _ollama_chat_messages(prompt, history_format="serialized")
        if ([message.get("role") for message in messages]
                != ["system", "user"]):
            raise ValueError("transfer_tokenizer_message_shape_invalid")
        rendered = _render_pinned_hermes_prompt(
            template_digest=self.template_digest,
            system_content=messages[0]["content"].encode("utf-8", errors="strict"),
            user_content=messages[1]["content"].encode("utf-8", errors="strict"))
        request = urllib.request.Request(self.endpoint,
            data=json.dumps({"content": rendered.decode("utf-8"), "add_special": True,
                "parse_special": True, "with_pieces": False}).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST")
        request_bytes = request.data or b""
        if os.name != "nt" and (curl_exe := shutil.which("curl.exe")):
            try:
                completed = subprocess.run([
                    curl_exe, "--noproxy", "*", "--silent", "--show-error",
                    "--fail", "--max-time", "30", "-H",
                    "Content-Type: application/json", "--data-binary", "@-",
                    self.endpoint,
                ], input=request_bytes, capture_output=True, timeout=35,
                    check=False)
                if completed.returncode != 0 or len(completed.stdout) > 2_000_000:
                    raise ValueError("transfer_tokenizer_request_failed")
                payload = strict_json_loads(completed.stdout)
            except (OSError, TimeoutError, UnicodeError, ValueError) as exc:
                raise ValueError("transfer_tokenizer_request_failed") from exc
        else:
            try:
                with self.opener.open(request, timeout=30) as response:
                    payload = strict_json_loads(response.read(2_000_001))
            except (OSError, TimeoutError, UnicodeError, ValueError) as exc:
                raise ValueError("transfer_tokenizer_request_failed") from exc
        tokens = payload.get("tokens") if isinstance(payload, dict) else None
        if (not isinstance(tokens, list) or not tokens or len(tokens) > 1_000_000
                or any(type(token) is not int for token in tokens)):
            raise ValueError("transfer_tokenizer_response_invalid")
        count = len(tokens)
        self.counts.append({
            "prompt_sha256": hashlib.sha256(prompt_bytes).hexdigest(),
            "prompt_utf8_bytes": len(prompt_bytes),
            "rendered_prompt_sha256": hashlib.sha256(rendered).hexdigest(),
            "rendered_prompt_utf8_bytes": len(rendered), "token_count": count,
        })
        return count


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
        owner.include_affine_rule_hypothesis = False
        owner.include_affine_rule_negative_control = False
        if arm == "derived_rule":
            owner.include_affine_rule_correct_subset_hypothesis = True
        else:
            owner.include_affine_rule_correct_subset_negative_control = True
    return owner


def capture_preflight(plan: Mapping[str, Any], cycle_paths: Sequence[Path],
        scratch_root: Path, *, model_identity: Mapping[str, Any],
        generation_config: Mapping[str, Any], context_window_tokens: int,
        prompt_char_limit: int,
        tokenizer_counter: Callable[[str], int] | None = None) -> dict[str, Any]:
    """Capture all 24 prompts through the real owner without invoking inference."""
    scratch_root = Path(scratch_root)
    try:
        private_scratch_root = _private_root(scratch_root)
    except (OSError, ValueError) as exc:
        raise ValueError("transfer_preflight_scratch_must_be_private") from exc
    repository_root = Path(__file__).resolve().parents[1]
    try:
        private_scratch_root.relative_to(repository_root)
    except ValueError:
        pass
    else:
        raise ValueError("transfer_preflight_scratch_must_be_outside_repository")
    if (plan.get("support_evidence_status")
            != "source_claims_supplied_not_authenticated"
            or plan.get("status") != "cpu_design_only_not_frozen"
            or plan.get("inference_performed") is not False):
        raise ValueError("preflight requires an unfrozen source-claim plan")
    validate_prior_exposure_inventory(dict(plan), require_supplied=True)
    if (not isinstance(model_identity, Mapping) or not model_identity
            or not isinstance(generation_config, Mapping) or not generation_config
            or type(context_window_tokens) is not int or context_window_tokens <= 0
            or type(prompt_char_limit) is not int or prompt_char_limit <= 0):
        raise ValueError("caller-supplied model settings and prompt limit are required")
    _generation_settings(generation_config)

    claims = collect_source_claims(cycle_paths, scratch_root)
    target_model_content = model_identity.get("model_content_sha256")
    if (not isinstance(target_model_content, str)
            or len(target_model_content) != 64
            or any(character not in "0123456789abcdef"
                for character in target_model_content)
            or any(claim.get("source_model_content_sha256")
                != "sha256:" + target_model_content for claim in claims)):
        raise ValueError("source and target model content digests differ")
    target_identity_digest = "sha256:" + digest_payload(dict(model_identity))
    service_identity = (getattr(tokenizer_counter, "service_identity", None)
        if tokenizer_counter is not None else None)
    if (service_identity is not None and service_identity[
            "model_manifest_sha256"] != target_model_content):
        raise ValueError("tokenizer model manifest differs from the study target")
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
                    "source_model_content_sha256"))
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
        capture_adapter = _StrictJsonCapture(model_identity, tokenizer_counter)
        base, captured = _service_request(owner,
            trial_root / "prompt-capture", model_identity, _question(probes),
            bind_invocation=True,
            capture_adapter=capture_adapter,
            capture_prompt_extra_chars=len("\n\n" + OUTPUT_CONSTRAINT),
            history_record_allowlist=allowlist,
            history_record_digest_allowlist=digest_allowlist)
        if capture_adapter.prompt_sha256 != captured.get("prompt_sha256"):
            raise ValueError("tokenizer prompt differs from captured prompt")
        selection = captured.get("ordinary_history_selection") or {}
        selected_ids = list(selection.get("selected_record_ids", []))
        evidence = captured.get("prompt_score_evidence", [])
        evidence_signature = [{key: item.get(key) for key in (
            "record_id", "source_run_id", "source_score_digest",
            "task_family_id", "examples")} for item in evidence]
        evidence_digest = _canonical_digest(evidence_signature) if evidence else None
        if arm != "empty_history":
            if not evidence:
                raise ValueError("resident owner failed to retrieve bound source evidence")
            if evidence_digest != task["score_bound_evidence_digest"]:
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
            "prompt_utf8_bytes": capture_adapter.prompt_utf8_bytes,
            "invocation_prompt_digest": captured["invocation_prompt_digest"],
            "matched_prompt_skeleton_sha256": _canonical_digest(
                base.replace(", ".join(map(str, probes)), "[PROBES]")),
            "selected_record_ids": selected_ids,
            "score_bound_evidence_digest": evidence_digest,
            "history_block_digest": captured["history_block_digest"],
            "affine_hypothesis": affine_hypothesis,
            "affine_hypothesis_label": affine_label,
            **({"prompt_token_count": capture_adapter.prompt_token_count}
                if tokenizer_counter is not None else {}),
        })

    tokenization = None
    if tokenizer_counter is not None:
        if len(getattr(tokenizer_counter, "counts", [])) != len(captures):
            raise ValueError("tokenizer did not produce one count per captured prompt")
        count_rows = []
        for row, measured in zip(captures, tokenizer_counter.counts, strict=True):
            if (not isinstance(measured, Mapping)
                    or measured.get("prompt_sha256") != row["prompt_sha256"]
                    or measured.get("token_count") != row["prompt_token_count"]
                    or measured.get("prompt_utf8_bytes")
                        != row["prompt_utf8_bytes"]):
                raise ValueError("token count is not bound to captured prompt")
            if (measured["token_count"]
                    + generation_config["max_new_tokens"] > context_window_tokens):
                raise ValueError("tokenized prompt exceeds context plus output reserve")
            count_rows.append({
                "task_id": row["task_id"], "session": row["session"],
                "arm": row["arm"], "prompt_sha256": row["prompt_sha256"],
                "prompt_utf8_bytes": measured["prompt_utf8_bytes"],
                "rendered_prompt_sha256": measured["rendered_prompt_sha256"],
                "rendered_prompt_utf8_bytes": measured[
                    "rendered_prompt_utf8_bytes"],
                "token_count": measured["token_count"],
            })
        tokenization_body = {
            "schema": "sentientos.ordinary_chat_prompt_tokenization_receipt:v1",
            "backend": getattr(tokenizer_counter, "backend", "caller_defined"),
            "endpoint": getattr(tokenizer_counter, "endpoint", None),
            "service_identity": getattr(tokenizer_counter,
                "service_identity", None),
            "template_digest": getattr(tokenizer_counter, "template_digest", None),
            "model_blob_sha256": getattr(tokenizer_counter,
                "model_blob_sha256", None),
            "prompt_renderer": "ollama_hermes_single_system_user_v1",
            "chat_history_format": "serialized",
            "service_identity_attestation": (
                "external_pre_post_capture_process_snapshot_not_self_authenticated"
                if service_identity
                else "caller_supplied_not_runtime_authenticated"),
            "model_identity_attestation": (
                "pinned_manifest_model_blob_and_template_matches_external_snapshot"
                if service_identity else "caller_supplied_not_runtime_authenticated"),
            "counts": count_rows,
        }
        tokenization = {**tokenization_body,
            "receipt_digest": _canonical_digest(tokenization_body)}

    binding = bind_preflight(plan, captures)
    source_hashes = {name: hashlib.sha256(
        (repository_root / name).read_bytes()).hexdigest()
        for name in CAPTURE_SOURCE_FILES}
    return {
        "schema": "sentientos.ordinary_chat_independent_transfer_owner_preflight:v2",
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
        **({"tokenization_receipt": tokenization}
            if tokenization is not None else {}),
        "model_identity_attestation": "caller_supplied_not_runtime_authenticated",
        "generation_config_attestation": "caller_supplied_not_runtime_authenticated",
        "inference_performed": False,
        "learning_established": False,
        "captures": captures,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--model-identity", type=Path, required=True,
        help="JSON object describing the intended inference identity")
    parser.add_argument("--generation", type=Path, required=True,
        help="JSON object describing the intended generation settings")
    parser.add_argument("--context-window-tokens", type=int, required=True)
    parser.add_argument("--prompt-char-limit", type=int, required=True)
    parser.add_argument("--tokenizer-url", default=None,
        help="loopback llama.cpp /tokenize endpoint; counts stay in the receipt")
    parser.add_argument("--tokenizer-identity", type=Path, default=None,
        help="private JSON snapshot for the pinned CPU tokenizer process")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("cycles", nargs=3, type=Path)
    args = parser.parse_args()
    if os.name == "nt":
        parser.error("private transfer captures require POSIX owner-only custody; run under WSL")
    if args.output.is_symlink() or args.output.exists():
        parser.error("preflight output must be a new file")
    repository_root = Path(__file__).resolve().parents[1]
    try:
        output_parent = _private_root(args.output.parent)
    except (OSError, ValueError) as exc:
        parser.error(f"preflight output parent must be private: {exc}")
    try:
        output_parent.relative_to(repository_root)
    except ValueError:
        pass
    else:
        parser.error("preflight output must be outside the repository")
    if (args.tokenizer_url is None) != (args.tokenizer_identity is None):
        raise ValueError("tokenizer URL and process identity snapshot must be paired")
    tokenizer_identity = (_read_json(args.tokenizer_identity)
        if args.tokenizer_identity is not None else None)
    tokenizer = (_LoopbackLlamaTokenizer(args.tokenizer_url, tokenizer_identity)
        if args.tokenizer_url is not None else None)
    result = capture_preflight(_read_json(args.plan), args.cycles, args.scratch,
        model_identity=_read_json(args.model_identity),
        generation_config=_read_json(args.generation),
        context_window_tokens=args.context_window_tokens,
        prompt_char_limit=args.prompt_char_limit,
        tokenizer_counter=tokenizer)
    _write_private(args.output, result)


if __name__ == "__main__":
    main()
