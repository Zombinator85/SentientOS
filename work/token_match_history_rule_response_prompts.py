"""Token-match and freeze the seven-task history applicability response study.

This is a preparation stage only. It consumes the owner-bound, answer-free
v1 prompt packet, re-verifies each matched-condition prompt, measures the
pinned Hermes tokenizer, and writes a private v2 packet with exact within-task
token parity. It never reads target keys or invokes a model.
"""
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
    MODEL_BLOB_SHA256,
    TOKENIZER_EXE_SHA256,
    _sha256_file,
)
from work.build_guideline_selection_answer_conditions import (
    build_matched_conditions,
    verify_matched_conditions,
)
from work.experience_induction_target_evaluation import (
    _equalize,
    _token_count,
)
from work.negative_guidance_intervention import digest
from work.score_experience_induction_guideline_selection import (
    verify_frozen_selection_protocol,
)


def _read(path: Path, *, maximum: int = 2_000_000) -> Any:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum:
        raise ValueError("history_prompt_source_file_invalid")
    value = json.loads(path.read_text(encoding="utf-8"))
    return value


def _write_new(path: Path, raw: bytes) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _prompt_digest(raw: bytes) -> str:
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _count_with_retry(raw: bytes, *, tokenizer: Path, model: Path,
        temp_dir: Path, tokenizer_url: str | None) -> int:
    for attempt in range(3):
        try:
            return _token_count(raw, tokenizer=tokenizer, model=model,
                temp=temp_dir, tokenizer_url=tokenizer_url)
        except ValueError as exc:
            if (str(exc) != "prompt_audit_tokenizer_failed"
                    or attempt == 2):
                raise
    raise AssertionError("unreachable")


def prepare(*, source_root: Path, tokenizer: Path, model: Path,
        temp_dir: Path, output_root: Path, tokenizer_url: str | None = None,
        tokenizer_pid: int | None = None) -> dict[str, Any]:
    source_root = source_root.resolve(strict=True)
    tokenizer = tokenizer.resolve(strict=True)
    model = model.resolve(strict=True)
    temp_dir = temp_dir.resolve(strict=True)
    if (source_root.is_symlink() or not source_root.is_dir()
            or source_root.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)
            or output_root.exists() or output_root.is_symlink()
            or not temp_dir.is_dir()):
        raise ValueError("history_prompt_private_roots_invalid")
    if (_sha256_file(tokenizer) != TOKENIZER_EXE_SHA256
            or model.stat().st_size != 9_001_753_536
            or _sha256_file(model) != MODEL_BLOB_SHA256):
        raise ValueError("history_prompt_pinned_asset_mismatch")
    if (tokenizer_url is None) != (tokenizer_pid is None):
        raise ValueError("history_prompt_tokenizer_identity_pair_invalid")
    tokenizer_identity = None
    if tokenizer_url is not None:
        from work.run_modular_rule_application_cohort import _tokenizer_identity
        tokenizer_identity = _tokenizer_identity(tokenizer_url, tokenizer_pid)

    old_freeze = _read(source_root / "prompt-freeze.json")
    if (old_freeze.get("schema_version")
            != "sentientos.history_rule_response_prompt_freeze:v1"
            or old_freeze.get("status")
            != "owner_bound_response_conditions_prepared_token_audit_pending"
            or old_freeze.get("target_count") != 7
            or old_freeze.get("planned_unique_model_calls") != 14
            or old_freeze.get("token_counts_measured") is not False
            or old_freeze.get("answer_keys_read") is not False
            or old_freeze.get("target_outputs_read") is not False
            or old_freeze.get("model_inference_performed") is not False
            or old_freeze.get("candidate_authority") is not False
            or old_freeze.get("execution_authority") is not False
            or old_freeze.get("resident_integration") is not False):
        raise ValueError("history_prompt_source_freeze_invalid")

    request_bundle = _read(source_root / "frozen-requests.json")
    roster = _read(source_root / "call-roster.json")
    reference = _read(source_root / "applicability-reference.json")
    requests = request_bundle.get("requests") if isinstance(
        request_bundle, dict) else None
    protocol = verify_frozen_selection_protocol(
        requests=requests, roster=roster, reference=reference)
    if (request_bundle.get("answer_keys_read") is not False
            or request_bundle.get("target_outputs_read") is not False
            or protocol.get("roster_digest") != old_freeze.get("roster_digest")
            or protocol.get("reference_digest")
                != old_freeze.get("applicability_reference_digest")
            or len(requests) != 7):
        raise ValueError("history_prompt_source_roster_mismatch")

    requests_by_id = {row["selector_call_id"]: row for row in requests}
    if len(requests_by_id) != len(requests):
        raise ValueError("history_prompt_duplicate_selector_id")
    task_rows: list[dict[str, Any]] = []
    measured: dict[str, int] = {}
    prepared: list[tuple[dict[str, Any], dict[str, bytes], dict[str, Any]]] = []
    for frozen_task in old_freeze.get("tasks", []):
        selector_id = frozen_task.get("selector_call_id")
        request = requests_by_id.get(selector_id)
        if not isinstance(request, dict):
            raise ValueError("history_prompt_task_request_missing")
        prefix_name = frozen_task["task_digest"].removeprefix("sha256:")[:12]
        condition_file = source_root / f"{prefix_name}-conditions.json"
        verification_file = source_root / f"{prefix_name}-conditions-verification.json"
        selection_file = source_root / f"{prefix_name}-selection-output.json"
        conditions_record = _read(condition_file)
        verification = _read(verification_file)
        selection_record = _read(selection_file)
        if selection_record.get("source") != "history_applicability_certificate":
            raise ValueError("history_prompt_selection_source_invalid")
        selection_output = selection_record.get("raw_output")
        if not isinstance(selection_output, str):
            raise ValueError("history_prompt_selection_output_invalid")
        common_prefix = (source_root / "prompts"
            / f"{selector_id}-common_prefix.txt").read_bytes()
        common_suffix = (source_root / "prompts"
            / f"{selector_id}-common_suffix.txt").read_bytes()
        bases, receipt = build_matched_conditions(
            requests=requests, roster=roster,
            applicability_reference=reference, request=request,
            raw_selector_output=selection_output,
            common_prefix=common_prefix, common_suffix=common_suffix)
        if (conditions_record.get("conditions_digest")
                != receipt.get("conditions_digest")
                or conditions_record.get("prompt_digests")
                    != receipt.get("prompt_digests")
                or verification.get("status")
                    != "matched_guideline_condition_prompts_reverified"
                or verification.get("conditions_digest")
                    != receipt.get("conditions_digest")
                or verification.get("prompt_digests")
                    != receipt.get("prompt_digests")
                or verification.get("answer_keys_opened") is not False
                or verification.get("target_outcomes_opened") is not False
                or verification.get("model_inference_performed") is not False):
            raise ValueError("history_prompt_condition_receipt_invalid")
        verify_matched_conditions(prompts=bases, receipt=receipt,
            requests=requests, roster=roster,
            applicability_reference=reference, request=request,
            raw_selector_output=selection_output,
            common_prefix=common_prefix, common_suffix=common_suffix)
        for condition, raw in bases.items():
            if _prompt_digest(raw) != frozen_task["prompt_digests"].get(condition):
                raise ValueError("history_prompt_base_digest_mismatch")
            existing = (source_root / "prompts"
                / f"{selector_id}-{condition}.txt").read_bytes()
            if existing != raw:
                raise ValueError("history_prompt_source_body_mismatch")

        for attempt in range(3):
            try:
                equalized, base_counts = _equalize(bases, tokenizer=tokenizer,
                    model=model, temp=temp_dir,
                    tokenizer_url=tokenizer_url)
                break
            except ValueError as exc:
                if (str(exc) != "prompt_audit_tokenizer_failed"
                        or attempt == 2):
                    raise
        padding: dict[str, bytes] = {}
        for condition, raw in bases.items():
            matched = equalized[condition]
            if not matched.startswith(raw):
                raise ValueError("history_prompt_padding_not_suffix")
            padding[condition] = matched[len(raw):]
        rebuilt, padded_receipt = build_matched_conditions(
            requests=requests, roster=roster,
            applicability_reference=reference, request=request,
            raw_selector_output=selection_output,
            common_prefix=common_prefix, common_suffix=common_suffix,
            neutral_padding_by_condition=padding)
        if rebuilt != equalized:
            raise ValueError("history_prompt_padded_rebuild_mismatch")
        verify_matched_conditions(prompts=rebuilt, receipt=padded_receipt,
            requests=requests, roster=roster,
            applicability_reference=reference, request=request,
            raw_selector_output=selection_output,
            common_prefix=common_prefix, common_suffix=common_suffix,
            neutral_padding_by_condition=padding)
        token_counts = _count_values(rebuilt, tokenizer, model, temp_dir,
            tokenizer_url)
        if (len(set(token_counts.values())) != 1
                or next(iter(token_counts.values()))
                    != max(base_counts.values())):
            raise ValueError("history_prompt_within_task_token_parity_failed")
        for condition, raw in rebuilt.items():
            measured[_prompt_digest(raw)] = token_counts[condition]
        task_rows.append({
            **frozen_task,
            "conditions_digest": padded_receipt["conditions_digest"],
            "padding_digests": {name: _prompt_digest(value)
                for name, value in padding.items()},
            "padding_byte_counts": {name: len(value)
                for name, value in padding.items()},
            "prepadding_token_counts": base_counts,
            "token_counts": token_counts,
            "prompt_digests": {name: _prompt_digest(value)
                for name, value in rebuilt.items()},
            "rendered_prompt_digests": {
                name: _rendered_digest(value)
                for name, value in rebuilt.items()},
        })
        prepared.append((frozen_task, rebuilt, padded_receipt))

    if len(task_rows) != 7 or len(measured) != 14:
        raise ValueError("history_prompt_unique_roster_invalid")
    if tokenizer_identity is not None:
        from work.run_modular_rule_application_cohort import _tokenizer_identity
        if _tokenizer_identity(tokenizer_url, tokenizer_pid) != tokenizer_identity:
            raise ValueError("history_prompt_tokenizer_process_changed")
    for _frozen_task, prompts, _receipt in prepared:
        selected = _prompt_digest(prompts["selected_guidelines"])
        if selected not in {
                _prompt_digest(prompts["no_guidelines"]),
                _prompt_digest(prompts["all_guidelines"])}:
            raise ValueError("history_prompt_selected_alias_unexpected")
    token_counts_by_selector = {
        row["selector_call_id"]: row["token_counts"] for row in task_rows}

    # All token work and source verification finish before any new output is
    # created, so a transient tokenizer failure leaves the source packet intact.
    output_root.mkdir(parents=True, mode=0o700)
    os.chmod(output_root, 0o700)
    prompt_root = output_root / "prompts"
    prompt_root.mkdir(mode=0o700)
    os.chmod(prompt_root, 0o700)
    source_evidence = output_root / "source-evidence"
    source_evidence.mkdir(mode=0o700)
    os.chmod(source_evidence, 0o700)
    for item in sorted(source_root.iterdir(), key=lambda p: p.name):
        if item.is_file() and item.suffix == ".json" and not item.is_symlink():
            _write_new(source_evidence / item.name, item.read_bytes())
    calls: list[dict[str, Any]] = []
    aliases: list[dict[str, str]] = []
    for frozen_task, prompts, receipt in prepared:
        selector_id = frozen_task["selector_call_id"]
        for condition in ("no_guidelines", "all_guidelines",
                "selected_guidelines"):
            raw = prompts[condition]
            name = f"{selector_id}-{condition}.txt"
            _write_new(prompt_root / name, raw)
            if condition == "selected_guidelines":
                selected_digest = _prompt_digest(raw)
                matched = next((row for row in calls
                    if row["selector_call_id"] == selector_id
                    and row["prompt_sha256"] == selected_digest), None)
                if matched is None:
                    raise ValueError("history_prompt_selected_alias_missing")
                aliases.append({"selector_call_id": selector_id,
                    "condition": condition,
                    "equivalent_to": matched["condition"],
                    "prompt_sha256": selected_digest})
                continue
            calls.append({
                "sequence": len(calls) + 1,
                "selector_call_id": selector_id,
                "task_digest": frozen_task["task_digest"],
                "condition": condition,
                "prompt_file": name,
                "prompt_sha256": _prompt_digest(raw),
                "rendered_prompt_sha256": _rendered_digest(raw),
                "prompt_tokens": token_counts_by_selector[selector_id][condition],
                "conditions_digest": receipt["conditions_digest"],
                "request_digest": requests_by_id[selector_id]["request_digest"],
                "answer_key_included": False,
            })

    body = {
        "schema_version": "sentientos.history_rule_response_prompt_freeze:v2",
        "status": "owner_bound_response_conditions_token_matched_frozen_before_inference",
        "source_prompt_freeze_sha256": _prompt_digest(
            (source_root / "prompt-freeze.json").read_bytes()),
        "source_plan_digest": old_freeze["plan_digest"],
        "source_roster_digest": protocol["roster_digest"],
        "applicability_reference_digest": protocol["reference_digest"],
        "candidate_digest": old_freeze["source_candidate_digest"],
        "cohort_manifest_digest": old_freeze["cohort_manifest_digest"],
        "task_count": 7,
        "planned_unique_model_calls": 14,
        "conditions": ["no_guidelines", "all_guidelines"],
        "selected_condition_aliases": aliases,
        "calls": calls,
        "tasks": task_rows,
        "common_input_token_count_by_task": {
            row["selector_call_id"]: row["token_counts"]["no_guidelines"]
            for row in task_rows},
        "tokenizer": {
            "backend": ("ollama_bundled_llama_cpp_server_cpu_endpoint"
                if tokenizer_url is not None else "pinned_llama_cpp_cli"),
            "build": "llama.cpp b13016 Windows x64 CPU",
            "executable_sha256": TOKENIZER_EXE_SHA256,
            "model_blob_sha256": MODEL_BLOB_SHA256,
            "template_digest": "sha256:" + HERMES_OLLAMA_TEMPLATE_SHA256,
            "gpu_used": False,
            "service_identity": tokenizer_identity,
        },
        "generation_reserve_tokens": 2048,
        "model_context_tokens": 8192,
        "token_counts_measured": True,
        "answer_keys_read": False,
        "target_outputs_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    body["prompt_freeze_digest"] = digest(body)
    _write_new(output_root / "prompt-freeze.json",
        _canonical(body) + b"\n")
    if (output_root.stat().st_mode & 0o077
            or prompt_root.stat().st_mode & 0o077
            or source_evidence.stat().st_mode & 0o077):
        raise ValueError("history_prompt_output_permissions_invalid")
    return {"status": body["status"],
        "prompt_freeze_digest": body["prompt_freeze_digest"],
        "task_count": 7, "unique_prompt_count": len(measured),
        "planned_unique_model_calls": len(calls),
        "token_counts": body["common_input_token_count_by_task"],
        "answer_keys_read": False, "model_inference_performed": False,
        "output_root": str(output_root.resolve(strict=True))}


def _rendered_digest(raw: bytes) -> str:
    return _prompt_digest(_render_pinned(raw))


def _render_pinned(raw: bytes) -> bytes:
    from work.audit_token_matched_representation_prompts import (
        _render_pinned_hermes_prompt,
    )
    return _render_pinned_hermes_prompt(
        template_digest="sha256:" + HERMES_OLLAMA_TEMPLATE_SHA256,
        system_content=b"", user_content=raw)


def _count_values(prompts: dict[str, bytes], tokenizer: Path, model: Path,
        temp_dir: Path, tokenizer_url: str | None) -> dict[str, int]:
    return {name: _count_with_retry(raw, tokenizer=tokenizer, model=model,
        temp_dir=temp_dir, tokenizer_url=tokenizer_url)
        for name, raw in prompts.items()}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--temp-dir", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--tokenizer-url", default=None,
        help=("reuse a resident CPU llama.cpp /tokenize endpoint; without "
            "this option the tokenizer CLI starts a process for each count"))
    parser.add_argument("--tokenizer-pid", type=int)
    args = parser.parse_args()
    result = prepare(source_root=args.source_root, tokenizer=args.tokenizer,
        model=args.model, temp_dir=args.temp_dir, output_root=args.output_root,
        tokenizer_url=args.tokenizer_url, tokenizer_pid=args.tokenizer_pid)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
