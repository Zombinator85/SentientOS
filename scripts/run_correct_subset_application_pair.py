"""Check or run one registered Hermes correct-subset-application prompt pair."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from work.score_correct_subset_application_pair import prepare
from work.summarize_rootless_history_campaign_calibration import _read_json


def _from_environment(name: str) -> Path:
    value = os.environ.get(name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError("correct_subset_application_environment_incomplete:" + name)
    return Path(value).expanduser().resolve(strict=True)


def load_context(workspace: Path, run_id: str, external_digest: str) -> dict:
    from scripts.preflight_resident_strategy_inclusion_pair import _read_receipt
    from sentientos.governed_local_model_invocation import validate_receipt

    preview_path = _from_environment(
        "SENTIENTOS_HERMES_CORRECT_SUBSET_APPLICATION_PREVIEW_PATH")
    verification_path = _from_environment(
        "SENTIENTOS_HERMES_CORRECT_SUBSET_APPLICATION_VERIFICATION_PATH")
    analysis_path = _from_environment(
        "SENTIENTOS_HERMES_CORRECT_SUBSET_APPLICATION_ANALYSIS_PATH")
    source = _from_environment(
        "SENTIENTOS_HERMES_CORRECT_SUBSET_APPLICATION_SOURCE_CYCLE")
    journal = _from_environment(
        "SENTIENTOS_HERMES_CORRECT_SUBSET_APPLICATION_JOURNAL_ROOT")
    prepared = prepare(preview_path, verification_path, source, journal,
        analysis_path)
    analysis, preview = prepared[0], prepared[1]
    verification = _read_json(verification_path)
    if (analysis["analysis_plan_digest"].removeprefix("sha256:")
            != external_digest
            or run_id != "rootless-cognition-cycle-"
                + external_digest[:20]
            or Path(os.environ["SENTIENTOS_ROOTLESS_PRIOR_HISTORY_ROOT"])
                .resolve(strict=True)
                != (source / "resident-cognition/history").resolve(strict=True)):
        raise ValueError("correct_subset_application_frozen_run_mismatch")
    _, source_receipt = _read_receipt(source)
    valid, reasons = validate_receipt(source_receipt)
    if (not valid or source_receipt.get("receipt_digest")
            != preview.get("source_receipt_digest")):
        raise ValueError("correct_subset_application_source_receipt_invalid:"
            + ",".join(reasons))
    registration = _read_json(source / "preregistration.json")
    options = registration["model_configuration_observation"]["payload"][
        "options"]
    return {
        "mode": "correct_subset_application",
        "prepared": prepared,
        "verification": verification,
        "objective_task": prepared[2],
        "prior_history_root": source / "resident-cognition/history",
        "plan": {
            "target_model_identity_digest": preview[
                "source_model_identity_digest"],
            "execution_plan_digest": analysis["analysis_plan_digest"],
            "source_receipt_id": source_receipt["receipt_id"],
            "source_receipt_digest": source_receipt["receipt_digest"],
        },
        "source_model_identity": source_receipt["request"][
            "active_model_identity"],
        "source_timeout_seconds": source_receipt["generation_config"][
            "timeout_seconds"],
        "source_max_input_chars": source_receipt["generation_config"][
            "max_input_chars"],
        "backend_seed": options["seed"],
        "model_name": options["model"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true",
        help="reconstruct the frozen pair and verify model identity without inference")
    mode.add_argument("--run", action="store_true",
        help="execute the registered pair slot")
    parser.add_argument("--workspace", type=Path, default=Path(os.environ.get(
        "SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE",
        Path.home() / ".local/state/sentientos-cognition-followup-20261122-wsl")))
    parser.add_argument("--preview", type=Path, required=True)
    parser.add_argument("--verification", type=Path, required=True)
    parser.add_argument("--analysis-plan", type=Path, required=True)
    parser.add_argument("--source-cycle", type=Path, required=True)
    parser.add_argument("--journal-root", type=Path, required=True)
    args = parser.parse_args()
    workspace = args.workspace.resolve(strict=True)
    preview_path = args.preview.resolve(strict=True)
    verification_path = args.verification.resolve(strict=True)
    analysis_path = args.analysis_plan.resolve(strict=True)
    source = args.source_cycle.resolve(strict=True)
    journal = args.journal_root.resolve(strict=True)
    from work.score_correct_subset_application_pair import prepare as prepare_pair
    prepared = prepare_pair(preview_path, verification_path, source, journal,
        analysis_path)
    analysis, preview = prepared[0], prepared[1]
    run_id = "rootless-cognition-cycle-" + analysis[
        "analysis_plan_digest"][7:27]
    if args.run and os.environ.get(
            "SENTIENTOS_HERMES_GPU_AVAILABLE_FOR_CYCLE") != run_id:
        parser.error("this run requires GPU availability confirmed for " + run_id)
    env = {**os.environ,
        "SENTIENTOS_HERMES_CORRECT_SUBSET_APPLICATION_PAIR": "1",
        "SENTIENTOS_HERMES_CYCLE_ID": run_id,
        "SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE": str(workspace),
        "SENTIENTOS_ROOTLESS_PRIOR_HISTORY_ROOT": str(
            source / "resident-cognition/history"),
        "SENTIENTOS_HERMES_CORRECT_SUBSET_APPLICATION_PREVIEW_PATH": str(preview_path),
        "SENTIENTOS_HERMES_CORRECT_SUBSET_APPLICATION_VERIFICATION_PATH": str(
            verification_path),
        "SENTIENTOS_HERMES_CORRECT_SUBSET_APPLICATION_ANALYSIS_PATH": str(analysis_path),
        "SENTIENTOS_HERMES_CORRECT_SUBSET_APPLICATION_SOURCE_CYCLE": str(source),
        "SENTIENTOS_HERMES_CORRECT_SUBSET_APPLICATION_JOURNAL_ROOT": str(journal),
        "SENTIENTOS_HERMES_PREREGISTRATION_DIGEST": analysis[
            "analysis_plan_digest"].removeprefix("sha256:"),
        "SENTIENTOS_HERMES_EXPERIMENT_SEED": str(
            preview["task_generation_seed"]),
        "SENTIENTOS_HERMES_BACKEND_SEED": str(prepared[2].public_descriptor().get(
            "backend_seed", 0)),
    }
    registration = _read_json(source / "preregistration.json")
    model_options = registration["model_configuration_observation"]["payload"][
        "options"]
    env["SENTIENTOS_HERMES_BACKEND_SEED"] = str(model_options["seed"])
    env["SENTIENTOS_HERMES_GPU_LAYERS"] = str(
        registration.get("gpu_layers_requested", 32))
    env["SENTIENTOS_HERMES_MODEL"] = model_options["model"]
    env["SENTIENTOS_HERMES_MODEL_MANIFEST_PATH"] = registration[
        "model_identity"]["resolved_artifact_path"]
    if str(REPO).startswith("/mnt/") and (REPO / ".git").is_file():
        native_git = shutil.which("git.exe")
        if native_git:
            env.setdefault("SENTIENTOS_SOURCE_PROVENANCE_GIT", native_git)
    command = [sys.executable, str(REPO /
        "scripts/run_rootless_ollama_embodied_cognition_cycle.py")]
    command.append("--check-correct-subset-application-pair" if args.check else "--run-correct-subset-application-pair")
    return subprocess.run(command, env=env, cwd=REPO).returncode


if __name__ == "__main__":
    raise SystemExit(main())
