"""Create an unfrozen private transfer plan from verified source bundles."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import secrets
import stat
from typing import Any

from work.build_ordinary_chat_independent_transfer_plan import (
    _canonical_digest,
    current_repository_revision,
    _valid_complete_exposure_manifest,
    build_plan,
)


def _read(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 16_000_000:
        raise ValueError("transfer_plan_input_invalid")
    document = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(document, dict):
        raise ValueError("transfer_plan_input_json_invalid")
    return document


def _private_root(path: Path) -> Path:
    resolved = path.resolve(strict=True)
    if path.is_symlink() or not resolved.is_dir() or path.absolute() != resolved:
        raise ValueError("transfer_plan_private_root_invalid")
    current = resolved
    while current != current.parent:
        if not current.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
            return resolved
        current = current.parent
    raise ValueError("transfer_plan_output_not_owner_only")


def _write_private(path: Path, document: dict[str, Any]) -> None:
    parent = _private_root(path.parent)
    if path.exists() or path.is_symlink():
        raise ValueError("transfer_plan_output_must_be_new")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write((json.dumps(document, ensure_ascii=False,
                sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8"))
            stream.flush()
            os.fsync(stream.fileno())
        directory_fd = os.open(parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
            | getattr(os, "O_NOFOLLOW", 0))
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def create(*, claim_bundle: dict[str, Any], exposure_bundle: dict[str, Any],
        seed: int, repository_root: Path | None = None
        ) -> tuple[dict[str, Any], dict[str, Any]]:
    if (claim_bundle.get("schema") !=
            "sentientos.ordinary_chat_transfer_source_claims:v1"
            or claim_bundle.get("inference_performed") is not False
            or claim_bundle.get("authority") is not False
            or not isinstance(claim_bundle.get("claims"), list)
            or len(claim_bundle["claims"]) != 3):
        raise ValueError("transfer_source_claim_bundle_invalid")
    if (exposure_bundle.get("schema") !=
            "sentientos.ordinary_chat_prior_probe_exposure_bundle:v1"
            or exposure_bundle.get("task_family_id") !=
                "rootless_integer_affine_transfer_novel_range_v8"
            or exposure_bundle.get("answer_keys_included") is not False
            or exposure_bundle.get("inference_performed") is not False
            or exposure_bundle.get("authority") is not False):
        raise ValueError("transfer_exposure_bundle_invalid")
    values = exposure_bundle.get("prior_exposure_inputs")
    manifest = exposure_bundle.get("complete_manifest")
    audit = exposure_bundle.get("jsonl_audit")
    if (not isinstance(values, list)
            or exposure_bundle.get("prior_exposure_inputs_digest")
                != _canonical_digest(values)
            or not isinstance(manifest, dict)
            or exposure_bundle.get("complete_manifest_digest")
                != _canonical_digest(manifest)
            or not _valid_complete_exposure_manifest(manifest, values)
            or not isinstance(audit, dict)
            or audit.get("family_marker_match_count") != 0
            or audit.get("file_count", 0) <= 0
            or audit.get("total_bytes", 0) <= 0
            or audit.get("path_and_file_sha256_manifest_digest")
                != manifest.get("jsonl_inventory_digest")):
        raise ValueError("complete_exposure_bundle_binding_invalid")
    current_revision = current_repository_revision(
        repository_root or Path(__file__).resolve().parents[1])
    if manifest.get("repository_revision") != current_revision:
        raise ValueError("published_exposure_inventory_stale_for_current_repository")
    plan, key = build_plan(seed, source_supports=claim_bundle["claims"],
        prior_exposure_inputs=values,
        prior_exposure_source_manifest=manifest)
    if (plan.get("status") != "cpu_design_only_not_frozen"
            or plan.get("inference_performed") is not False
            or key.get("schema") !=
                "sentientos.ordinary_chat_independent_transfer_scoring_key:v1"):
        raise ValueError("transfer_plan_output_invariant_failed")
    return plan, key


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--claim-bundle", type=Path, required=True)
    parser.add_argument("--exposure-bundle", type=Path, required=True)
    parser.add_argument("--plan-output", type=Path, required=True)
    parser.add_argument("--key-output", type=Path, required=True)
    parser.add_argument("--repository-root", type=Path,
        default=Path(__file__).resolve().parents[1],
        help="checkout whose HEAD must match the published exposure inventory")
    args = parser.parse_args()
    if os.name == "nt":
        parser.error("private transfer plans require POSIX custody; run under WSL")
    _private_root(args.plan_output.parent)
    _private_root(args.key_output.parent)
    if args.plan_output == args.key_output:
        parser.error("plan and key outputs must be distinct")
    seed = secrets.randbits(128)
    plan, key = create(claim_bundle=_read(args.claim_bundle),
        exposure_bundle=_read(args.exposure_bundle), seed=seed,
        repository_root=args.repository_root)
    _write_private(args.plan_output, plan)
    try:
        _write_private(args.key_output, key)
    except BaseException:
        args.plan_output.unlink(missing_ok=True)
        raise
    print(json.dumps({
        "plan_schema": plan["schema"],
        "plan_status": plan["status"],
        "task_count": plan["task_count"],
        "call_count": plan["call_count"],
        "probe_count_per_call": plan["probe_count_per_call"],
        "prior_exposure_input_count": len(plan["prior_exposure_inputs"]),
        "prior_exposure_inputs_digest": plan["prior_exposure_inputs_digest"],
        "prior_exposure_source_manifest_digest":
            plan["prior_exposure_source_manifest_digest"],
        "private_scoring_key_digest": plan["private_scoring_key_digest"],
        "plan_written": True,
        "scoring_key_written": True,
        "inference_performed": False,
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
