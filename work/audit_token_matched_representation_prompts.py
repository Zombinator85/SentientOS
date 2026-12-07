"""Audit exact-token parity for private representation experiment prompts.

This preflight reads prompt text files only. It does not construct
tasks, read answer keys, call a model, or claim that the prompt content is
methodologically valid. Tokenization uses the pinned CLI by default; an
optional caller-owned local server endpoint reuses a loaded tokenizer. An
externally captured process snapshot can bind its declared runtime identity,
but is not self-authenticating. It renders a restricted, pinned Hermes Ollama template
for one system message and one user message, with no tools or prior turns.
"""
from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from collections.abc import Mapping
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.windows_handle_custody import (
    read_regular_files,
    verify_explicit_directory,
)
from work.negative_guidance_intervention import digest


REPOSITORY_ROOT = Path(__file__).resolve().parents[1].resolve()
TOKENIZER_BUILD = "llama.cpp b13016 Windows x64 CPU"
TOKENIZER_ARCHIVE_SHA256 = (
    "7e207a3cc9308f053f217bbf8b4f073625cff47bc48a54e6cf1132afb2a892aa")
TOKENIZER_EXE_SHA256 = (
    "663c3c2cbe440325a925884a17610399d8e2d640d8244648a7fb510da3cd8d1c")
MODEL_BLOB_SHA256 = (
    "7ad9be1e446e3da0c149fdf55284c90be666d3e13c6e2581587853f4f9538073")
HERMES_OLLAMA_TEMPLATE_SHA256 = (
    "2d54db2b9bb29ce7db54fea63a891f5859603813c555b1f88b5e0994652897f9")
PROMPT_RENDERER = "ollama_hermes_single_system_user_v1"
CORE_ARMS = frozenset({
    "no_history", "raw_experience", "sham_memory", "proposition",
    "prescription", "conditional_prescription", "full_typed",
})
OPTIONAL_ARMS = frozenset({"conflict_policy"})
_SHA256 = re.compile(r"sha256:[0-9a-f]{64}\Z")
_TOKEN_TOTAL = re.compile(r"Total number of tokens:\s*(\d+)\s*\Z")
_TEMPLATE_BLOCK = re.compile(
    r"(?ms)^TEMPLATE \"\"\"(.*?)\"\"\"\s*(?=^PARAMETER\b|\Z)")
_SYSTEM_DIRECTIVE = re.compile(r"(?m)^SYSTEM(?:\s|$)")
_HERMES_CONTROL_TOKEN = re.compile(
    rb"<\|(?:im_start|im_end|im_sep|ghissue|meta_sep|meta_start|fim_suffix|"
    rb"ghreview|tool_sep)\|>")


def _sha256_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def _outside_repository(path: Path) -> Path:
    if path.is_symlink():
        raise ValueError("prompt_audit_path_is_symlink")
    resolved = path.resolve(strict=True)
    if resolved == REPOSITORY_ROOT or REPOSITORY_ROOT in resolved.parents:
        raise ValueError("prompt_audit_path_inside_repository")
    return resolved


def _verify_private_directory(path: Path) -> Path:
    resolved = _outside_repository(path)
    if not resolved.is_dir():
        raise ValueError("prompt_audit_private_directory_required")
    if os.name == "nt":
        verify_explicit_directory(resolved, require_private_acl=True)
    elif resolved.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise ValueError("prompt_audit_directory_not_private")
    return resolved


def _read_prompt_files(prompt_dir: Path) -> dict[str, bytes]:
    prompt_dir = _verify_private_directory(prompt_dir)
    if os.name == "nt":
        rows = read_regular_files(prompt_dir, max_entries=11,
            max_file_bytes=1_048_576, max_total_bytes=4_194_304,
            suffix=".txt", require_private_acl=True)
    else:
        rows = []
        entries = sorted(prompt_dir.iterdir(), key=lambda item: item.name)
        if (len(entries) > 11 or any(item.is_symlink() or not item.is_file()
                or item.suffix != ".txt" for item in entries)):
            raise ValueError("prompt_audit_prompt_directory_contents_invalid")
        total = 0
        for item in entries:
            raw = item.read_bytes()
            total += len(raw)
            if len(raw) > 1_048_576 or total > 4_194_304:
                raise ValueError("prompt_audit_prompt_files_over_limit")
            rows.append((item.name, raw))
    prompts: dict[str, bytes] = {}
    for name, raw in rows:
        arm = name[:-4]
        if arm in prompts:
            raise ValueError("prompt_audit_duplicate_arm")
        try:
            raw.decode("utf-8", errors="strict")
        except UnicodeDecodeError as exc:
            raise ValueError("prompt_audit_prompt_not_utf8") from exc
        prompts[arm] = raw
    arms = set(prompts)
    if not {"common_prefix", "common_suffix"}.issubset(arms):
        raise ValueError("prompt_audit_shared_frame_missing")
    arms -= {"common_prefix", "common_suffix"}
    arms.discard("common_system")
    if not CORE_ARMS.issubset(arms) or arms - CORE_ARMS - OPTIONAL_ARMS:
        raise ValueError("prompt_audit_arm_set_invalid")
    return prompts


def _render_pinned_hermes_prompt(*, template_digest: str,
        system_content: bytes, user_content: bytes) -> bytes:
    """Render the pinned template for exactly one system and one user turn.

    The template digest check is the compatibility boundary. This renderer
    deliberately rejects other templates instead of approximating their Go
    template behavior.
    """
    if template_digest != "sha256:" + HERMES_OLLAMA_TEMPLATE_SHA256:
        raise ValueError("prompt_audit_unsupported_ollama_template")
    if not isinstance(system_content, bytes) or not isinstance(user_content, bytes):
        raise ValueError("prompt_audit_message_content_invalid")
    system_content.decode("utf-8", errors="strict")
    user_content.decode("utf-8", errors="strict")
    if (_HERMES_CONTROL_TOKEN.search(system_content)
            or _HERMES_CONTROL_TOKEN.search(user_content)):
        raise ValueError("prompt_audit_message_contains_control_token")
    rendered = bytearray()
    if system_content:
        rendered.extend(b"<|im_start|>system\n")
        rendered.extend(system_content)
        rendered.extend(b"\n\n<|im_end|>")
    rendered.extend(b"<|im_start|>user\n")
    rendered.extend(user_content)
    rendered.extend(b"<|im_end|>\n<|im_start|>assistant\n<think>\n")
    return bytes(rendered)


def _token_count(*, prompt: bytes, tokenizer: Path, model: Path,
        temp_dir: Path, tokenizer_url: str | None = None) -> int:
    if tokenizer_url is not None:
        parsed = urllib.parse.urlsplit(tokenizer_url)
        try:
            address = ipaddress.ip_address(parsed.hostname or "")
        except ValueError:
            raise ValueError("prompt_audit_tokenizer_endpoint_invalid") from None
        if (parsed.scheme != "http"
                or not address.is_loopback or parsed.path != "/tokenize"
                or parsed.username or parsed.password or parsed.port is None
                or parsed.query or parsed.fragment):
            raise ValueError("prompt_audit_tokenizer_endpoint_invalid")
        try:
            content = prompt.decode("utf-8", "strict")
        except UnicodeError as exc:
            raise ValueError("prompt_audit_tokenizer_prompt_invalid") from exc
        request = urllib.request.Request(tokenizer_url,
            data=json.dumps({"content": content, "add_special": True,
                "parse_special": True, "with_pieces": False}).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST")
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with opener.open(request, timeout=30) as response:
                payload = json.loads(response.read(2_000_001).decode("utf-8"))
        except (OSError, TimeoutError, UnicodeError, json.JSONDecodeError) as exc:
            raise ValueError("prompt_audit_tokenizer_request_failed") from exc
        tokens = payload.get("tokens") if isinstance(payload, dict) else None
        if (not isinstance(tokens, list) or len(tokens) > 1_000_000
                or any(type(token) is not int for token in tokens)):
            raise ValueError("prompt_audit_tokenizer_response_invalid")
        return len(tokens)

    temporary_path: Path | None = None
    descriptor: int | None = None
    try:
        descriptor, name = tempfile.mkstemp(prefix="prompt-", suffix=".txt",
            dir=temp_dir)
        temporary_path = Path(name)
        with os.fdopen(descriptor, "wb") as handle:
            descriptor = None
            handle.write(prompt)
            handle.flush()
            os.fsync(handle.fileno())
        environment = os.environ.copy()
        environment["CUDA_VISIBLE_DEVICES"] = ""
        model_argument = str(model)
        prompt_argument = str(temporary_path)
        if os.name != "nt" and tokenizer.suffix.lower() == ".exe":
            # Windows llama.cpp executables launched through WSL interop need
            # Windows/UNC paths for their file arguments; WSL paths such as
            # /tmp/... are not understood by the Windows process.
            converted_paths = []
            for path_argument in (model_argument, prompt_argument):
                converted = subprocess.run(["wslpath", "-w", path_argument],
                    check=False, capture_output=True, text=True,
                    encoding="utf-8", errors="replace", timeout=10)
                if converted.returncode != 0:
                    raise ValueError("prompt_audit_path_conversion_failed")
                converted_paths.append(converted.stdout.strip())
            model_argument, prompt_argument = converted_paths
        completed = subprocess.run([
            str(tokenizer), "-m", model_argument, "-t", "1",
            "-f", prompt_argument,
            "--show-count",
        ], check=False, capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=120, env=environment)
        if completed.returncode != 0:
            raise ValueError("prompt_audit_tokenizer_failed")
        matches = [int(match.group(1)) for line in completed.stdout.splitlines()
            if (match := _TOKEN_TOTAL.fullmatch(line.strip())) is not None]
        if len(matches) != 1:
            raise ValueError("prompt_audit_token_count_missing_or_ambiguous")
        return matches[0]
    except subprocess.TimeoutExpired as exc:
        raise ValueError("prompt_audit_tokenizer_timeout") from exc
    finally:
        if descriptor is not None:
            os.close(descriptor)
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def _ollama_template_identity(*, ollama_path: Path, model_tag: str,
        model_path: Path) -> tuple[str, str]:
    if ollama_path.is_symlink():
        raise ValueError("prompt_audit_ollama_path_is_symlink")
    ollama = ollama_path.resolve(strict=True)
    if not ollama.is_file() or not isinstance(model_tag, str) or not model_tag:
        raise ValueError("prompt_audit_ollama_identity_invalid")
    try:
        result = subprocess.run([str(ollama), "show", "--modelfile", model_tag],
            check=False, capture_output=True, text=True, encoding="utf-8",
            errors="strict", timeout=30)
    except subprocess.TimeoutExpired as exc:
        raise ValueError("prompt_audit_ollama_show_timeout") from exc
    if result.returncode != 0 or len(result.stdout.encode("utf-8")) > 1_048_576:
        raise ValueError("prompt_audit_ollama_show_failed")
    from_rows = [line[5:].strip() for line in result.stdout.splitlines()
        if line.startswith("FROM ")]
    template_match = _TEMPLATE_BLOCK.search(result.stdout)
    if (len(from_rows) != 1 or template_match is None
            or _SYSTEM_DIRECTIVE.search(result.stdout) is not None):
        raise ValueError("prompt_audit_ollama_modelfile_shape_invalid")
    try:
        model_from_modelfile = from_rows[0]
        if (os.name != "nt"
                and re.match(r"^[A-Za-z]:[\\/]", model_from_modelfile)):
            # Ollama's Windows Modelfile reports a drive-qualified path even
            # when this audit runs under WSL. Resolve it through WSL's own path
            # mapper so the comparison remains against the exact mounted file.
            converted = subprocess.run(["wslpath", "-u", model_from_modelfile],
                check=False, capture_output=True, text=True, encoding="utf-8",
                errors="strict", timeout=10)
            if converted.returncode != 0 or not converted.stdout.strip():
                raise ValueError("prompt_audit_ollama_model_path_invalid")
            model_from_modelfile = converted.stdout.strip()
        resolved_model = Path(model_from_modelfile).resolve(strict=True)
    except OSError as exc:
        raise ValueError("prompt_audit_ollama_model_path_invalid") from exc
    if resolved_model != model_path:
        raise ValueError("prompt_audit_ollama_model_blob_mismatch")
    normalized_template = template_match.group(1).replace("\r\n", "\n").replace(
        "\r", "\n")
    template_digest = "sha256:" + hashlib.sha256(
        normalized_template.encode("utf-8")).hexdigest()
    return model_tag, template_digest


def audit_token_matched_representation_prompts(*, prompt_dir: Path,
        tokenizer_path: Path, model_path: Path, ollama_path: Path,
        model_tag: str,
        task_block_digest: str, model_context_tokens: int,
        generation_reserve_tokens: int,
        tokenizer_url: str | None = None,
        tokenizer_identity: dict[str, Any] | None = None) -> dict[str, Any]:
    """Assemble, tokenize, and bind complete prompts without exposing text."""
    if (tokenizer_url is None) != (tokenizer_identity is None):
        raise ValueError(
            "prompt_audit_tokenizer_endpoint_identity_mismatch")
    if (not isinstance(task_block_digest, str)
            or _SHA256.fullmatch(task_block_digest) is None
            or type(model_context_tokens) is not int
            or model_context_tokens <= 0
            or type(generation_reserve_tokens) is not int
            or generation_reserve_tokens <= 0
            or generation_reserve_tokens >= model_context_tokens):
        raise ValueError("prompt_audit_commitment_or_budget_invalid")
    from work.experience_induction_target_evaluation import (
        _validate_tokenizer_service_identity,
    )
    tokenizer_identity = _validate_tokenizer_service_identity(
        tokenizer_url, tokenizer_identity)
    prompt_dir = _verify_private_directory(prompt_dir)
    if tokenizer_path.is_symlink() or model_path.is_symlink():
        raise ValueError("prompt_audit_pinned_asset_path_is_symlink")
    tokenizer = tokenizer_path.resolve(strict=True)
    model = model_path.resolve(strict=True)
    if (not tokenizer.is_file()
            or _sha256_file(tokenizer) != TOKENIZER_EXE_SHA256
            or not model.is_file()
            or model.stat().st_size != 9_001_753_536
            or _sha256_file(model) != MODEL_BLOB_SHA256):
        raise ValueError("prompt_audit_pinned_asset_identity_mismatch")
    resolved_tag, template_digest = _ollama_template_identity(
        ollama_path=ollama_path, model_tag=model_tag, model_path=model)
    prompt_parts = _read_prompt_files(prompt_dir)
    common_system = prompt_parts.pop("common_system", b"")
    common_prefix = prompt_parts["common_prefix"]
    common_suffix = prompt_parts["common_suffix"]
    prompt_parts.pop("common_prefix")
    prompt_parts.pop("common_suffix")
    if not common_prefix or not common_suffix:
        raise ValueError("prompt_audit_shared_frame_empty")
    arm_rows: list[dict[str, Any]] = []
    for arm in sorted(prompt_parts):
        user_content = common_prefix + prompt_parts[arm] + common_suffix
        raw = _render_pinned_hermes_prompt(
            template_digest=template_digest,
            system_content=common_system,
            user_content=user_content)
        token_count = _token_count(prompt=raw, tokenizer=tokenizer,
            model=model, temp_dir=prompt_dir,
            tokenizer_url=tokenizer_url)
        arm_rows.append({
            "arm": arm,
            "prompt_digest": "sha256:" + hashlib.sha256(raw).hexdigest(),
            "prompt_utf8_bytes": len(raw),
            "token_count": token_count,
        })
    counts = {row["token_count"] for row in arm_rows}
    if len(counts) != 1:
        raise ValueError("prompt_audit_token_counts_unequal")
    prompt_tokens = next(iter(counts))
    if prompt_tokens + generation_reserve_tokens > model_context_tokens:
        raise ValueError("prompt_audit_context_reserve_exceeded")
    prompt_digests = [row["prompt_digest"] for row in arm_rows]
    if len(set(prompt_digests)) != len(prompt_digests):
        raise ValueError("prompt_audit_duplicate_prompts")
    body = {
        "schema_version": "sentientos.token_matched_representation_prompt_audit:v1",
        "status": "pinned_ollama_template_prompt_token_parity_verified",
        "task_block_digest": task_block_digest,
        "template_digest": template_digest,
        "ollama_model_tag": resolved_tag,
        "template_identity_source": "ollama_show_modelfile_bound_to_model_blob",
        "prompt_rendering_posture": "exact_pinned_template_rendered",
        "prompt_renderer": PROMPT_RENDERER,
        "prompt_shape": {
            "system_message": "common_system.txt; omitted when absent or empty",
            "messages": "exactly one user message",
            "tools": "none",
            "prior_turns": "none",
            "assistant_generation_prefix": "<|im_start|>assistant\\n<think>\\n",
        },
        "template_rendering_verified": True,
        "modelfile_system_directive": "absent",
        "common_system_digest": "sha256:" + hashlib.sha256(
            common_system).hexdigest(),
        "common_prefix_digest": "sha256:" + hashlib.sha256(
            common_prefix).hexdigest(),
        "common_suffix_digest": "sha256:" + hashlib.sha256(
            common_suffix).hexdigest(),
        "tokenizer": {
            "build": (TOKENIZER_BUILD if tokenizer_url is None
                else tokenizer_identity["server_version"]),
            "archive_sha256": "sha256:" + TOKENIZER_ARCHIVE_SHA256,
            "executable_sha256": ("sha256:" + TOKENIZER_EXE_SHA256
                if tokenizer_url is None else "sha256:" +
                    tokenizer_identity["server_executable_sha256"]),
            "reference_cli_executable_sha256": "sha256:" + TOKENIZER_EXE_SHA256,
            "model_blob_sha256": "sha256:" + MODEL_BLOB_SHA256,
            "endpoint_runtime_identity_attested": tokenizer_identity is not None,
            "endpoint_model_identity_attested": tokenizer_identity is not None,
            "options": {
                "model_default_bos": True,
                "parse_special_tokens": True,
                "hardware": "CPU",
                "threads": (1 if tokenizer_url is None else
                    tokenizer_identity["cpu_threads"]),
            },
            "backend": ("llama.cpp_server_tokenize_endpoint"
                if tokenizer_url is not None else "llama-tokenize_cli"),
            "service_identity": tokenizer_identity,
            "service_identity_digest": (digest(tokenizer_identity)
                if tokenizer_identity is not None else None),
            "service_identity_posture": (
                "external_process_snapshot_bound_not_self_authenticated"
                if tokenizer_identity is not None else
                "unattested_external_service" if tokenizer_url is not None else
                "pinned_cli_executable"),
        },
        "arm_count": len(arm_rows),
        "arm_prompts": arm_rows,
        "common_input_token_count": prompt_tokens,
        "generation_reserve_tokens": generation_reserve_tokens,
        "model_context_tokens": model_context_tokens,
        "scoring_artifacts_read": False,
        "answer_key_presence_in_prompts": "not_semantically_inspected",
        "inference_performed": False,
        "authority": False,
        "resident_integration": False,
    }
    return {**body, "audit_digest": digest(body)}


def _write_private_report(path: Path, report: Mapping[str, Any]) -> None:
    if path.name in {"", ".", ".."} or Path(path.name).name != path.name:
        raise ValueError("prompt_audit_output_name_invalid")
    parent = _verify_private_directory(path.parent)
    destination = parent / path.name
    if destination.exists() or destination.is_symlink():
        raise ValueError("prompt_audit_output_must_be_new")
    raw = (json.dumps(report, sort_keys=True, indent=2,
        allow_nan=False) + "\n").encode("utf-8")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(destination, flags, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            descriptor = -1
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
    finally:
        if descriptor >= 0:
            os.close(descriptor)
    if os.name == "nt":
        from sentientos.windows_handle_custody import read_explicit_file
        read_explicit_file(destination, max_bytes=262_144,
            require_private_acl=True)
    elif destination.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        destination.unlink(missing_ok=True)
        raise ValueError("prompt_audit_output_not_private")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prompt-dir", type=Path, required=True)
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--tokenizer-url", default=None,
        help=("reuse an already-running local CPU llama.cpp /tokenize endpoint; "
            "requires --tokenizer-identity"))
    parser.add_argument("--tokenizer-identity", type=Path,
        dest="tokenizer_service_identity",
        help="externally captured CPU process snapshot for --tokenizer-url")
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--ollama", type=Path, required=True)
    parser.add_argument("--model-tag", required=True)
    parser.add_argument("--task-block-digest", required=True)
    parser.add_argument("--model-context-tokens", type=int, required=True)
    parser.add_argument("--generation-reserve-tokens", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    from work.experience_induction_target_evaluation import (
        _read as _read_tokenizer_identity,
    )
    try:
        report = audit_token_matched_representation_prompts(
            prompt_dir=args.prompt_dir,
            tokenizer_path=args.tokenizer,
            model_path=args.model,
            ollama_path=args.ollama,
            model_tag=args.model_tag,
            task_block_digest=args.task_block_digest,
            model_context_tokens=args.model_context_tokens,
            generation_reserve_tokens=args.generation_reserve_tokens,
            tokenizer_url=args.tokenizer_url,
            tokenizer_identity=(_read_tokenizer_identity(
                args.tokenizer_service_identity)
                if args.tokenizer_service_identity is not None else None))
        _write_private_report(args.output, report)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps({
        "status": report["status"],
        "audit_digest": report["audit_digest"],
        "common_input_token_count": report["common_input_token_count"],
        "arm_count": report["arm_count"],
        "inference_performed": False,
        "report": str(args.output),
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
