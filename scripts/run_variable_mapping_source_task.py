#!/usr/bin/env python3
"""Check or execute one private, roster-bound variable-mapping source task."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true",
        help="verify the private plan without model or device access")
    mode.add_argument("--check-history-seed", action="store_true",
        help="verify a temporary copy of the selected history using the resident seed gate, without model or device access")
    mode.add_argument("--run", action="store_true",
        help="execute the registered one-shot source task")
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--cohort-plan", type=Path, required=True,
        help="private frozen plan containing every versioned source-task slot")
    parser.add_argument("--roster", type=Path, required=True)
    parser.add_argument("--key", type=Path, required=True)
    parser.add_argument("--prior-history-root", type=Path, required=True)
    parser.add_argument("--workspace", type=Path, default=Path(os.environ.get(
        "SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE",
        Path.home() / ".local/state/sentientos-hermes-epistemic")))
    parser.add_argument("--model-manifest", type=Path,
        help="exact installed Ollama manifest to bind for this source task")
    parser.add_argument("--model-name", default=os.environ.get(
        "SENTIENTOS_HERMES_MODEL", "sentientos-hermes4:14b-q4km"))
    parser.add_argument("--backend-seed", type=int, default=int(os.environ.get(
        "SENTIENTOS_HERMES_BACKEND_SEED", "42")))
    parser.add_argument("--gpu-layers", type=int, default=int(os.environ.get(
        "SENTIENTOS_HERMES_GPU_LAYERS", "32")))
    args = parser.parse_args()
    if not 0 <= args.backend_seed <= 2**31 - 1:
        parser.error("--backend-seed must be between 0 and 2147483647")
    # The prepared source-task module binds this value at import time. Apply the
    # explicit CLI setting before importing it so the manifest digest and the
    # runner configuration are derived from the same frozen seed.
    os.environ["SENTIENTOS_HERMES_BACKEND_SEED"] = str(args.backend_seed)
    from scripts.prepare_variable_mapping_source_task import (
        active_model_configuration_digest,
        load_verified_source_cohort_plan,
        load_verified_source_task_plan,
    )
    from sentientos.local_model_authority import stream_sha256

    plan_path = args.plan.expanduser().resolve(strict=True)
    cohort_plan_path = args.cohort_plan.expanduser().resolve(strict=True)
    roster_path = args.roster.expanduser().resolve(strict=True)
    key_path = args.key.expanduser().resolve(strict=True)
    prior_history = args.prior_history_root.expanduser().resolve(strict=True)
    workspace = args.workspace.expanduser().resolve()
    manifest_raw = args.model_manifest
    if manifest_raw is None:
        configured_manifest = os.environ.get(
            "SENTIENTOS_HERMES_MODEL_MANIFEST_PATH")
        if not isinstance(configured_manifest, str) or not configured_manifest.strip():
            parser.error("--model-manifest is required when no pinned manifest is configured")
        manifest_raw = Path(configured_manifest)
    if not str(manifest_raw).strip():
        parser.error("--model-manifest is required when no pinned manifest is configured")
    model_manifest = manifest_raw.expanduser().resolve(strict=True)
    plan, _task = load_verified_source_task_plan(
        plan_path=plan_path, roster_path=roster_path, key_path=key_path)
    cohort_plan = load_verified_source_cohort_plan(
        cohort_plan_path=cohort_plan_path, target_plan_path=plan_path,
        roster_path=roster_path, key_path=key_path)
    if (cohort_plan["model_configuration"] != plan["model_configuration"]
            or cohort_plan["execution_limits"] != plan["execution_limits"]):
        parser.error("source-task plan differs from the frozen cohort settings")
    model_configuration = plan["model_configuration"]
    manifest_digest, manifest_size = stream_sha256(model_manifest)
    active_configuration_digest = active_model_configuration_digest(
        model_name=args.model_name, manifest_path=model_manifest,
        manifest_digest=manifest_digest, gpu_layers=args.gpu_layers,
        backend_seed=args.backend_seed)
    if (args.model_name != model_configuration["model_name"]
            or "sha256:" + manifest_digest
                != model_configuration["model_manifest_digest"]
            or manifest_size != model_configuration["model_manifest_size"]
            or args.backend_seed != model_configuration["backend_seed"]
            or args.gpu_layers != model_configuration["gpu_layers"]
            or active_configuration_digest
                != model_configuration["active_configuration_digest"]):
        parser.error("runtime model settings differ from the frozen source-task plan")
    run_id = plan["run_id"]
    if args.run and os.environ.get(
            "SENTIENTOS_HERMES_GPU_AVAILABLE_FOR_CYCLE") != run_id:
        parser.error("this run requires GPU availability confirmed for " + run_id)

    env = {**os.environ,
        "SENTIENTOS_HERMES_CYCLE_ID": run_id,
        "SENTIENTOS_HERMES_EXPERIMENT_SEED": str(plan["experiment_seed"]),
        "SENTIENTOS_HERMES_PREREGISTRATION_DIGEST": plan[
            "plan_digest"].removeprefix("sha256:"),
        "SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE": str(workspace),
        "SENTIENTOS_ROOTLESS_PRIOR_HISTORY_ROOT": str(prior_history),
        "SENTIENTOS_HERMES_VARIABLE_MAPPING_SOURCE_TASK_PLAN_PATH": str(plan_path),
        "SENTIENTOS_HERMES_VARIABLE_MAPPING_SOURCE_TASK_ROSTER_PATH": str(roster_path),
        "SENTIENTOS_HERMES_VARIABLE_MAPPING_SOURCE_TASK_KEY_PATH": str(key_path),
        "SENTIENTOS_HERMES_VARIABLE_MAPPING_SOURCE_COHORT_PLAN_PATH": str(
            cohort_plan_path),
        "SENTIENTOS_HERMES_MODEL": args.model_name,
        "SENTIENTOS_HERMES_MODEL_MANIFEST_PATH": str(model_manifest),
        "SENTIENTOS_HERMES_BACKEND_SEED": str(args.backend_seed),
        "SENTIENTOS_HERMES_GPU_LAYERS": str(args.gpu_layers),
    }
    command = [sys.executable, str(REPO /
        "scripts/run_rootless_ollama_embodied_cognition_cycle.py"),
        ("--check-variable-mapping-source-history-seed"
            if args.check_history_seed else
        "--check-variable-mapping-source-task" if args.check else
        "--run-variable-mapping-source-task")]
    return subprocess.run(command, env=env, cwd=REPO).returncode


if __name__ == "__main__":
    raise SystemExit(main())
