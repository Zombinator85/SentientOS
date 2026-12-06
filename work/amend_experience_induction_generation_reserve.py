"""Rebind a frozen prompt audit to a larger generation reserve.

The prompt token counts are carried forward only after every rendered prompt
byte digest is recomputed against the frozen method packets. The tokenizer is
not rerun because the prompt bytes do not change.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from work.audit_token_matched_experience_induction_packets import (
    _METHODS_REQUIRED,
    _read_method_packets,
    _verify_packet,
)
from work.audit_token_matched_representation_prompts import (
    _verify_private_directory,
    _render_pinned_hermes_prompt,
    _write_private_report,
)
from work.negative_guidance_intervention import digest


def amend(*, packet_dir: Path, parent_audit_path: Path,
        output_path: Path, generation_reserve_tokens: int) -> dict[str, Any]:
    if type(generation_reserve_tokens) is not int or generation_reserve_tokens <= 0:
        raise ValueError("generation_reserve_invalid")
    if parent_audit_path.is_symlink() or not parent_audit_path.is_file():
        raise ValueError("parent_audit_file_invalid")
    parent = json.loads(parent_audit_path.read_text(encoding="utf-8"))
    body = dict(parent)
    parent_digest = body.pop("audit_digest", None)
    if (not isinstance(parent, dict)
            or parent.get("schema_version")
                != "sentientos.experience_induction_prompt_audit:v1"
            or parent.get("status")
                != "same_source_and_pinned_prompt_token_parity_verified"
            or not isinstance(parent_digest, str)
            or digest(body) != parent_digest
            or parent.get("inference_performed") is not False
            or parent.get("authority") is not False
            or parent.get("resident_integration") is not False
            or parent.get("target_probes_included") is not False
            or parent.get("answer_keys_included") is not False):
        raise ValueError("parent_audit_binding_invalid")
    context = parent.get("model_context_tokens")
    input_count = parent.get("common_input_token_count")
    prior_reserve = parent.get("generation_reserve_tokens")
    if (type(context) is not int or type(input_count) is not int
            or type(prior_reserve) is not int
            or generation_reserve_tokens <= prior_reserve
            or input_count + generation_reserve_tokens > context):
        raise ValueError("generation_reserve_exceeds_frozen_context")

    packets = _read_method_packets(packet_dir)
    rows = parent.get("methods")
    if not isinstance(rows, list) or len(rows) != len(_METHODS_REQUIRED):
        raise ValueError("parent_audit_method_set_invalid")
    audit_rows = {row.get("method"): row for row in rows
        if isinstance(row, dict)}
    if set(audit_rows) != _METHODS_REQUIRED or set(packets) != _METHODS_REQUIRED:
        raise ValueError("parent_audit_method_set_invalid")
    for method, packet in packets.items():
        _source, encoded_request = _verify_packet(packet, method=method)
        prompt = _render_pinned_hermes_prompt(
            template_digest=parent.get("template_digest"),
            system_content=b"", user_content=encoded_request)
        row = audit_rows[method]
        if (row.get("prompt_digest") !=
                "sha256:" + hashlib.sha256(prompt).hexdigest()
                or row.get("prompt_utf8_bytes") != len(prompt)
                or row.get("token_count") != input_count):
            raise ValueError("frozen_prompt_bytes_changed")
        if packet.get("source_packet_digest") != parent.get(
                "source_packet_digest"):
            raise ValueError("frozen_source_packet_changed")

    output_path = output_path.absolute()
    if output_path.exists() or output_path.is_symlink():
        raise ValueError("amended_audit_output_must_be_new")
    _verify_private_directory(output_path.parent)
    body["generation_reserve_tokens"] = generation_reserve_tokens
    body["generation_reserve_amendment"] = {
        "schema_version": "sentientos.experience_induction_reserve_amendment:v1",
        "parent_audit_digest": parent_digest,
        "prior_generation_reserve_tokens": prior_reserve,
        "new_generation_reserve_tokens": generation_reserve_tokens,
        "reason": "prior_outputs_truncated_and_structured_output_schema_added",
        "prompt_bytes_unchanged": True,
        "prompt_byte_digests_reverified": True,
        "input_token_counts_carried_forward": True,
        "tokenizer_rerun": False,
        "target_material_included": False,
    }
    amended = {**body, "audit_digest": digest(body)}
    _write_private_report(output_path, amended)
    return {
        "status": "generation_reserve_amended_with_prompt_identity_preserved",
        "parent_audit_digest": parent_digest,
        "audit_digest": amended["audit_digest"],
        "common_input_token_count": input_count,
        "prior_generation_reserve_tokens": prior_reserve,
        "generation_reserve_tokens": generation_reserve_tokens,
        "model_context_tokens": context,
        "prompt_byte_digests_reverified": True,
        "tokenizer_rerun": False,
        "output_path": str(output_path),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packet-dir", type=Path, required=True)
    parser.add_argument("--parent-audit", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--generation-reserve-tokens", type=int, required=True)
    args = parser.parse_args()
    try:
        report = amend(packet_dir=args.packet_dir,
            parent_audit_path=args.parent_audit, output_path=args.output,
            generation_reserve_tokens=args.generation_reserve_tokens)
    except (OSError, TypeError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
