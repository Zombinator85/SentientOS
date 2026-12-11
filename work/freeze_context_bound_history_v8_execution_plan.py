"""Freeze the exact v8 call roster after owner and prompt-fit checks."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
from typing import Any

from work.context_bound_history_v8_protocol import freeze_plan
from work.freeze_context_bound_history_v8_precommit import (
    _object,
    _private_read,
)


def _load(path: Path, *, maximum: int = 32_000_000
        ) -> tuple[dict[str, Any], bytes]:
    raw = _private_read(path, maximum=maximum)
    return _object(raw, "v8_plan_json_invalid"), raw


def _within(root: Path, path: Path) -> Path:
    absolute = Path(os.path.abspath(path))
    if any(parent.is_symlink() for parent in (absolute, *absolute.parents)):
        raise ValueError("v8_plan_input_symlink")
    resolved = absolute.resolve(strict=True)
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ValueError("v8_plan_input_outside_target_cohort") from exc
    return resolved


def _write_new(path: Path, value: dict[str, Any]) -> bytes:
    parent = path.parent.resolve(strict=True)
    if (stat.S_IMODE(parent.stat().st_mode) & 0o077
            or path.exists() or path.is_symlink()):
        raise ValueError("v8_plan_output_path_invalid")
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    directory = os.open(parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
        | getattr(os, "O_NOFOLLOW", 0))
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    return raw


def freeze(*, target_root: Path, precommit_path: Path,
        prompt_pair_manifest_path: Path, fit_receipt_path: Path,
        output_path: Path) -> dict[str, Any]:
    if os.name != "posix":
        raise ValueError("v8_plan_requires_posix_custody")
    target_root = Path(os.path.abspath(target_root)).resolve(strict=True)
    if (not target_root.is_dir()
            or stat.S_IMODE(target_root.stat().st_mode) & 0o077):
        raise ValueError("v8_plan_target_root_not_private")
    precommit, precommit_raw = _load(precommit_path, maximum=1_000_000)
    if precommit.get("target_cohort_path") != str(target_root):
        raise ValueError("v8_plan_target_path_binding_invalid")
    pair_path = _within(target_root, prompt_pair_manifest_path)
    fit_path = _within(target_root, fit_receipt_path)
    output_path = Path(os.path.abspath(output_path))
    if any(parent.is_symlink()
            for parent in (output_path, *output_path.parents)):
        raise ValueError("v8_plan_output_symlink")
    if output_path.parent.resolve(strict=True) != target_root:
        raise ValueError("v8_plan_output_outside_target_root")
    prompt_pair_manifest, pair_raw = _load(pair_path)
    fit_receipt, fit_raw = _load(fit_path)
    plan = freeze_plan(precommit=precommit,
        prompt_pair_manifest=prompt_pair_manifest, fit_receipt=fit_receipt)
    output_raw = _write_new(output_path, plan)
    return {
        "status": plan["status"],
        "execution_plan_digest": plan["execution_plan_digest"],
        "precommit_sha256": hashlib.sha256(precommit_raw).hexdigest(),
        "call_count": plan["call_count"],
        "task_count": plan["task_count"],
        "prompt_pair_manifest_sha256": hashlib.sha256(pair_raw).hexdigest(),
        "fit_receipt_sha256": hashlib.sha256(fit_raw).hexdigest(),
        "plan_file_sha256": hashlib.sha256(output_raw).hexdigest(),
        "model_inference_performed": False,
        "target_scoring_keys_read": False,
        "target_outputs_read": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target-root", type=Path, required=True)
    parser.add_argument("--precommit", type=Path, required=True)
    parser.add_argument("--prompt-pair-manifest", type=Path, required=True)
    parser.add_argument("--fit-receipt", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = freeze(target_root=args.target_root,
        precommit_path=args.precommit,
        prompt_pair_manifest_path=args.prompt_pair_manifest,
        fit_receipt_path=args.fit_receipt,
        output_path=args.output)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
