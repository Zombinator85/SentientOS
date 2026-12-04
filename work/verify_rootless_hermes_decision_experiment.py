#!/usr/bin/env python3
"""Independently verify receipt and outcome bindings for one private cognition cycle.

The report intentionally excludes prompts, raw answers, task details, and local paths.
It validates recorded bindings; it does not establish answer correctness or causality.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any, Mapping


_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_LEGACY_KEYS = (
    "request", "status", "reason_codes", "output_digest", "output_size_bytes",
    "generation_config", "admission_decision_ref", "purpose", "output_truncated",
    "fallback_occurred", "effects",
)
_FORBIDDEN_EFFECTS = ("provider_network", "tool", "memory", "action", "adoption",
                     "repository_mutation")


class VerificationError(ValueError):
    pass


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")


def _digest(value: Any) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def _read_json(path: Path) -> Any:
    if path.is_symlink() or not path.is_file():
        raise VerificationError("unsafe_or_missing_json_file")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise VerificationError("invalid_json_file") from exc


def _receipt_semantic_payload(receipt: Mapping[str, Any]) -> dict[str, Any]:
    schema = receipt.get("schema_version")
    if schema is None:
        return {key: receipt.get(key) for key in _LEGACY_KEYS}
    if schema not in {
        "sentientos.local_model_invocation_receipt:v2",
        "sentientos.local_model_invocation_receipt:v3",
    }:
        raise VerificationError("unsupported_receipt_schema")
    keys = ("schema_version", *_LEGACY_KEYS, "observed_at")
    semantic = {key: receipt.get(key) for key in keys}
    if schema.endswith(":v3"):
        semantic["backend_completion"] = receipt.get("backend_completion")
    return semantic


def _verify_receipt(receipt: Mapping[str, Any], expected_id: str) -> None:
    semantic = _receipt_semantic_payload(receipt)
    digest = _digest(semantic)
    if receipt.get("receipt_digest") != digest:
        raise VerificationError("receipt_digest_mismatch")
    if expected_id != "lmrec-" + digest[:24] or receipt.get("receipt_id") != expected_id:
        raise VerificationError("receipt_id_mismatch")
    request = receipt.get("request")
    if not isinstance(request, Mapping) or not _HEX64.fullmatch(
            str(request.get("prompt_digest", ""))):
        raise VerificationError("receipt_prompt_binding_invalid")
    output_digest = receipt.get("output_digest")
    if output_digest is not None and not _HEX64.fullmatch(str(output_digest)):
        raise VerificationError("receipt_output_binding_invalid")
    effects = receipt.get("effects")
    if not isinstance(effects, Mapping) or any(bool(effects.get(key))
            for key in _FORBIDDEN_EFFECTS):
        raise VerificationError("receipt_effect_posture_invalid")
    if receipt.get("fallback_occurred") is True or receipt.get("output_truncated") is True:
        raise VerificationError("receipt_fallback_or_truncation_present")
    allocation = receipt.get("resource_allocation_digest")
    attempt = receipt.get("resource_attempt_id")
    consumption = receipt.get("resource_consumption_receipt_digests") or []
    if allocation is not None or attempt is not None or consumption:
        if not isinstance(allocation, str) or not isinstance(attempt, str) or not consumption:
            raise VerificationError("receipt_resource_linkage_incomplete")
        linkage = {
            "receipt_digest": receipt.get("receipt_digest"),
            "allocation_digest": allocation,
            "attempt_id": attempt,
            "consumption_receipt_digests": tuple(consumption),
        }
        if receipt.get("resource_linkage_digest") != _digest(linkage):
            raise VerificationError("receipt_resource_linkage_mismatch")


def _walk(value: Any):
    if isinstance(value, Mapping):
        yield value
        for child in value.values():
            yield from _walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk(child)


def verify(run_root: Path) -> dict[str, Any]:
    if run_root.is_symlink() or not run_root.is_dir():
        raise VerificationError("run_root_invalid")
    root = run_root.resolve(strict=True)
    if not root.is_dir():
        raise VerificationError("run_root_invalid")
    result = _read_json(root / "cycle-result.json")
    if not isinstance(result, Mapping):
        raise VerificationError("cycle_result_invalid")
    if result.get("status") not in {"complete", "completed"}:
        raise VerificationError("cycle_result_not_complete")
    if result.get("causal_or_learning_claim_made") is True:
        raise VerificationError("unsupported_claim_present")

    receipt_dir = root / "inference-custody" / "receipts"
    if receipt_dir.is_symlink() or not receipt_dir.is_dir():
        raise VerificationError("receipt_directory_missing_or_unsafe")
    receipts: dict[str, Mapping[str, Any]] = {}
    for path in sorted(receipt_dir.glob("lmrec-*.json")):
        payload = _read_json(path)
        if not isinstance(payload, Mapping):
            raise VerificationError("receipt_payload_invalid")
        receipt_id = payload.get("receipt_id")
        if not isinstance(receipt_id, str) or path.stem != receipt_id:
            raise VerificationError("receipt_filename_binding_mismatch")
        if receipt_id in receipts:
            raise VerificationError("duplicate_receipt_id")
        _verify_receipt(payload, receipt_id)
        receipts[receipt_id] = payload

    bindings: dict[str, str] = {}
    cited = 0
    for node in _walk(result):
        receipt_id = node.get("inference_receipt_id")
        if receipt_id is None:
            continue
        cited += 1
        receipt_digest = node.get("inference_receipt_digest")
        if (not isinstance(receipt_id, str) or receipt_id not in receipts
                or receipt_digest != receipts[receipt_id].get("receipt_digest")):
            raise VerificationError("result_receipt_reference_mismatch")
        prior = bindings.setdefault(receipt_id, receipt_digest)
        if prior != receipt_digest:
            raise VerificationError("conflicting_receipt_reference")
        receipt = receipts[receipt_id]
        request = receipt["request"]
        if node.get("prompt_digest") is not None and (
                node.get("prompt_digest") != request.get("prompt_digest")):
            raise VerificationError("result_prompt_digest_mismatch")
        if node.get("output_digest") is not None and (
                node.get("output_digest") != receipt.get("output_digest")):
            raise VerificationError("result_output_digest_mismatch")
        if node.get("generation_config") is not None and (
                node.get("generation_config") != receipt.get("generation_config")):
            raise VerificationError("result_generation_config_mismatch")
        model_identity = node.get("active_model_identity")
        if model_identity is not None and model_identity != request.get("active_model_identity"):
            raise VerificationError("result_model_identity_mismatch")
        response_digest = node.get("response_digest")
        response = node.get("validated_response", node.get("response"))
        if isinstance(response_digest, str) and isinstance(response, str):
            actual = _digest({"text": response})
            if response_digest != actual:
                raise VerificationError("result_response_digest_mismatch")

    if cited == 0:
        raise VerificationError("no_receipt_references_found")

    recall = result.get("historical_companion_recall")
    if isinstance(recall, Mapping):
        history = recall.get("history_record_ids", [])
        retrieved = recall.get("prior_record_ids", [])
        if not isinstance(history, list) or not isinstance(retrieved, list):
            raise VerificationError("history_citation_shape_invalid")
        history_bound = bool(history) and set(history).issubset(set(retrieved))
        reports_past_idle = recall.get("reports_past_idle") is True
        demonstrated = reports_past_idle and history_bound and (
            recall.get("response_lineage_verified") is True)
        if recall.get("history_citation_bound") is not history_bound:
            raise VerificationError("history_citation_classification_mismatch")
        if recall.get("demonstrated_history_use") is not demonstrated:
            raise VerificationError("history_use_classification_mismatch")

    dispositions = Counter()
    intervention = result.get("later_companion_decision_intervention")
    conditions = intervention.get("conditions", []) if isinstance(intervention, Mapping) else []
    for condition in conditions if isinstance(conditions, list) else []:
        if isinstance(condition, Mapping):
            disposition = condition.get("disposition")
            if isinstance(disposition, str):
                dispositions[disposition] += 1

    return {
        "status": "verified",
        "run_id": result.get("run_id"),
        "receipt_files_verified": len(receipts),
        "result_receipt_references_verified": cited,
        "unique_result_receipts_bound": len(bindings),
        "intervention_conditions": sum(dispositions.values()),
        "intervention_dispositions": dict(sorted(dispositions.items())),
        "history_citation_bound": (
            recall.get("history_citation_bound") if isinstance(recall, Mapping) else None),
        "history_use_demonstrated": (
            recall.get("demonstrated_history_use") if isinstance(recall, Mapping) else None),
        "interpretation_limit": "recorded bindings only; no answer-correctness or causal claim",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", required=True, type=Path)
    args = parser.parse_args()
    try:
        report = verify(args.run_root)
    except (OSError, VerificationError) as exc:
        code = str(exc) if isinstance(exc, VerificationError) else "verification_io_error"
        print(json.dumps({"status": "failed_closed", "reason": code}, sort_keys=True))
        return 2
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
