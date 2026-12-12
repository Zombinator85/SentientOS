"""Audit all selected v8 prompts with the pinned CPU-only vocabulary worker."""
from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import stat
import urllib.parse
import urllib.request
from typing import Any

from work.context_bound_history_v8_protocol import (
    CONTEXT_TOKENS,
    FIT_SCHEMA,
    GENERATION,
    MODEL_BLOB_DIGEST,
    MODEL_MANIFEST_DIGEST,
    MODEL_TAG,
    MAX_INPUT_CHARS,
    PROMPT_PAIR_SCHEMA,
    TEMPLATE_DIGEST,
    digest,
)
from work.freeze_context_bound_history_v8_precommit import (
    _object,
    _private_read,
)


GENERATION_RESERVE_TOKENS = GENERATION["max_new_tokens"]


def _private_directory(path: Path) -> Path:
    absolute = Path(os.path.abspath(path))
    if any(parent.is_symlink() for parent in (absolute, *absolute.parents)):
        raise ValueError("v8_prompt_fit_directory_symlink")
    resolved = absolute.resolve(strict=True)
    if (not resolved.is_dir()
            or stat.S_IMODE(resolved.stat().st_mode) & 0o077):
        raise ValueError("v8_prompt_fit_directory_not_private")
    return resolved


def _read_json(path: Path, *, maximum: int = 16_000_000
        ) -> tuple[dict[str, Any], bytes]:
    raw = _private_read(path, maximum=maximum)
    return _object(raw, "v8_prompt_fit_json_invalid"), raw


def _tokenize(endpoint: str, content: bytes) -> list[int]:
    parsed = urllib.parse.urlsplit(endpoint)
    try:
        address = ipaddress.ip_address(parsed.hostname or "")
    except ValueError as exc:
        raise ValueError("v8_prompt_fit_tokenizer_endpoint_invalid") from exc
    if (parsed.scheme != "http" or not address.is_loopback
            or parsed.path != "/tokenize" or parsed.port is None
            or parsed.username or parsed.password or parsed.query
            or parsed.fragment):
        raise ValueError("v8_prompt_fit_tokenizer_endpoint_invalid")
    body = json.dumps({
        "content": content.decode("utf-8", "strict"),
        "add_special": True,
        "parse_special": True,
        "with_pieces": False,
    }, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    request = urllib.request.Request(endpoint, data=body,
        headers={"Content-Type": "application/json"}, method="POST")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(request, timeout=30) as response:
            raw = response.read(8_000_001)
    except OSError as exc:
        raise ValueError("v8_prompt_fit_tokenizer_call_failed") from exc
    if len(raw) > 8_000_000:
        raise ValueError("v8_prompt_fit_tokenizer_response_too_large")
    try:
        result = json.loads(raw.decode("utf-8", "strict"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("v8_prompt_fit_tokenizer_response_invalid") from exc
    tokens = result.get("tokens") if isinstance(result, dict) else None
    if (not isinstance(tokens, list) or len(tokens) > 1_000_000
            or any(type(token) is not int for token in tokens)):
        raise ValueError("v8_prompt_fit_token_vector_invalid")
    return tokens


def _write_new(path: Path, value: dict[str, Any]) -> bytes:
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    if any(parent.is_symlink() for parent in (path, *path.parents)):
        raise ValueError("v8_prompt_fit_output_symlink")
    parent_path = _private_directory(path.parent)
    if parent_path != path.parent.resolve(strict=True):
        raise ValueError("v8_prompt_fit_output_parent_changed")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    parent = os.open(path.parent, os.O_RDONLY
        | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    try:
        os.fsync(parent)
    finally:
        os.close(parent)
    return raw


def audit(*, target_root: Path, precommit_path: Path,
        tokenizer_endpoint: str, process_snapshot_path: Path,
        output_path: Path) -> dict[str, Any]:
    if os.name != "posix":
        raise ValueError("v8_prompt_fit_requires_posix_custody")
    target_root = _private_directory(target_root)
    precommit, _ = _read_json(precommit_path, maximum=1_000_000)
    precommit_body = {key: value for key, value in precommit.items()
        if key != "precommit_digest"}
    if (precommit.get("schema_version")
            != "sentientos.context_bound_history_v8_precommit:v3"
            or precommit.get("status")
                != "v8_response_v3_source_archived_precommitted_before_generation"
            or precommit.get("precommit_digest") != digest(precommit_body)
            or precommit.get("target_cohort_path") != str(target_root)):
        raise ValueError("v8_prompt_fit_precommit_invalid")
    from work.context_bound_history_v8_source_bundle import (
        verify_source_bundle_file,
    )
    workspace = _private_directory(Path(str(precommit.get("workspace_path", ""))))
    custody = _private_directory(workspace / "sentientos-data"
        / "rootless-experimental")
    source_bundle = precommit.get("implementation_source_bundle")
    if not isinstance(source_bundle, dict):
        raise ValueError("v8_prompt_fit_source_bundle_missing")
    verify_source_bundle_file(
        path=Path(str(source_bundle.get("archive_path", ""))),
        descriptor=source_bundle,
        expected_hashes=precommit["implementation_sha256"],
        custody_root=custody,
        expected_parent=precommit_path.parent)
    pair_manifest, _ = _read_json(target_root / "prompt-pair-manifest.json")
    pair_body = {key: value for key, value in pair_manifest.items()
        if key != "prompt_pair_manifest_digest"}
    if (pair_manifest.get("schema_version") != PROMPT_PAIR_SCHEMA
            or pair_manifest.get("prompt_pair_manifest_digest")
                != digest(pair_body)
            or pair_manifest.get("precommit_digest")
                != precommit.get("precommit_digest")
            or pair_manifest.get("status")
                != "all_v8_target_pairs_owner_reverified_and_rendered"
            or pair_manifest.get("history_selected_count") != 64
            or pair_manifest.get("target_scoring_keys_read") is not False
            or pair_manifest.get("target_outputs_read") is not False
            or pair_manifest.get("model_inference_performed") is not False):
        raise ValueError("v8_prompt_fit_pair_manifest_invalid")
    pairs = pair_manifest.get("pairs")
    if (not isinstance(pairs, list) or len(pairs) != 67
            or any(not isinstance(row, dict) for row in pairs)):
        raise ValueError("v8_prompt_fit_pair_roster_invalid")

    identity, identity_raw = _read_json(process_snapshot_path, maximum=100_000)
    from work.validate_cpu_vocab_tokenizer_service_identity_v2 import (
        _validate_tokenizer_service_identity,
    )
    tokenizer_identity = _validate_tokenizer_service_identity(
        tokenizer_endpoint, identity)
    if tokenizer_identity is None:
        raise ValueError("v8_prompt_fit_tokenizer_identity_missing")

    from sentientos.local_model import _ollama_chat_messages
    from work.audit_token_matched_representation_prompts import (
        _render_pinned_hermes_prompt,
    )

    rendered_rows: list[dict[str, Any]] = []
    for row in pairs:
        pair_relative = Path(row.get("pair_directory", ""))
        if (pair_relative.is_absolute() or ".." in pair_relative.parts
                or len(pair_relative.parts) != 2):
            raise ValueError("v8_prompt_fit_pair_path_invalid")
        pair_root = target_root / pair_relative
        verification, verification_raw = _read_json(
            pair_root / "pair-verification.json", maximum=2_000_000)
        selected = row.get("context_condition") == "recurring"
        from work.context_bound_history_v8_owner_gate import (
            verify_v8_pair_record,
        )
        verified = verify_v8_pair_record(verification)
        if (hashlib.sha256(verification_raw).hexdigest()
                != row.get("pair_verification_sha256")
                or verified.get("verification_digest")
                    != row.get("verification_digest")
                or verified.get("history_selected") is not selected
                or verification.get("target_scoring_key_opened") is not False
                or verification.get("target_heldout_outputs_read") is not False
                or verification.get("model_inference_performed") is not False):
            raise ValueError("v8_prompt_fit_pair_verification_invalid")
        token_counts: dict[str, int] = {}
        prompt_hashes: dict[str, str] = {}
        rendered_hashes: dict[str, str] = {}
        token_ids_digests: dict[str, str] = {}
        for arm, filename in (("current_only", "current-only.prompt"),
                ("history_enabled", "history-enabled.prompt")):
            raw = _private_read(pair_root / filename, maximum=100_000)
            prompt_hash = "sha256:" + hashlib.sha256(raw).hexdigest()
            expected_hash = row["current_only_prompt_sha256" if arm
                == "current_only" else "history_enabled_prompt_sha256"]
            pair_prompt_hash = verification["pair"]["prompt_digests"][arm]
            if prompt_hash != expected_hash or prompt_hash != pair_prompt_hash:
                raise ValueError("v8_prompt_fit_prompt_file_changed")
            prompt = raw.decode("utf-8", "strict")
            if len(prompt) > MAX_INPUT_CHARS:
                raise ValueError("v8_prompt_fit_prompt_char_limit_exceeded")
            messages = _ollama_chat_messages(prompt)
            if len(messages) != 1 or messages[0].get("role") != "user":
                raise ValueError("v8_prompt_fit_chat_message_invalid")
            rendered = _render_pinned_hermes_prompt(
                template_digest=TEMPLATE_DIGEST, system_content=b"",
                user_content=messages[0]["content"].encode("utf-8"))
            token_ids = _tokenize(tokenizer_endpoint, rendered)
            token_counts[arm] = len(token_ids)
            prompt_hashes[arm] = prompt_hash
            rendered_hashes[arm] = "sha256:" + hashlib.sha256(
                rendered).hexdigest()
            token_ids_digests[arm] = "sha256:" + hashlib.sha256(
                json.dumps(token_ids, separators=(",", ":"),
                    allow_nan=False).encode("utf-8")).hexdigest()
        fits = all(count + GENERATION_RESERVE_TOKENS <= CONTEXT_TOKENS
            for count in token_counts.values())
        if not fits:
            raise ValueError("v8_prompt_fit_context_overflow")
        rendered_rows.append({
            "task_digest": row["task_digest"],
            "prompt_sha256": prompt_hashes,
            "rendered_sha256": rendered_hashes,
            "token_count": token_counts,
            "token_ids_sha256": token_ids_digests,
            "fits_context_and_reserve": fits,
        })
    if (len(rendered_rows) != 67
            or len({row["task_digest"] for row in rendered_rows}) != 67):
        raise ValueError("v8_prompt_fit_target_pair_count_invalid")
    # Ensure the same qualified CPU worker remains alive throughout the audit.
    tokenizer_identity_after = _validate_tokenizer_service_identity(
        tokenizer_endpoint, identity)
    if tokenizer_identity_after != tokenizer_identity:
        raise ValueError("v8_prompt_fit_tokenizer_identity_changed")
    body = {
        "schema_version": FIT_SCHEMA,
        "status": "all_target_rendered_prompts_fit_context_and_reserve",
        "precommit_digest": precommit["precommit_digest"],
        "prompt_pair_manifest_digest": pair_manifest[
            "prompt_pair_manifest_digest"],
        "tokenizer_identity": tokenizer_identity,
        "tokenizer_process_snapshot_sha256": "sha256:" +
            hashlib.sha256(identity_raw).hexdigest(),
        "tokenizer_identity_sha256": "sha256:" + hashlib.sha256(
            json.dumps(tokenizer_identity, sort_keys=True,
                separators=(",", ":")).encode("utf-8")).hexdigest(),
        "model_tag": MODEL_TAG,
        "model_manifest_digest": MODEL_MANIFEST_DIGEST,
        "model_blob_digest": MODEL_BLOB_DIGEST,
        "template_digest": TEMPLATE_DIGEST,
        "context_tokens": CONTEXT_TOKENS,
        "generation_reserve_tokens": GENERATION_RESERVE_TOKENS,
        "generation_settings_proposed_not_executed": GENERATION,
        "pairs": rendered_rows,
        "pair_count": len(rendered_rows),
        "tokenizer_gpu_used": False,
        "model_inference_performed": False,
        "scoring_keys_read": False,
        "target_outputs_read": False,
    }
    result = {**body, "fit_receipt_digest": digest(body)}
    raw = _write_new(output_path, result)
    return {
        "status": result["status"],
        "fit_receipt_digest": result["fit_receipt_digest"],
        "pair_count": result["pair_count"],
        "tokenizer_gpu_used": False,
        "model_inference_performed": False,
        "fit_receipt_sha256": hashlib.sha256(raw).hexdigest(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target-root", type=Path, required=True)
    parser.add_argument("--precommit", type=Path, required=True)
    parser.add_argument("--tokenizer-endpoint", required=True)
    parser.add_argument("--process-snapshot", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = audit(target_root=args.target_root,
        precommit_path=args.precommit,
        tokenizer_endpoint=args.tokenizer_endpoint,
        process_snapshot_path=args.process_snapshot,
        output_path=args.output)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
