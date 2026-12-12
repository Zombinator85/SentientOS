"""Owner-verify and persist answer-free v8 prompt pairs for a frozen cohort.

This stage reads target requests and owner receipts, plus source owner
evidence. It never opens target scoring keys or target outputs and performs no
tokenization or model inference. Preserve partial prompt output on failure.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
from typing import Any

from work.context_bound_history_v8_owner_gate import (
    build_v8_owner_verified_pair,
)
from scripts.prepare_variable_mapping_source_task import (
    _read_private_variable_mapping_key,
    _read_private_variable_mapping_roster,
    _source_recurrence_context_id,
)
from work.freeze_context_bound_history_v8_precommit import (
    RECURRING_TARGET_COUNT,
    SCHEMA as PRECOMMIT_SCHEMA,
    STATUS as PRECOMMIT_STATUS,
    _implementation_hashes,
    _object,
    _private_read,
)
from work.context_bound_history_v8_source_bundle import (
    verify_source_bundle_file,
)
from work.negative_guidance_intervention import digest


OUTPUT_SCHEMA = "sentientos.context_bound_history_v8_prompt_pair_roster:v1"
BUILDER_PATH = "work/prepare_context_bound_history_v8_targets.py"
CONDITION_COUNTS = {
    "recurring": RECURRING_TARGET_COUNT,
    "changed": 1,
    "unseen": 1,
    "foreign_recurring": 1,
}


def _sync_directory(path: Path) -> None:
    if not hasattr(os, "O_DIRECTORY") or not hasattr(os, "O_NOFOLLOW"):
        raise ValueError("v8_prompt_directory_sync_unsupported")
    before = path.lstat()
    if (not stat.S_ISDIR(before.st_mode)
            or stat.S_IMODE(before.st_mode) & 0o077):
        raise ValueError("v8_prompt_directory_sync_not_private")
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        | getattr(os, "O_CLOEXEC", 0))
    try:
        metadata = os.fstat(descriptor)
        if (not stat.S_ISDIR(metadata.st_mode)
                or stat.S_IMODE(metadata.st_mode) & 0o077):
            raise ValueError("v8_prompt_directory_sync_not_private")
        if (metadata.st_dev, metadata.st_ino) != (before.st_dev, before.st_ino):
            raise ValueError("v8_prompt_directory_sync_identity_changed")
        os.fsync(descriptor)
        after = path.lstat()
        if ((after.st_dev, after.st_ino) != (metadata.st_dev, metadata.st_ino)
                or not stat.S_ISDIR(after.st_mode)
                or stat.S_IMODE(after.st_mode) & 0o077):
            raise ValueError("v8_prompt_directory_sync_identity_changed")
    finally:
        os.close(descriptor)


def _private_directory(path: Path) -> Path:
    absolute = Path(os.path.abspath(path))
    if any(parent.is_symlink() for parent in (absolute, *absolute.parents)):
        raise ValueError("v8_prompt_directory_symlink")
    resolved = absolute.resolve(strict=True)
    if (not resolved.is_dir()
            or stat.S_IMODE(resolved.stat().st_mode) & 0o077):
        raise ValueError("v8_prompt_directory_not_private")
    return resolved


def _read_object(path: Path, *, maximum: int = 8_000_000
        ) -> tuple[dict[str, Any], bytes]:
    raw = _private_read(path, maximum=maximum)
    value = _object(raw, "v8_prompt_json_invalid")
    return value, raw


def _write(path: Path, raw: bytes) -> None:
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    _sync_directory(path.parent)


def _write_object(path: Path, value: Any) -> bytes:
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    _write(path, raw)
    return raw


def _validate_precommit(precommit_path: Path, *, workspace: Path,
        target_root: Path, source_plan_path: Path,
        source_roster_path: Path, source_key_path: Path
        ) -> dict[str, Any]:
    precommit, _raw = _read_object(precommit_path, maximum=1_000_000)
    body = {key: value for key, value in precommit.items()
        if key != "precommit_digest"}
    if (precommit.get("schema_version") != PRECOMMIT_SCHEMA
            or precommit.get("status") != PRECOMMIT_STATUS
            or precommit.get("precommit_digest") != digest(body)
            or precommit.get("target_cohort_path")
                != str(Path(os.path.abspath(target_root)))
            or precommit.get("implementation_sha256")
                != _implementation_hashes(Path(__file__).resolve().parents[1])):
        raise ValueError("v8_prompt_precommit_invalid")
    workspace = _private_directory(workspace)
    custody = (workspace / "sentientos-data"
        / "rootless-experimental").resolve(strict=True)
    descriptor = precommit.get("implementation_source_bundle")
    if not isinstance(descriptor, dict):
        raise ValueError("v8_prompt_source_bundle_missing")
    verify_source_bundle_file(
        path=Path(str(descriptor.get("archive_path", ""))),
        descriptor=descriptor,
        expected_hashes=precommit["implementation_sha256"],
        custody_root=custody,
        expected_parent=precommit_path.parent)
    try:
        target_root.resolve(strict=True).relative_to(custody)
    except (OSError, ValueError) as exc:
        raise ValueError("v8_prompt_target_outside_custody") from exc
    path_inputs = (
        (source_plan_path, "source_cohort_plan_path",
            "source_cohort_plan_sha256", 8_000_000),
        (source_roster_path, "source_roster_path",
            "source_roster_file_sha256", 8_000_000),
        (source_key_path, "source_key_path",
            "source_key_file_sha256", 4096),
    )
    for supplied_path, path_field, hash_field, maximum in path_inputs:
        path = Path(os.path.abspath(supplied_path)).resolve(strict=True)
        if str(path) != precommit.get(path_field):
            raise ValueError("v8_prompt_precommit_source_path_mismatch")
        observed_sha256 = hashlib.sha256(_private_read(path,
            maximum=maximum)).hexdigest()
        if hash_field == "source_key_file_sha256":
            observed_sha256 = "sha256:" + observed_sha256
        if observed_sha256 != precommit.get(hash_field):
            raise ValueError("v8_prompt_precommit_source_changed")
    return precommit


def _source_evidence(source_cohort: Path) -> tuple[
        dict[str, Any], dict[str, Any], str | None]:
    source_root = _private_directory(source_cohort)
    evidence_root = _private_directory(source_root / "owner-evidence")
    candidate, _ = _read_object(
        evidence_root / "source-rule-candidate.json")
    packet, _ = _read_object(
        evidence_root / "source-evidence-bundle.json")
    owner_bindings, _ = _read_object(
        evidence_root / "source-owner-bindings.json")
    record_bindings = owner_bindings.get("record_bindings")
    if (not isinstance(record_bindings, list) or not record_bindings
            or any(not isinstance(row, dict) for row in record_bindings)
            or owner_bindings.get("candidate_digest")
                != candidate.get("candidate_digest")
            or owner_bindings.get("task_family_id")
                != candidate.get("source_task_family_id")):
        raise ValueError("v8_prompt_source_owner_binding_invalid")
    source_fact_id = (record_bindings[0].get("source_fact_id")
        if len(record_bindings) == 1 else None)
    return packet, candidate, source_fact_id


def _sync_tree(root: Path) -> None:
    directories: list[Path] = []
    for current, names, files in os.walk(root, topdown=True,
            followlinks=False):
        directory = Path(current)
        if (directory.is_symlink()
                or stat.S_IMODE(directory.stat().st_mode) & 0o077):
            raise ValueError("v8_prompt_tree_not_private")
        directories.append(directory)
        for name in names:
            child = directory / name
            if child.is_symlink() or not child.is_dir():
                raise ValueError("v8_prompt_tree_invalid")
        for name in files:
            child = directory / name
            descriptor = os.open(child, os.O_RDONLY
                | getattr(os, "O_NOFOLLOW", 0)
                | getattr(os, "O_CLOEXEC", 0))
            try:
                metadata = os.fstat(descriptor)
                if (not stat.S_ISREG(metadata.st_mode)
                        or metadata.st_nlink != 1
                        or stat.S_IMODE(metadata.st_mode) & 0o077):
                    raise ValueError("v8_prompt_file_not_private")
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
    for directory in reversed(directories):
        descriptor = os.open(directory, os.O_RDONLY
            | getattr(os, "O_DIRECTORY", 0)
            | getattr(os, "O_NOFOLLOW", 0))
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)


def prepare(*, target_root: Path, source_cohort: Path,
        history_root: Path, cycle_index: Path, workspace: Path,
        precommit_path: Path, source_plan_path: Path,
        source_roster_path: Path, source_key_path: Path) -> dict[str, Any]:
    target_root = _private_directory(target_root)
    workspace = _private_directory(workspace)
    if os.name != "posix":
        raise ValueError("v8_prompt_requires_posix_custody")
    precommit = _validate_precommit(precommit_path, workspace=workspace,
        target_root=target_root, source_plan_path=source_plan_path,
        source_roster_path=source_roster_path, source_key_path=source_key_path)
    manifest_path = target_root / "cohort-manifest.json"
    manifest, manifest_raw = _read_object(manifest_path)
    prep_receipt, _ = _read_object(Path(
        precommit["target_preparation_receipt_path"]))
    prep_body = {key: value for key, value in prep_receipt.items()
        if key != "receipt_digest"}
    manifest_body = {key: value for key, value in manifest.items()
        if key != "manifest_digest"}
    if (manifest.get("schema_version")
            != "sentientos.context_bound_history_v8_target_manifest:v1"
            or manifest.get("manifest_digest") != digest(manifest_body)
            or manifest.get("precommit_digest")
                != precommit.get("precommit_digest")
            or manifest.get("target_scoring_keys_read") is not False
            or manifest.get("target_outputs_read") is not False
            or manifest.get("model_inference_performed") is not False
            or manifest.get("source_outputs_read") is not False
            or manifest.get("candidate_records_read") is not False
            or manifest.get("source_task_plan_count_read") != 54
            or manifest.get("source_target_probe_overlap_count") != 0
            or manifest.get("candidate_source_pair_id")
                != precommit.get("candidate_source_pair_id")
            or manifest.get("target_generation")
                != precommit.get("target_generation")
            or manifest.get("target_task_count")
                != sum(CONDITION_COUNTS.values())
            or prep_receipt.get("receipt_digest") != digest(prep_body)
            or prep_receipt.get("precommit_digest")
                != precommit.get("precommit_digest")
            or prep_receipt.get("target_manifest_digest")
                != manifest.get("manifest_digest")
            or prep_receipt.get("target_manifest_sha256")
                != hashlib.sha256(manifest_raw).hexdigest()
            or prep_receipt.get("target_scoring_keys_read") is not False
            or prep_receipt.get("target_outputs_read") is not False
            or prep_receipt.get("model_inference_performed") is not False
            or prep_receipt.get("target_task_count")
                != sum(CONDITION_COUNTS.values())
            or prep_receipt.get("condition_counts") != CONDITION_COUNTS
            or prep_receipt.get("status")
                != "v8_support_free_targets_generated_and_owner_reverified"):
        raise ValueError("v8_prompt_target_manifest_invalid")
    rows = manifest.get("target_task_rows")
    source_task_digests = manifest.get("source_task_digests")
    if (not isinstance(rows, list) or len(rows) != sum(
            CONDITION_COUNTS.values())
            or manifest.get("condition_counts") != CONDITION_COUNTS
            or not isinstance(source_task_digests, list)
            or len(source_task_digests) != 54
            or any(not isinstance(value, str)
                for value in source_task_digests)
            or source_task_digests != sorted(set(source_task_digests))
            or manifest.get("source_task_digest_set_digest")
                != digest(source_task_digests)):
        raise ValueError("v8_prompt_target_roster_invalid")
    if ((target_root / "prompt-pairs").exists()
            or (target_root / "prompt-pair-manifest.json").exists()):
        raise ValueError("v8_prompt_output_exists")
    target_roster_path = target_root / "context-roster.json"
    target_key_path = target_root / "context-roster-key.txt"
    target_roster_sha = hashlib.sha256(_private_read(
        target_roster_path, maximum=8_000_000)).hexdigest()
    target_key_sha = hashlib.sha256(_private_read(
        target_key_path, maximum=4096)).hexdigest()

    packet, candidate, source_fact_id = _source_evidence(source_cohort)
    source_task_family_id = candidate.get("source_task_family_id")
    source_key, source_key_sha = _read_private_variable_mapping_key(
        source_key_path)
    source_roster = _read_private_variable_mapping_roster(source_roster_path)
    expected_source_context_id = _source_recurrence_context_id(
        key=source_key, roster_seed=source_roster["roster_seed"],
        pair_id=precommit["candidate_source_pair_id"])
    if (candidate.get("candidate_digest") is None
            or source_task_family_id != "integer_affine_prediction"
            or candidate.get("recurrence_context_id")
                != expected_source_context_id
            or candidate.get("recurrence_context_status") != "stable"
            or source_key_sha != precommit.get("source_key_file_sha256")):
        raise ValueError("v8_prompt_source_candidate_invalid")
    from work.verified_history_support_evidence import (
        HistorySupportEvidenceOwner,
    )
    owner = HistorySupportEvidenceOwner(history_root=history_root,
        cycle_index=cycle_index)

    pair_root = target_root / "prompt-pairs"
    pair_root.mkdir(mode=0o700)
    _sync_directory(target_root)
    _sync_directory(pair_root)
    builder_source_sha256 = precommit["implementation_sha256"][BUILDER_PATH]
    roster_key_path = Path(precommit["source_roster_path"])
    source_key_bound_path = Path(precommit["source_key_path"])
    pair_rows: list[dict[str, Any]] = []
    for index, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise ValueError("v8_prompt_target_row_invalid")
        plan_relative = Path(row.get("target_plan_relative_path", ""))
        if (plan_relative.is_absolute()
                or ".." in plan_relative.parts
                or plan_relative.name != "target-plan.json"):
            raise ValueError("v8_prompt_target_plan_path_invalid")
        plan_path = target_root / plan_relative
        task_root = plan_path.parent
        plan, plan_raw = _read_object(plan_path)
        request_relative = Path(plan.get("target_request_relative_path", ""))
        receipt_relative = Path(plan.get("owner_receipt_relative_path", ""))
        if any(path.is_absolute() or ".." in path.parts for path in
                (request_relative, receipt_relative)) or any(
                    (target_root / path).parent.parent != task_root
                    for path in (request_relative, receipt_relative)):
            raise ValueError("v8_prompt_target_artifact_path_invalid")
        request_path = target_root / request_relative
        request, request_raw = _read_object(request_path)
        receipt_path = target_root / receipt_relative
        receipt, receipt_raw = _read_object(receipt_path,
            maximum=1_000_000)
        if (plan.get("plan_digest") != digest({
                key: value for key, value in plan.items()
                if key != "plan_digest"})
                or plan.get("schema_version")
                    != "sentientos.affine_v8_target_plan:v1"
                or hashlib.sha256(plan_raw).hexdigest()
                    != row.get("target_plan_sha256")
                or hashlib.sha256(request_raw).hexdigest()
                    != plan.get("target_request_sha256")
                or hashlib.sha256(request_raw).hexdigest()
                    != row.get("target_request_sha256")
                or request.get("task_descriptor", {}).get("task_digest")
                    != row.get("task_digest")
                or hashlib.sha256(receipt_raw).hexdigest()
                    != plan.get("owner_receipt_sha256")
                or receipt.get("receipt_digest")
                    != row.get("owner_receipt_digest")
                or plan.get("owner_receipt_digest")
                    != receipt.get("receipt_digest")
                or any(plan.get(field) != row.get(field) for field in (
                    "task_digest", "context_condition",
                    "candidate_source_pair_id", "context_owner_pair_id"))):
            raise ValueError("v8_prompt_target_artifact_binding_invalid")
        if row.get("candidate_source_pair_id") != precommit[
                "candidate_source_pair_id"]:
            raise ValueError("v8_prompt_candidate_pair_mismatch")
        pair_result = build_v8_owner_verified_pair(
            request=request, request_file_bytes=request_raw,
            target_owner_receipt=receipt, target_row={
                "task_digest": row["task_digest"],
                "context_condition": row["context_condition"],
                "candidate_source_pair_id": row["candidate_source_pair_id"],
                "context_owner_pair_id": row["context_owner_pair_id"],
            }, roster_path=target_roster_path, key_path=target_key_path,
            workspace=target_root,
            precommit_digest=precommit["precommit_digest"],
            expected_roster_file_sha256=target_roster_sha,
            expected_key_file_sha256=target_key_sha,
            expected_builder_source_sha256=builder_source_sha256,
            history_owner=owner, source_packet=packet,
            source_rule_candidate=candidate,
            source_task_family_id=source_task_family_id,
            source_cohort_plan_path=source_plan_path,
            source_roster_path=source_roster_path,
            source_key_path=source_key_bound_path,
            source_fact_id=source_fact_id)
        selected = row["context_condition"] == "recurring"
        pair = pair_result.get("pair")
        prompts = pair.get("prompts") if isinstance(pair, dict) else None
        if (pair_result.get("history_selected") is not selected
                or not isinstance(prompts, dict)
                or set(prompts) != {"current_only", "history_enabled"}
                or any(not isinstance(value, bytes) for value in prompts.values())
                or ((prompts["current_only"] == prompts["history_enabled"])
                    == selected)):
            raise ValueError("v8_prompt_treatment_not_exact")
        pair_dir = pair_root / f"task-{index:03d}"
        pair_dir.mkdir(mode=0o700)
        _sync_directory(pair_root)
        _sync_directory(pair_dir)
        current_digest = "sha256:" + hashlib.sha256(
            prompts["current_only"]).hexdigest()
        history_digest = "sha256:" + hashlib.sha256(
            prompts["history_enabled"]).hexdigest()
        _write(pair_dir / "current-only.prompt", prompts["current_only"])
        _write(pair_dir / "history-enabled.prompt", prompts["history_enabled"])
        pair_record = {key: value for key, value in pair_result.items()
            if key not in {"pair"}}
        pair_record["pair"] = {key: value for key, value in pair.items()
            if key != "prompts"}
        pair_record["prompt_file_sha256"] = {
            "current_only": current_digest,
            "history_enabled": history_digest,
        }
        pair_record_raw = _write_object(pair_dir / "pair-verification.json",
            pair_record)
        pair_rows.append({
            "task_digest": row["task_digest"],
            "context_condition": row["context_condition"],
            "history_selected": selected,
            "prompt_pair_digest": pair["pair_digest"],
            "current_only_prompt_sha256": current_digest,
            "history_enabled_prompt_sha256": history_digest,
            "verification_digest": pair_result["verification_digest"],
            "target_owner_proof_digest": pair_result[
                "target_owner_proof_digest"],
            "source_owner_proof_digest": pair_result[
                "source_owner_proof_digest"],
            "retrieval_decision_digest": pair_result[
                "retrieval_decision_digest"],
            "source_context_binding_receipt_digest": pair_result[
                "certificate"]["source_owner_context_receipt_digest"],
            "pair_verification_sha256": hashlib.sha256(
                pair_record_raw).hexdigest(),
            "pair_directory": str(pair_dir.relative_to(target_root)),
        })

    selected_count = sum(row["history_selected"] is True for row in pair_rows)
    counts = {condition: sum(row["context_condition"] == condition
        for row in pair_rows) for condition in CONDITION_COUNTS}
    if (len(pair_rows) != sum(CONDITION_COUNTS.values())
            or counts != CONDITION_COUNTS
            or selected_count != RECURRING_TARGET_COUNT
            or len({row["task_digest"] for row in pair_rows})
                != len(pair_rows)
            or len({row["source_context_binding_receipt_digest"]
                for row in pair_rows}) != 1):
        raise ValueError("v8_prompt_pair_roster_incomplete")
    manifest_body = {
        "schema_version": OUTPUT_SCHEMA,
        "status": "all_v8_target_pairs_owner_reverified_and_rendered",
        "precommit_digest": precommit["precommit_digest"],
        "target_manifest_digest": manifest["manifest_digest"],
        "source_candidate_digest": candidate["candidate_digest"],
        "source_context_binding_receipt_digest": pair_rows[0][
            "source_context_binding_receipt_digest"],
        "target_task_count": len(pair_rows),
        "condition_counts": counts,
        "history_selected_count": selected_count,
        "withheld_prompt_pairs_byte_identical": all(
            row["current_only_prompt_sha256"]
                == row["history_enabled_prompt_sha256"]
            for row in pair_rows if row["context_condition"] != "recurring"),
        "selected_prompt_pairs_differ": all(
            row["current_only_prompt_sha256"]
                != row["history_enabled_prompt_sha256"]
            for row in pair_rows if row["context_condition"] == "recurring"),
        "pairs": pair_rows,
        "target_scoring_keys_read": False,
        "target_outputs_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    result = {**manifest_body,
        "prompt_pair_manifest_digest": digest(manifest_body)}
    result_raw = _write_object(target_root / "prompt-pair-manifest.json",
        result)
    _sync_tree(pair_root)
    _sync_directory(target_root)
    return {
        "status": result["status"],
        "prompt_pair_manifest_digest": result[
            "prompt_pair_manifest_digest"],
        "target_task_count": len(pair_rows),
        "history_selected_count": selected_count,
        "condition_counts": counts,
        "target_scoring_keys_read": False,
        "target_outputs_read": False,
        "model_inference_performed": False,
        "manifest_file_sha256": hashlib.sha256(result_raw).hexdigest(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("target-root", "source-cohort", "history-root",
            "cycle-index", "workspace", "precommit", "source-plan",
            "source-roster", "source-key"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    result = prepare(target_root=args.target_root,
        source_cohort=args.source_cohort, history_root=args.history_root,
        cycle_index=args.cycle_index, workspace=args.workspace,
        precommit_path=args.precommit, source_plan_path=args.source_plan,
        source_roster_path=args.source_roster, source_key_path=args.source_key)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
