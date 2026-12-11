"""Verify or run the frozen 2026-11-29 Hermes vector-check pair in rootless custody."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from work.summarize_rootless_history_campaign_calibration import _read_json

ARCHIVE = REPO / "artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129"
MODE = "SENTIENTOS_HERMES_AFFINE_VECTOR_CHECK_PAIR"


def locations(workspace: Path, preview_path: Path | None = None,
        journal_path: Path | None = None):
    preview = preview_path or ARCHIVE / "vector_check_owner_pair_v1.json"
    experiments = workspace / "sentientos-data/rootless-experimental"
    source = experiments / "developmental-cognition-cycles" / _read_json(preview)["cycle_root_id"]
    journal = journal_path or experiments / "affine-vector-check-20261129/journal"
    return preview, source, journal


def load_context(workspace: Path, run_id: str, external_digest: str) -> dict:
    from scripts.preflight_resident_strategy_inclusion_pair import _read_receipt
    from sentientos.governed_local_model_invocation import validate_receipt
    from work.score_affine_vector_check_pair import prepare
    preview_override = os.environ.get("SENTIENTOS_HERMES_VECTOR_CHECK_PREVIEW")
    journal_override = os.environ.get("SENTIENTOS_HERMES_VECTOR_CHECK_JOURNAL")
    analysis_override = os.environ.get("SENTIENTOS_HERMES_VECTOR_CHECK_ANALYSIS_PLAN")
    allowlist_override = os.environ.get(
        "SENTIENTOS_HERMES_VECTOR_CHECK_HISTORY_ALLOWLIST")
    commitment_key_override = os.environ.get(
        "SENTIENTOS_HERMES_VECTOR_CHECK_TASK_COMMITMENT_KEY_FILE")
    preview_path, source, journal = locations(workspace,
        Path(preview_override) if preview_override else None,
        Path(journal_override) if journal_override else None)
    prepared = prepare(preview_path, source, journal,
        Path(allowlist_override) if allowlist_override else None,
        Path(commitment_key_override) if commitment_key_override else None)
    analysis, preview, task, _, _ = prepared
    analysis_path = (Path(analysis_override) if analysis_override else
        ARCHIVE / "vector_check_analysis_plan_v1.json")
    if (analysis != _read_json(analysis_path)
            or analysis["analysis_plan_digest"] != "sha256:" + external_digest
            or run_id != "rootless-cognition-cycle-" + external_digest[:20]
            or Path(os.environ["SENTIENTOS_ROOTLESS_PRIOR_HISTORY_ROOT"]).resolve(strict=True)
                != (source / "resident-cognition/history").resolve(strict=True)):
        raise ValueError("vector_check_frozen_run_mismatch")
    _, receipt = _read_receipt(source)
    valid, reasons = validate_receipt(receipt)
    if not valid or receipt["receipt_digest"] != preview["source_receipt_digest"]:
        raise ValueError("vector_check_source_receipt_invalid:" + ",".join(reasons))
    terminal = _read_json(source / "cycle-result.json")
    source_configuration = terminal.get("model_configuration_observation")
    source_configuration_payload = (source_configuration.get("payload")
        if isinstance(source_configuration, dict) else None)
    source_generation = (source_configuration_payload.get("generation")
        if isinstance(source_configuration_payload, dict) else None)
    if (not isinstance(source_configuration, dict)
            or source_configuration.get("configuration_digest")
                != receipt["request"]["active_model_identity"].get(
                    "configuration_digest")
            or not isinstance(source_generation, dict)
            or type(source_generation.get("max_new_tokens")) is not int
            or not 1 <= source_generation["max_new_tokens"] <= 4096):
        raise ValueError("vector check source model configuration invalid")
    return {"mode": "vector_check", "prepared": prepared, "objective_task": task,
        "prior_history_root": source / "resident-cognition/history",
        "plan": {"target_model_identity_digest": preview["source_model_identity_digest"],
            "execution_plan_digest": analysis["analysis_plan_digest"], "source_receipt_id": receipt["receipt_id"],
            "source_receipt_digest": receipt["receipt_digest"]},
        "source_model_identity": receipt["request"]["active_model_identity"],
        "source_model_configuration_observation": source_configuration,
        "source_timeout_seconds": receipt["generation_config"]["timeout_seconds"],
        "source_max_input_chars": receipt["generation_config"]["max_input_chars"]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="reconstruct both requests and predict model identity on CPU")
    mode.add_argument("--run", action="store_true", help="execute the one-shot registered slot")
    parser.add_argument("--workspace", type=Path, default=Path(os.environ.get(
        "SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE",
        Path.home() / ".local/state/sentientos-cognition-followup-20261122-wsl")))
    parser.add_argument("--preview", type=Path,
        help="frozen vector-check prompt preview; defaults to the 2026-11-29 pair")
    parser.add_argument("--analysis-plan", type=Path,
        help="frozen analysis plan corresponding to --preview")
    parser.add_argument("--journal-root", type=Path,
        help="journal containing the preview's private task plan")
    parser.add_argument("--history-record-allowlist-file", type=Path,
        help="exact history set used to freeze the preview")
    parser.add_argument("--shared-task-commitment-key-file", type=Path,
        help="private key used to derive the preview's task commitments")
    args = parser.parse_args()
    workspace = args.workspace.resolve(strict=True)
    if bool(args.preview) != bool(args.analysis_plan):
        parser.error("--preview and --analysis-plan must be used together")
    preview_path = args.preview.resolve(strict=True) if args.preview else None
    analysis_path = args.analysis_plan.resolve(strict=True) if args.analysis_plan else None
    journal_path = args.journal_root.resolve(strict=True) if args.journal_root else None
    allowlist_path = (args.history_record_allowlist_file.resolve(strict=True)
        if args.history_record_allowlist_file else None)
    commitment_key_path = (
        args.shared_task_commitment_key_file.resolve(strict=True)
        if args.shared_task_commitment_key_file else None)
    preview, source, journal = locations(workspace, preview_path, journal_path)
    analysis = _read_json(analysis_path or
        ARCHIVE / "vector_check_analysis_plan_v1.json")
    external = analysis["analysis_plan_digest"].removeprefix("sha256:")
    run_id = "rootless-cognition-cycle-" + external[:20]
    if args.run and os.environ.get("SENTIENTOS_HERMES_GPU_AVAILABLE_FOR_CYCLE") != run_id:
        parser.error("this run requires GPU availability confirmed for " + run_id)
    registration = _read_json(source / "preregistration.json")
    options = registration["model_configuration_observation"]["payload"]["options"]
    env = {**os.environ, MODE: "1", "SENTIENTOS_HERMES_CYCLE_ID": run_id,
        "SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE": str(workspace),
        "SENTIENTOS_ROOTLESS_PRIOR_HISTORY_ROOT": str(source / "resident-cognition/history"),
        "SENTIENTOS_HERMES_VECTOR_CHECK_PREVIEW": str(preview),
        "SENTIENTOS_HERMES_VECTOR_CHECK_ANALYSIS_PLAN": str(analysis_path or
            ARCHIVE / "vector_check_analysis_plan_v1.json"),
        "SENTIENTOS_HERMES_VECTOR_CHECK_JOURNAL": str(journal),
        **({"SENTIENTOS_HERMES_VECTOR_CHECK_HISTORY_ALLOWLIST":
            str(allowlist_path)} if allowlist_path else {}),
        **({"SENTIENTOS_HERMES_VECTOR_CHECK_TASK_COMMITMENT_KEY_FILE":
            str(commitment_key_path)} if commitment_key_path else {}),
        "SENTIENTOS_HERMES_PREREGISTRATION_DIGEST": external,
        "SENTIENTOS_HERMES_EXPERIMENT_SEED": str(_read_json(preview)["task_generation_seed"]),
        "SENTIENTOS_HERMES_BACKEND_SEED": str(options["seed"]),
        "SENTIENTOS_HERMES_GPU_LAYERS": str(registration["gpu_layers_requested"]),
        "SENTIENTOS_HERMES_MODEL": options["model"],
        "SENTIENTOS_HERMES_MODEL_MANIFEST_PATH": registration["model_identity"]["resolved_artifact_path"]}
    if str(REPO).startswith("/mnt/") and (REPO / ".git").is_file():
        native_git = shutil.which("git.exe")
        if native_git:
            env.setdefault("SENTIENTOS_SOURCE_PROVENANCE_GIT", native_git)
    command = [sys.executable, str(REPO / "scripts/run_rootless_ollama_embodied_cognition_cycle.py")]
    if args.check:
        command.append("--check-vector-pair")
    return subprocess.run(command, env=env, cwd=REPO).returncode


if __name__ == "__main__":
    raise SystemExit(main())
