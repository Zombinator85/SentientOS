"""Audit exact selector prompts against the pinned model context budget.

The audit can reuse an already-running local llama.cpp /tokenize endpoint,
which keeps its CPU tokenizer/model process resident across request prompts.
It performs no model inference and reports only request/prompt digests and
token counts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.strict_json import strict_json_loads
from work.audit_token_matched_representation_prompts import (
    MODEL_BLOB_SHA256,
    TOKENIZER_EXE_SHA256,
    _ollama_template_identity,
    _render_pinned_hermes_prompt,
    _sha256_file,
    _token_count,
    _verify_private_directory,
    _write_private_report,
)
from work.experience_induction_guideline_selection import (
    render_selector_prompt,
)
from work.negative_guidance_intervention import digest
from work.score_experience_induction_guideline_selection import (
    verify_frozen_selection_protocol,
)


def _read_private(path: Path, *, expected: type) -> Any:
    if (path.is_symlink() or not path.is_file()
            or path.stat().st_mode & 0o077 or path.stat().st_size > 4_000_000):
        raise ValueError("guideline_prompt_audit_input_invalid")
    try:
        value = strict_json_loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        raise ValueError("guideline_prompt_audit_json_invalid") from None
    if not isinstance(value, expected):
        raise ValueError("guideline_prompt_audit_input_shape_invalid")
    return value


def audit(*, requests_path: Path, roster_path: Path, reference_path: Path,
        tokenizer_path: Path, model_path: Path, ollama_path: Path,
        model_tag: str, model_context_tokens: int,
        generation_reserve_tokens: int,
        tokenizer_url: str | None = None,
        tokenizer_identity: dict[str, Any] | None = None) -> dict[str, Any]:
    from work.experience_induction_target_evaluation import (
        _validate_tokenizer_service_identity,
    )

    if (tokenizer_url is None) != (tokenizer_identity is None):
        raise ValueError(
            "guideline_prompt_audit_tokenizer_endpoint_identity_mismatch")

    supplied_paths = (requests_path, roster_path, reference_path)
    if any(path.is_symlink() for path in supplied_paths):
        raise ValueError("guideline_prompt_audit_input_symlink_invalid")
    requests_path, roster_path, reference_path = (
        path.resolve(strict=True) for path in supplied_paths)
    input_roots = {_verify_private_directory(path.parent)
        for path in (requests_path, roster_path, reference_path)}
    if len(input_roots) != 1:
        raise ValueError("guideline_prompt_audit_input_root_mismatch")
    input_root = next(iter(input_roots))
    requests = _read_private(requests_path, expected=list)
    roster = _read_private(roster_path, expected=dict)
    reference = _read_private(reference_path, expected=dict)
    protocol = verify_frozen_selection_protocol(requests=requests,
        roster=roster, reference=reference)
    if (type(model_context_tokens) is not int or model_context_tokens <= 0
            or type(generation_reserve_tokens) is not int
            or generation_reserve_tokens <= 0
            or generation_reserve_tokens >= model_context_tokens):
        raise ValueError("guideline_prompt_audit_context_budget_invalid")

    tokenizer_identity = _validate_tokenizer_service_identity(
        tokenizer_url, tokenizer_identity)
    if tokenizer_path.is_symlink() or model_path.is_symlink():
        raise ValueError("guideline_prompt_audit_asset_symlink_invalid")
    tokenizer = tokenizer_path.resolve(strict=True)
    model = model_path.resolve(strict=True)
    if (not tokenizer.is_file()
            or _sha256_file(tokenizer) != TOKENIZER_EXE_SHA256
            or not model.is_file()
            or model.stat().st_size != 9_001_753_536
            or _sha256_file(model) != MODEL_BLOB_SHA256):
        raise ValueError("guideline_prompt_audit_asset_identity_mismatch")
    resolved_tag, template_digest = _ollama_template_identity(
        ollama_path=ollama_path, model_tag=model_tag, model_path=model)

    rows: list[dict[str, Any]] = []
    max_token_count = 0
    for request in requests:
        user_content = render_selector_prompt(request)
        prompt = _render_pinned_hermes_prompt(
            template_digest=template_digest,
            system_content=b"", user_content=user_content)
        token_count = _token_count(prompt=prompt, tokenizer=tokenizer,
            model=model, temp_dir=input_root, tokenizer_url=tokenizer_url)
        max_token_count = max(max_token_count, token_count)
        rows.append({
            "selector_call_id": request["selector_call_id"],
            "request_digest": request["request_digest"],
            "current_context_digest": request["current_context_digest"],
            "selector_prompt_digest": "sha256:" + hashlib.sha256(
                prompt).hexdigest(),
            "selector_prompt_utf8_bytes": len(prompt),
            "token_count": token_count,
        })
    if max_token_count + generation_reserve_tokens > model_context_tokens:
        raise ValueError("guideline_prompt_audit_context_reserve_exceeded")

    body = {
        "schema_version": "sentientos.guideline_selection_prompt_audit:v1",
        "status": "pinned_selector_prompts_within_model_context",
        "roster_digest": protocol["roster_digest"],
        "applicability_reference_digest": protocol["reference_digest"],
        "bank_digest": protocol["bank_digest"],
        "request_count": len(rows),
        "calls": rows,
        "maximum_prompt_tokens": max_token_count,
        "generation_reserve_tokens": generation_reserve_tokens,
        "model_context_tokens": model_context_tokens,
        "model_tag": resolved_tag,
        "template_digest": template_digest,
        "model_blob_sha256": "sha256:" + MODEL_BLOB_SHA256,
        "tokenizer_executable_sha256": (
            "sha256:" + TOKENIZER_EXE_SHA256 if tokenizer_url is None else None),
        "tokenizer_backend": ("llama.cpp_server_tokenize_endpoint"
            if tokenizer_url is not None else "llama-tokenize_cli"),
        "tokenizer_service_identity": tokenizer_identity,
        "tokenizer_service_identity_digest": (digest(tokenizer_identity)
            if tokenizer_identity is not None else None),
        "tokenizer_service_runtime_identity_attested": (
            tokenizer_identity is not None),
        "tokenizer_service_model_identity_attested": (
            tokenizer_identity is not None),
        "tokenizer_service_identity_posture": (
            "external_process_snapshot_bound_not_self_authenticated"
            if tokenizer_identity is not None else "pinned_cli_executable"),
        "answer_keys_opened": False,
        "target_outcomes_opened": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
    }
    return {**body, "audit_digest": digest(body)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--requests", type=Path, required=True)
    parser.add_argument("--roster", type=Path, required=True)
    parser.add_argument("--applicability-reference", type=Path, required=True)
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--tokenizer-url", default=None,
        help=("reuse an already-running local CPU llama.cpp /tokenize endpoint; "
            "requires --tokenizer-identity"))
    parser.add_argument("--tokenizer-identity", type=Path)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--ollama", type=Path, required=True)
    parser.add_argument("--model-tag", required=True)
    parser.add_argument("--model-context-tokens", type=int, required=True)
    parser.add_argument("--generation-reserve-tokens", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    identity = None
    if args.tokenizer_identity is not None:
        identity_path = args.tokenizer_identity.resolve(strict=True)
        _verify_private_directory(identity_path.parent)
        identity = _read_private(identity_path, expected=dict)
    try:
        report = audit(requests_path=args.requests, roster_path=args.roster,
            reference_path=args.applicability_reference,
            tokenizer_path=args.tokenizer, model_path=args.model,
            ollama_path=args.ollama, model_tag=args.model_tag,
            model_context_tokens=args.model_context_tokens,
            generation_reserve_tokens=args.generation_reserve_tokens,
            tokenizer_url=args.tokenizer_url, tokenizer_identity=identity)
        _write_private_report(args.output, report)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps({key: report[key] for key in (
        "status", "audit_digest", "request_count", "maximum_prompt_tokens",
        "generation_reserve_tokens", "model_context_tokens",
        "tokenizer_backend", "answer_keys_opened", "model_inference_performed")},
        sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
