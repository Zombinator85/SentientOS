"""Supersede an unexecuted pilot freeze after a prompt-arm name mismatch."""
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

from work.contrastive_candidate_induction import digest


_OLD_ARM = "full_typed_candidate"
_NEW_ARM = "full_typed"
_MODEL_TAG = "hf.co/bartowski/NousResearch_Hermes-4-14B-GGUF:Q4_K_M"
_MODEL_BLOB_DIGEST = (
    "sha256:7ad9be1e446e3da0c149fdf55284c90be666d3e13c6e2581587853f4f9538073")
_TEMPLATE_DIGEST = (
    "sha256:2d54db2b9bb29ce7db54fea63a891f5859603813c555b1f88b5e0994652897f9")


def _read(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 1_000_000:
        raise ValueError("typed_pilot_supersession_file_invalid")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("typed_pilot_supersession_json_invalid")
    return value


def _private_directory(path: Path) -> Path:
    if path.exists() or path.is_symlink():
        raise ValueError("typed_pilot_supersession_output_must_be_new")
    path.mkdir(mode=0o700)
    os.chmod(path, 0o700)
    if path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise ValueError("typed_pilot_supersession_directory_not_private")
    return path


def _write(path: Path, value: Any) -> str:
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    if path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        path.unlink(missing_ok=True)
        raise ValueError("typed_pilot_supersession_file_not_private")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def supersede(*, source_root: Path, output_root: Path,
        model_tag: str = _MODEL_TAG,
        model_blob_digest: str = _MODEL_BLOB_DIGEST,
        template_digest: str = _TEMPLATE_DIGEST) -> dict[str, Any]:
    if (source_root.is_symlink() or not source_root.is_dir()
            or source_root.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
        raise ValueError("typed_pilot_supersession_source_not_private")
    prereg = _read(source_root / "preregistration.json")
    receipt = _read(source_root / "freeze-receipt.json")
    prereg_body = dict(prereg)
    prior_digest = prereg_body.pop("preregistration_digest", None)
    if (prereg.get("schema_version") !=
            "sentientos.typed_candidate_representation_preregistration:v1"
            or prereg.get("status") not in {
                "single_family_pilot_frozen_prompts_not_yet_audited",
                "single_family_pilot_superseding_preinference_arm_name_repair",
                "single_family_pilot_superseding_preinference_contract_rebind",
            }
            or prereg.get("inference_performed") is not False
            or prereg.get("block_count") != 5
            or receipt.get("inference_performed") is not False
            or receipt.get("preregistration_digest") != prior_digest
            or prior_digest != digest(prereg_body)
            or not ({_OLD_ARM, _NEW_ARM}.intersection(
                prereg.get("arm_names", [])))
            or (set(prereg.get("arm_names", [])) - {_OLD_ARM, _NEW_ARM}
                != {"no_history", "raw_experience", "sham_memory",
                    "proposition", "prescription", "conditional_prescription"})
            or not isinstance(model_tag, str) or not model_tag
            or len(model_tag) > 128
            or model_blob_digest != _MODEL_BLOB_DIGEST
            or template_digest != _TEMPLATE_DIGEST):
        raise ValueError("typed_pilot_supersession_source_state_invalid")
    if any((source_root / name).exists() for name in (
            "prompt-audit.json", "run-receipt.json", "target-score.json")):
        raise ValueError("typed_pilot_supersession_source_was_exposed")
    expected_entries = {"preregistration.json", "freeze-receipt.json",
        "target-requests", "scoring-keys"}
    if {path.name for path in source_root.iterdir()} != expected_entries:
        raise ValueError("typed_pilot_supersession_unexpected_source_artifact")

    requests_out = _private_directory(output_root / "target-requests")
    keys_out = _private_directory(output_root / "scoring-keys")
    blocks: list[dict[str, Any]] = []
    for index, prior_row in enumerate(prereg["blocks"], start=1):
        suffix = f"{index:02d}"
        request = _read(source_root / "target-requests" / f"block-{suffix}.json")
        key = _read(source_root / "scoring-keys" / f"block-{suffix}.json")
        request_digest = request.pop("request_digest", None)
        if (request_digest != prior_row.get("request_digest")
                or digest(request) != request_digest
                or request.get("answer_keys_included") is not False
                or request.get("task_descriptor", {}).get("task_digest") !=
                    prior_row.get("task_digest")
                or key.get("request_digest") != request_digest
                or key.get("task_digest") != prior_row.get("task_digest")
                or len(key.get("expected_probe_outputs", [])) != 12
                or key.get("probe_inputs") != request.get(
                    "task_descriptor", {}).get("probe_inputs")):
            raise ValueError("typed_pilot_supersession_block_binding_invalid")
        request["request_digest"] = request_digest
        request_hash = _write(requests_out / f"block-{suffix}.json", request)
        key_hash = _write(keys_out / f"block-{suffix}.json", key)
        if (request_hash != prior_row.get("request_file_digest")
                or key_hash != prior_row.get("scoring_key_file_digest")):
            raise ValueError("typed_pilot_supersession_copied_artifact_changed")
        row = dict(prior_row)
        row["arm_order"] = [_NEW_ARM if arm == _OLD_ARM else arm
            for arm in prior_row["arm_order"]]
        blocks.append(row)

    arm_names = [_NEW_ARM if arm == _OLD_ARM else arm
        for arm in prereg["arm_names"]]
    prior_chain = list(prereg.get("superseded_preregistration_history", []))
    prior_chain.append(prior_digest)
    if isinstance(prereg.get("supersedes_preregistration_digest"), str):
        prior_chain.extend([prereg["supersedes_preregistration_digest"]])
    body = dict(prereg_body)
    body.update({
        "status": "single_family_pilot_superseding_preinference_contract_rebind",
        "arm_names": arm_names,
        "blocks": blocks,
        "supersedes_preregistration_digest": prior_digest,
        "superseded_preregistration_history": list(dict.fromkeys(prior_chain)),
        "model_tag": model_tag,
        "model_blob_digest": model_blob_digest,
        "ollama_template_digest": template_digest,
        "supersession_reason": (
            "preinference_contract_rebound_to_existing_arm_name_and_live_"
            "ollama_model_template_identity"),
        "supersession_posture": (
            "same_unexposed_targets_and_keys_rebound_before_prompt_creation"),
    })
    new_prereg = {**body, "preregistration_digest": digest(body)}
    report_body = {
        "schema_version": "sentientos.typed_candidate_representation_freeze_receipt:v1",
        "status": body["status"],
        "preregistration_digest": new_prereg["preregistration_digest"],
        "supersedes_preregistration_digest": prior_digest,
        "source_packet_digest": prereg["source_packet_digest"],
        "candidate_digest": prereg["candidate_digest"],
        "source_verification_audit_digest": prereg[
            "source_verification_audit_digest"],
        "task_family_id": prereg["task_family_id"],
        "block_count": len(blocks),
        "probes_per_block": prereg["probes_per_block"],
        "total_target_probes": prereg["total_target_probes"],
        "arm_count": len(arm_names),
        "targets_reused_without_model_exposure": True,
        "answer_keys_separated": True,
        "inference_performed": False,
        "resident_integration": False,
        "candidate_authority": False,
    }
    _write(output_root / "preregistration.json", new_prereg)
    _write(output_root / "freeze-receipt.json", report_body)
    return report_body


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--model-tag", default=_MODEL_TAG)
    parser.add_argument("--model-blob-digest", default=_MODEL_BLOB_DIGEST)
    parser.add_argument("--template-digest", default=_TEMPLATE_DIGEST)
    args = parser.parse_args()
    output_root = _private_directory(args.output_root)
    print(json.dumps(supersede(source_root=args.source_root,
        output_root=output_root, model_tag=args.model_tag,
        model_blob_digest=args.model_blob_digest,
        template_digest=args.template_digest), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
