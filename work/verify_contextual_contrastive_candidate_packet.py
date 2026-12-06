"""Verify a contextual induction packet without opening target answers."""
from __future__ import annotations

import argparse
import hashlib
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from work.contrastive_candidate_induction import (
    _PACKET_SCHEMA_V5,
    digest,
)
from work.registered_task_family_context import (
    verify_registered_task_family_context,
)
from work.verify_contrastive_candidate_packet_rebinding import (
    _read_json,
    _semantic_digest,
    _verify_packet,
)


def _canonical_request(packet: dict[str, Any]) -> bytes:
    return json.dumps(packet["request"], ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def verify_contextual_packet(*, prior_packet_path: Path, prior_prompt_path: Path,
        packet_path: Path, context_path: Path, rebinding_path: Path, prompt_path: Path,
        token_audit_path: Path) -> dict[str, Any]:
    prior = _read_json(prior_packet_path)
    packet = _read_json(packet_path)
    context_sidecar = _read_json(context_path)
    rebinding = _read_json(rebinding_path)
    token_audit = _read_json(token_audit_path)
    _verify_packet(prior,
        "sentientos.contrastive_candidate_induction_packet:v4")
    _verify_packet(packet, _PACKET_SCHEMA_V5)

    if (prior.get("source_cases") != packet.get("source_cases")
            or prior.get("source_cases_digest") != packet.get("source_cases_digest")
            or prior.get("task_family_id") != packet.get("task_family_id")):
        raise ValueError("contextual_packet_source_binding_invalid")
    context = packet["applicability_context"]
    verify_registered_task_family_context(context,
        expected_task_family_id=packet["task_family_id"])
    if context_sidecar != context:
        raise ValueError("context_sidecar_packet_mismatch")

    rebinding_digest = _semantic_digest(rebinding, "rebinding_digest")
    expected_rebinding = {
        "schema_version": "sentientos.contrastive_candidate_context_rebinding:v1",
        "prior_packet_digest": prior["packet_digest"],
        "new_packet_digest": packet["packet_digest"],
        "context_digest": context["context_digest"],
        "source_cases_digest": packet["source_cases_digest"],
        "source_case_count": len(packet["source_cases"]),
        "bindings_verified": {
            "prior_v4_packet_digest_recomputes": True,
            "new_v5_packet_digest_recomputes": True,
            "registered_context_matches": True,
            "source_cases_unchanged": True,
        },
        "answer_keys_included": False,
        "source_answer_values_included": True,
        "target_answer_values_included": False,
        "held_out_material_included": False,
        "target_probe_values_included": False,
        "model_inference_performed": False,
    }
    if {key: value for key, value in rebinding.items()
            if key != "rebinding_digest"} != expected_rebinding:
        raise ValueError("context_rebinding_fields_mismatch")

    prior_prompt = prior_prompt_path.read_bytes()
    prompt = prompt_path.read_bytes()
    old_request = _canonical_request(prior)
    new_request = _canonical_request(packet)
    if (prior_prompt.count(old_request) != 1 or prompt.count(new_request) != 1):
        raise ValueError("context_prompt_request_missing_or_duplicated")
    old_prefix, old_suffix = prior_prompt.split(old_request)
    new_prefix, new_suffix = prompt.split(new_request)
    if old_prefix != new_prefix or old_suffix != new_suffix:
        raise ValueError("context_prompt_template_changed")

    prompt_digest = "sha256:" + hashlib.sha256(prompt).hexdigest()
    _semantic_digest(token_audit, "audit_digest")
    tokenizer_options = token_audit.get("tokenizer_options")
    if not isinstance(tokenizer_options, Mapping):
        raise ValueError("context_tokenizer_options_invalid")
    if (token_audit.get("schema_version") !=
            "sentientos.contrastive_candidate_prompt_token_audit:v2"
            or token_audit.get("packet_digest") != packet["packet_digest"]
            or token_audit.get("request_digest") != packet["request_digest"]
            or token_audit.get("request_utf8_bytes") != packet["request_utf8_bytes"]
            or token_audit.get("prompt_digest") != prompt_digest
            or token_audit.get("prompt_utf8_bytes") != len(prompt)
            or token_audit.get("answer_keys_included") is not False
            or token_audit.get("held_out_material_included") is not False
            or token_audit.get("inference_performed") is not False
            or token_audit.get("model_tag") != "sentientos-hermes4:14b-q4km"
            or token_audit.get("model_blob_digest") !=
                "sha256:7ad9be1e446e3da0c149fdf55284c90be666d3e13c6e2581587853f4f9538073"
            or token_audit.get("model_blob_size") != 9001753536
            or token_audit.get("ollama_template_digest") !=
                "sha256:13584952422bdecb614b2071ce16c7e4fa90b37c89d7b99fec2c206d690c4292"
            or token_audit.get("tokenizer_build") !=
                "llama.cpp b13016 Windows x64 CPU"
            or token_audit.get("tokenizer_archive_digest") !=
                "sha256:7e207a3cc9308f053f217bbf8b4f073625cff47bc48a54e6cf1132afb2a892aa"
            or token_audit.get("prompt_template") !=
                "exact local Ollama template rendered with no system message"
            or type(tokenizer_options.get("threads")) is not int
            or tokenizer_options.get("threads") != 1
            or tokenizer_options.get("cuda_visible_devices") != ""
            or tokenizer_options.get("parse_special") is not True
            or tokenizer_options.get("add_bos") != "model_default"
            or type(token_audit.get("token_count")) is not int
            or type(token_audit.get("model_context_tokens")) is not int
            or token_audit.get("model_context_tokens") != 4096
            or token_audit["token_count"] > token_audit["model_context_tokens"]):
        raise ValueError("context_token_audit_binding_invalid")

    return {
        "status": "contextual_packet_bindings_verified",
        "prior_packet_digest": prior["packet_digest"],
        "packet_digest": packet["packet_digest"],
        "source_cases_digest": packet["source_cases_digest"],
        "context_digest": context["context_digest"],
        "rebinding_digest": rebinding_digest,
        "prompt_digest": prompt_digest,
        "source_case_count": len(packet["source_cases"]),
        "token_count": token_audit["token_count"],
        "model_context_tokens": token_audit["model_context_tokens"],
        "source_answer_values_included": True,
        "target_answer_values_included": False,
        "model_inference_performed": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prior-packet", type=Path, required=True)
    parser.add_argument("--prior-prompt", type=Path, required=True)
    parser.add_argument("--packet", type=Path, required=True)
    parser.add_argument("--context", type=Path, required=True)
    parser.add_argument("--rebinding", type=Path, required=True)
    parser.add_argument("--prompt", type=Path, required=True)
    parser.add_argument("--token-audit", type=Path, required=True)
    args = parser.parse_args()
    result = verify_contextual_packet(
        prior_packet_path=args.prior_packet,
        prior_prompt_path=args.prior_prompt,
        packet_path=args.packet,
        context_path=args.context,
        rebinding_path=args.rebinding,
        prompt_path=args.prompt,
        token_audit_path=args.token_audit,
    )
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
