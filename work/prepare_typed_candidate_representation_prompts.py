"""Render token-matched, answer-key-free prompts for a frozen target cohort."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work.audit_token_matched_representation_prompts import (
    HERMES_OLLAMA_TEMPLATE_SHA256,
    _render_pinned_hermes_prompt,
    _token_count,
)
from work.bind_typed_candidate_scope import (
    classify_candidate_task_scope,
    verify_candidate_source_scope_binding,
)
from work.contrastive_candidate_induction import digest
from work.render_typed_candidate_representation import (
    render_typed_candidate_representation,
)


_ARMS = (
    "no_history", "raw_experience", "sham_memory", "proposition",
    "prescription", "conditional_prescription", "full_typed",
)
_PADDING_PATTERNS = (" ", "\n", "\t", "\r\n", " \n", "\n ",
    "\t ", " \t", "\n\t", "\t\n")
_SHAM_MEMORY = """ARCHIVE NOTE
The display cabinet contains a blue ceramic bowl, two linen catalog cards,
three brass fasteners, and a small wooden frame. The materials arrived in
separate boxes on different dates. One card is cream-colored and another is
gray. The bowl has a smooth rim and a shallow foot. The fasteners are kept in
a paper envelope beside the frame. A shelf label lists the collection name,
the storage room, and the date of the last inventory. The wooden frame has a
matte finish. A folded cloth rests beneath the bowl to protect its surface.
The cabinet is divided into upper and lower shelves, with the catalog cards
stored in a flat drawer. The inventory records the object names, materials,
and storage locations. A second note lists the box dimensions and the number
of cards in the drawer. No object in this collection is connected to the
contents of another archive."""


def _read(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 8_000_000:
        raise ValueError("typed_prompt_source_file_invalid")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("typed_prompt_source_json_invalid")
    return value


def _write_private(path: Path, value: Any) -> str:
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    if os.name == "nt":
        from sentientos.windows_handle_custody import read_explicit_file
        read_explicit_file(path, max_bytes=8_000_000,
            require_private_acl=True)
    elif path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        path.unlink(missing_ok=True)
        raise ValueError("typed_prompt_file_not_private")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _private_child(parent: Path, name: str) -> Path:
    if os.name == "nt":
        from sentientos.windows_handle_custody import ensure_private_child_directory
        return ensure_private_child_directory(parent, name)
    path = parent / name
    path.mkdir(mode=0o700)
    os.chmod(path, 0o700)
    if path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise ValueError("typed_prompt_directory_not_private")
    return path


def _count(*, prefix: bytes, block: bytes, padding: bytes, suffix: bytes,
        tokenizer: Path, model: Path, temp_dir: Path,
        tokenizer_url: str | None = None) -> int:
    raw = _render_pinned_hermes_prompt(
        template_digest="sha256:" + HERMES_OLLAMA_TEMPLATE_SHA256,
        system_content=b"", user_content=prefix + block + padding + suffix)
    return _token_count(prompt=raw, tokenizer=tokenizer, model=model,
        temp_dir=temp_dir, tokenizer_url=tokenizer_url)


def _exact_padding(*, prefix: bytes, block: bytes, suffix: bytes,
        target_count: int, tokenizer: Path, model: Path,
        temp_dir: Path, tokenizer_url: str | None = None) -> bytes:
    if _count(prefix=prefix, block=block, padding=b"", suffix=suffix,
            tokenizer=tokenizer, model=model, temp_dir=temp_dir,
            tokenizer_url=tokenizer_url) == target_count:
        return b""
    for pattern in _PADDING_PATTERNS:
        low, high = 0, 1
        while high <= 65_536:
            padding = (pattern * high).encode("ascii")
            measured = _count(prefix=prefix, block=block, padding=padding,
                suffix=suffix, tokenizer=tokenizer, model=model,
                temp_dir=temp_dir, tokenizer_url=tokenizer_url)
            if measured >= target_count:
                break
            low, high = high, high * 2
        if high > 65_536:
            continue
        left, right = low + 1, high
        while left < right:
            middle = (left + right) // 2
            measured = _count(prefix=prefix, block=block,
                padding=(pattern * middle).encode("ascii"), suffix=suffix,
                tokenizer=tokenizer, model=model, temp_dir=temp_dir,
                tokenizer_url=tokenizer_url)
            if measured < target_count:
                left = middle + 1
            else:
                right = middle
        for count in range(max(0, left - 2), min(high, left + 2) + 1):
            padding = (pattern * count).encode("ascii")
            measured = _count(prefix=prefix, block=block, padding=padding,
                suffix=suffix, tokenizer=tokenizer, model=model,
                temp_dir=temp_dir, tokenizer_url=tokenizer_url)
            if measured == target_count:
                return padding
    raise ValueError("typed_prompt_exact_whitespace_token_match_unavailable")


def prepare(*, cohort_root: Path, packet_path: Path,
        candidate_path: Path, scope_binding_path: Path,
        tokenizer_path: Path, model_path: Path,
        prompt_output_root: Path,
        tokenizer_url: str | None = None,
        tokenizer_identity: dict[str, Any] | None = None) -> dict[str, Any]:
    from work.experience_induction_target_evaluation import (
        _validate_tokenizer_service_identity,
    )
    tokenizer_identity = _validate_tokenizer_service_identity(
        tokenizer_url, tokenizer_identity)
    cohort_root = cohort_root.resolve(strict=True)
    if cohort_root.is_symlink() or (os.name != "nt"
            and cohort_root.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
        raise ValueError("typed_prompt_cohort_root_not_private")
    prereg = _read(cohort_root / "preregistration.json")
    receipt = _read(cohort_root / "freeze-receipt.json")
    packet = _read(packet_path)
    candidate = _read(candidate_path)
    scope_binding = _read(scope_binding_path)
    if (prereg.get("schema_version") !=
            "sentientos.typed_candidate_representation_preregistration:v1"
            or prereg.get("inference_performed") is not False
            or prereg.get("model_tag") !=
                "hf.co/bartowski/NousResearch_Hermes-4-14B-GGUF:Q4_K_M"
            or prereg.get("model_blob_digest") !=
                "sha256:7ad9be1e446e3da0c149fdf55284c90be666d3e13c6e2581587853f4f9538073"
            or prereg.get("ollama_template_digest") !=
                "sha256:" + HERMES_OLLAMA_TEMPLATE_SHA256
            or receipt.get("preregistration_digest") != prereg.get(
                "preregistration_digest")
            or packet.get("packet_digest") != prereg.get(
                "source_packet_digest")
            or candidate.get("candidate_digest") != prereg.get(
                "candidate_digest")
            or scope_binding.get("binding_digest") != prereg.get(
                "source_scope_binding_digest")
            or prereg.get("arm_names") != list(_ARMS)):
        raise ValueError("typed_prompt_cohort_binding_invalid")
    verify_candidate_source_scope_binding(binding=scope_binding,
        packet=packet, expected_packet_digest=packet["packet_digest"],
        candidate_record=candidate)

    prompt_root = prompt_output_root
    if os.name == "nt":
        from sentientos.windows_handle_custody import verify_explicit_directory
        verify_explicit_directory(prompt_root.parent, require_private_acl=True)
    prompt_root = _private_child(prompt_root.parent, prompt_root.name)
    block_reports = []
    for block in prereg["blocks"]:
        block_id = block["block_id"]
        suffix = block_id.rsplit("-", 1)[1]
        target_request = _read(cohort_root / "target-requests"
            / ("block-" + suffix + ".json"))
        request_digest = target_request.pop("request_digest", None)
        if (request_digest != block.get("request_digest")
                or digest(target_request) != request_digest
                or target_request.get("answer_keys_included") is not False):
            raise ValueError("typed_prompt_target_request_binding_invalid")
        descriptor = target_request.get("task_descriptor")
        if not isinstance(descriptor, dict):
            raise ValueError("typed_prompt_task_descriptor_invalid")
        task_digest = descriptor.get("task_digest")
        probes = descriptor.get("probe_inputs")
        evidence_scope = scope_binding["evidence_scope"]
        evaluation_context = {
            "task_family_id": evidence_scope["task_family_id"],
            "task_kind": evidence_scope["task_kind"],
            "transformation_class": evidence_scope["transformation_class"],
            "mapping_scope": evidence_scope["mapping_scope"],
            "task_digest": task_digest,
            "probe_values": probes,
        }
        classification = classify_candidate_task_scope(
            binding=scope_binding, packet=packet,
            expected_packet_digest=packet["packet_digest"],
            candidate_record=candidate,
            evaluation_context=evaluation_context)
        if (classification.get("status") != "eligible_for_transfer_evaluation"
                or classification.get("classification_digest") !=
                    block.get("scope_classification_digest")):
            raise ValueError("typed_prompt_target_scope_binding_invalid")
        prefix = ("CURRENT TASK\n" + descriptor["question"] + "\n\n").encode("utf-8")
        suffix = ("\n\nANSWER FORMAT\n" + descriptor["answer_format"]
            + "\nReturn only the JSON object required by this answer format.").encode("utf-8")
        treatment: dict[str, bytes] = {
            "no_history": b"",
            "sham_memory": _SHAM_MEMORY.encode("utf-8"),
        }
        for arm in ("raw_experience", "proposition", "prescription",
                "conditional_prescription", "full_typed"):
            projection = render_typed_candidate_representation(
                representation=arm, packet=packet,
                expected_packet_digest=packet["packet_digest"],
                candidate_record=candidate, scope_binding=scope_binding,
                evaluation_context=evaluation_context)
            treatment[arm] = projection["text"].encode("utf-8")
        if set(treatment) != set(_ARMS):
            raise ValueError("typed_prompt_arm_set_invalid")

        block_dir = prompt_root / block_id
        block_dir = _private_child(prompt_root, block_id)
        base_counts = {arm: _count(prefix=prefix, block=text, padding=b"",
            suffix=suffix, tokenizer=tokenizer_path, model=model_path,
            temp_dir=block_dir, tokenizer_url=tokenizer_url)
            for arm, text in treatment.items()}
        target_count = max(base_counts.values())
        if target_count + prereg["generation_reserve_tokens"] > prereg[
                "model_context_tokens"]:
            raise ValueError("typed_prompt_context_reserve_exceeded")
        files: dict[str, bytes] = {
            "common_prefix.txt": prefix,
            "common_suffix.txt": suffix,
        }
        for arm, text in treatment.items():
            padding = _exact_padding(prefix=prefix, block=text, suffix=suffix,
                target_count=target_count, tokenizer=tokenizer_path,
                model=model_path, temp_dir=block_dir,
                tokenizer_url=tokenizer_url)
            files[arm + ".txt"] = text + padding
        file_digests = {}
        for name, content in files.items():
            path = block_dir / name
            descriptor_fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
                | getattr(os, "O_NOFOLLOW", 0), 0o600)
            with os.fdopen(descriptor_fd, "wb") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            if os.name == "nt":
                from sentientos.windows_handle_custody import read_explicit_file
                read_explicit_file(path, max_bytes=1_048_576,
                    require_private_acl=True)
            elif path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
                raise ValueError("typed_prompt_arm_file_not_private")
            file_digests[name] = "sha256:" + hashlib.sha256(content).hexdigest()
        block_report = {
            "block_id": block_id,
            "task_digest": task_digest,
            "target_request_digest": request_digest,
            "scope_classification_digest": classification[
                "classification_digest"],
            "prompt_directory": str(block_dir),
            "arm_file_digests": file_digests,
            "prepadding_token_counts": base_counts,
            "target_prompt_token_count": target_count,
            "tokenizer_backend": ("llama.cpp_server_tokenize_endpoint"
                if tokenizer_url is not None else "llama-tokenize_cli"),
            "tokenizer_service_runtime_identity_attested": (
                False if tokenizer_url is not None else None),
            "tokenizer_service_model_identity_attested": (
                False if tokenizer_url is not None else None),
            "tokenizer_service_identity": tokenizer_identity,
            "tokenizer_service_identity_digest": (digest(tokenizer_identity)
                if tokenizer_identity is not None else None),
            "tokenizer_service_identity_posture": (
                "external_process_snapshot_bound_not_self_authenticated"
                if tokenizer_identity is not None else
                "unattested_external_service" if tokenizer_url is not None else
                "pinned_cli_executable"),
            "arm_count": len(_ARMS),
            "equalized": True,
            "answer_key_read": False,
            "inference_performed": False,
        }
        block_report["block_prompt_digest"] = digest(block_report)
        block_reports.append(block_report)
    report_body = {
        "schema_version": "sentientos.typed_candidate_representation_prompt_preparation:v1",
        "status": "complete_prompts_prepared_token_equalization_pending_independent_audit",
        "preregistration_digest": prereg["preregistration_digest"],
        "response_contract_version": prereg["response_contract_version"],
        "source_packet_digest": packet["packet_digest"],
        "candidate_digest": candidate["candidate_digest"],
        "source_scope_binding_digest": scope_binding["binding_digest"],
        "template_digest": prereg["ollama_template_digest"],
        "tokenizer_backend": ("llama.cpp_server_tokenize_endpoint"
            if tokenizer_url is not None else "llama-tokenize_cli"),
        "tokenizer_service_runtime_identity_attested": (
            False if tokenizer_url is not None else None),
        "tokenizer_service_model_identity_attested": (
            False if tokenizer_url is not None else None),
        "tokenizer_service_identity": tokenizer_identity,
        "tokenizer_service_identity_digest": (digest(tokenizer_identity)
            if tokenizer_identity is not None else None),
        "tokenizer_service_identity_posture": (
            "external_process_snapshot_bound_not_self_authenticated"
            if tokenizer_identity is not None else
            "unattested_external_service" if tokenizer_url is not None else
            "pinned_cli_executable"),
        "block_count": len(block_reports),
        "arm_count": len(_ARMS),
        "prompts_include_answer_keys": False,
        "inference_performed": False,
        "blocks": block_reports,
    }
    report = {**report_body, "preparation_digest": digest(report_body)}
    _write_private(prompt_root / "preparation-report.json", report)
    return {
        "status": report["status"],
        "preparation_digest": report["preparation_digest"],
        "block_count": report["block_count"],
        "arm_count": report["arm_count"],
        "prompt_directories": [row["prompt_directory"]
            for row in block_reports],
        "inference_performed": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort-root", type=Path, required=True)
    parser.add_argument("--packet", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--scope-binding", type=Path, required=True)
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--tokenizer-url", default=None,
        help="reuse an already-running local llama.cpp /tokenize endpoint")
    parser.add_argument("--tokenizer-identity", type=Path,
        dest="tokenizer_service_identity",
        help="externally captured CPU process snapshot for --tokenizer-url")
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--prompt-output-root", type=Path, required=True)
    args = parser.parse_args()
    from work.experience_induction_target_evaluation import (
        _read as _read_tokenizer_identity,
    )
    print(json.dumps(prepare(cohort_root=args.cohort_root,
        packet_path=args.packet, candidate_path=args.candidate,
        scope_binding_path=args.scope_binding,
        tokenizer_path=args.tokenizer, model_path=args.model,
        prompt_output_root=args.prompt_output_root,
        tokenizer_url=args.tokenizer_url,
        tokenizer_identity=(
            _read_tokenizer_identity(args.tokenizer_service_identity)
            if args.tokenizer_service_identity is not None else None)),
        sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
