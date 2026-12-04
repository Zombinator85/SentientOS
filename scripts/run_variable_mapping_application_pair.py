"""Check or run one frozen variable-mapping application pair."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))


def _from_environment(name: str) -> Path:
    value = os.environ.get(name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError("variable_mapping_application_environment_incomplete:" + name)
    return Path(value).expanduser().resolve(strict=True)


def load_context(workspace: Path, run_id: str, external_digest: str) -> dict:
    from scripts.preflight_resident_strategy_inclusion_pair import _read_receipt
    from scripts.preflight_resident_historical_examples_pair import (
        _read_private_variable_mapping_key,
        _read_private_variable_mapping_roster,
    )
    from sentientos.developmental_model_replacement_experiment import (
        VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
        verify_variable_mapping_application_roster_v2,
    )
    from sentientos.governed_local_model_invocation import validate_receipt
    from work.negative_guidance_intervention import digest
    from work.prepare_correct_subset_application_analysis import prepare
    from work.score_correct_subset_application_pair import (
        prepare as prepare_scoring,
    )
    from work.summarize_variable_mapping_application_cohort import (
        _pair_plan_semantic, _read,
    )

    cohort_path = _from_environment(
        "SENTIENTOS_HERMES_VARIABLE_MAPPING_APPLICATION_COHORT_PLAN_PATH")
    pair_id = os.environ.get(
        "SENTIENTOS_HERMES_VARIABLE_MAPPING_APPLICATION_PAIR_ID")
    preview_path = _from_environment(
        "SENTIENTOS_HERMES_VARIABLE_MAPPING_APPLICATION_PREVIEW_PATH")
    verification_path = _from_environment(
        "SENTIENTOS_HERMES_VARIABLE_MAPPING_APPLICATION_VERIFICATION_PATH")
    analysis_path = _from_environment(
        "SENTIENTOS_HERMES_VARIABLE_MAPPING_APPLICATION_ANALYSIS_PATH")
    source_cycle = _from_environment(
        "SENTIENTOS_HERMES_VARIABLE_MAPPING_APPLICATION_SOURCE_CYCLE")
    journal_root = _from_environment(
        "SENTIENTOS_HERMES_VARIABLE_MAPPING_APPLICATION_JOURNAL_ROOT")
    roster_path = _from_environment(
        "SENTIENTOS_HERMES_VARIABLE_MAPPING_APPLICATION_ROSTER_PATH")
    key_path = _from_environment(
        "SENTIENTOS_HERMES_VARIABLE_MAPPING_APPLICATION_ROSTER_KEY_PATH")
    roster_seed_raw = os.environ.get(
        "SENTIENTOS_HERMES_VARIABLE_MAPPING_APPLICATION_ROSTER_SEED")
    if (not isinstance(pair_id, str) or not isinstance(roster_seed_raw, str)
            or not roster_seed_raw.isascii() or not roster_seed_raw.isdecimal()):
        raise ValueError("variable_mapping_application_pair_binding_invalid")
    roster_seed = int(roster_seed_raw)

    cohort = _read(cohort_path)
    cohort_semantic = {key: value for key, value in cohort.items()
        if key not in {"cohort_plan_digest", "pair_analysis_plans"}}
    rows = cohort.get("pairs")
    cohort_digest = cohort.get("cohort_plan_digest")
    if (cohort.get("schema_version") !=
            "sentientos.variable_mapping_application_cohort_analysis_plan:v2"
            or cohort_digest != digest(cohort_semantic)
            or not isinstance(rows, list) or len(rows) != 18
            or cohort.get("pair_count") != 18
            or cohort.get("inference_performed") is not False
            or cohort.get("authority") is not False):
        raise ValueError("variable_mapping_application_cohort_plan_invalid")
    matches = [row for row in rows if isinstance(row, dict)
        and row.get("pair_id") == pair_id]
    if len(matches) != 1:
        raise ValueError("variable_mapping_application_pair_not_in_cohort")
    row = matches[0]
    expected_pair_plans = [_pair_plan_semantic(item, cohort_digest,
        cohort["roster_digest"]) for item in sorted(rows,
            key=lambda value: value["pair_id"])]
    if cohort.get("pair_analysis_plans") != expected_pair_plans:
        raise ValueError("variable_mapping_application_pair_plans_invalid")
    pair_plan = next(item for item in expected_pair_plans
        if item["pair_id"] == pair_id)

    preview = _read(preview_path)
    verification = _read(verification_path)
    analysis = prepare(preview_path, verification_path)
    if _read(analysis_path) != analysis:
        raise ValueError("variable_mapping_application_pair_analysis_mismatch")
    probe_bindings = preview.get("probe_binding_digests")
    if (preview.get("schema_version") !=
            "sentientos.resident_correct_subset_application_prompt_preview:v1"
            or preview.get("variable_mapping_pair_id") != pair_id
            or preview.get("variable_mapping_roster_digest") !=
                cohort.get("roster_digest")
            or preview.get("task_generation_seed") != row.get(
                "task_generation_seed")
            or preview.get("task_digest") != row.get("task_digest")
            or preview.get("pair_preview_digest") != row.get(
                "pair_preview_digest")
            or verification.get("preflight_report_digest") != row.get(
                "preflight_report_digest")
            or digest(verification) != row.get(
                "preflight_verification_digest")
            or analysis.get("analysis_plan_digest") != row.get(
                "base_analysis_plan_digest")
            or analysis.get("owner_pair_preview_digest") != row.get(
                "pair_preview_digest")
            or analysis.get("history_record_set_digest") != row.get(
                "history_record_set_digest")
            or analysis.get("task_family_id") !=
                VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY
            or preview.get("arm_order") != row.get("application_arm_order")
            or not isinstance(probe_bindings, list) or len(probe_bindings) != 12
            or digest(sorted(probe_bindings)) != row.get(
                "probe_binding_set_digest")):
        raise ValueError("variable_mapping_application_pair_preview_binding_invalid")

    master_key, key_file_sha256 = _read_private_variable_mapping_key(key_path)
    roster = _read_private_variable_mapping_roster(roster_path)
    roster_check = verify_variable_mapping_application_roster_v2(master_key,
        roster_seed=roster_seed, roster=roster)
    if (roster_check.get("inference_performed") is not False
            or roster_check.get("authority") is not False
            or roster.get("roster_digest") != cohort.get("roster_digest")
            or key_file_sha256 != cohort.get("roster_key_file_sha256")):
        raise ValueError("variable_mapping_application_private_roster_mismatch")

    _receipt_path, source_receipt = _read_receipt(source_cycle)
    valid, reasons = validate_receipt(source_receipt)
    if (not valid or source_receipt.get("receipt_digest") !=
            preview.get("source_receipt_digest")):
        raise ValueError("variable_mapping_application_source_receipt_invalid:"
            + ",".join(reasons))
    registration = _read(source_cycle / "preregistration.json")
    source_identity = source_receipt.get("request", {}).get(
        "active_model_identity")
    options = registration.get("model_configuration_observation", {}).get(
        "payload", {}).get("options", {})
    generation = source_receipt.get("generation_config", {})
    if (not isinstance(source_identity, dict)
            or source_identity != registration.get("model_identity")
            or digest(source_identity) != preview.get(
                "source_model_identity_digest")
            or preview.get("source_model_identity_digest") != cohort.get(
                "source_model_identity_digest")
            or preview.get("generation_config_digest") != cohort.get(
                "generation_config_digest")
            or digest(generation) != preview.get("generation_config_digest")
            or not isinstance(options, dict)
            or options.get("model") is None or type(options.get("seed")) is not int
            or not isinstance(generation, dict)
            or type(generation.get("timeout_seconds")) is not int
            or type(generation.get("max_input_chars")) is not int
            or analysis.get("analysis_plan_digest", "").removeprefix(
                "sha256:") != external_digest
            or run_id != "rootless-cognition-cycle-"
                + analysis["analysis_plan_digest"][7:27]):
        raise ValueError("variable_mapping_application_source_configuration_mismatch")
    prior_history_root = (source_cycle / "resident-cognition" / "history").resolve(
        strict=True)
    configured_history = os.environ.get("SENTIENTOS_ROOTLESS_PRIOR_HISTORY_ROOT")
    if (configured_history is None
            or Path(configured_history).expanduser().resolve(strict=True)
                != prior_history_root
            or source_cycle.name == run_id):
        raise ValueError("variable_mapping_application_prior_history_mismatch")
    prepared = prepare_scoring(preview_path, verification_path, source_cycle,
        journal_root, analysis_path)
    return {
        "mode": "variable_mapping_application",
        "prepared": prepared,
        "verification": verification,
        "cohort_plan_path": cohort_path,
        "cohort_plan_digest": cohort_digest,
        "pair_analysis_plan_digest": pair_plan[
            "pair_analysis_plan_digest"],
        "pair_id": pair_id,
        "roster_path": roster_path,
        "roster_key_path": key_path,
        "roster_seed": roster_seed,
        "journal_root": journal_root,
        "source_cycle": source_cycle,
        "prior_history_root": prior_history_root,
        "source_model_identity": source_identity,
        "source_timeout_seconds": generation["timeout_seconds"],
        "source_max_input_chars": generation["max_input_chars"],
        "backend_seed": options["seed"],
        "model_name": options["model"],
        "plan": {
            "target_model_identity_digest": preview[
                "source_model_identity_digest"],
            "execution_plan_digest": analysis["analysis_plan_digest"],
            "source_receipt_id": source_receipt["receipt_id"],
            "source_receipt_digest": source_receipt["receipt_digest"],
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true",
        help="reconstruct the frozen pair and verify model identity without inference")
    mode.add_argument("--run", action="store_true",
        help="execute the registered pair after explicit GPU availability")
    parser.add_argument("--workspace", type=Path, default=Path(os.environ.get(
        "SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE",
        Path.home() / ".local/state/sentientos-cognition-followup-20261122-wsl")))
    parser.add_argument("--cohort-plan", type=Path, required=True)
    parser.add_argument("--pair-id", required=True)
    parser.add_argument("--preview", type=Path, required=True)
    parser.add_argument("--verification", type=Path, required=True)
    parser.add_argument("--analysis-plan", type=Path, required=True)
    parser.add_argument("--source-cycle", type=Path, required=True)
    parser.add_argument("--journal-root", type=Path, required=True)
    parser.add_argument("--roster", type=Path, required=True)
    parser.add_argument("--roster-key", type=Path, required=True)
    parser.add_argument("--roster-seed", type=int, required=True)
    parser.add_argument("--prior-history-root", type=Path, required=True)
    parser.add_argument("--model-manifest", type=Path)
    args = parser.parse_args()

    paths = {
        "cohort": args.cohort_plan.expanduser().resolve(strict=True),
        "preview": args.preview.expanduser().resolve(strict=True),
        "verification": args.verification.expanduser().resolve(strict=True),
        "analysis": args.analysis_plan.expanduser().resolve(strict=True),
        "source": args.source_cycle.expanduser().resolve(strict=True),
        "journal": args.journal_root.expanduser().resolve(strict=True),
        "roster": args.roster.expanduser().resolve(strict=True),
        "key": args.roster_key.expanduser().resolve(strict=True),
        "prior": args.prior_history_root.expanduser().resolve(strict=True),
    }
    workspace = args.workspace.expanduser().resolve()
    from work.summarize_rootless_history_campaign_calibration import _read_json
    from sentientos.local_model_authority import stream_sha256
    source_registration = _read_json(paths["source"] / "preregistration.json")
    pinned_manifest = source_registration["model_identity"][
        "resolved_artifact_path"]
    manifest = args.model_manifest or Path(pinned_manifest)
    model_manifest = manifest.expanduser().resolve(strict=True)
    if model_manifest != Path(pinned_manifest).expanduser().resolve(strict=True):
        parser.error("model manifest path differs from the pinned source identity")
    env = {**os.environ,
        "SENTIENTOS_HERMES_VARIABLE_MAPPING_APPLICATION_PAIR": "1",
        "SENTIENTOS_HERMES_VARIABLE_MAPPING_APPLICATION_COHORT_PLAN_PATH": str(
            paths["cohort"]),
        "SENTIENTOS_HERMES_VARIABLE_MAPPING_APPLICATION_PAIR_ID": args.pair_id,
        "SENTIENTOS_HERMES_VARIABLE_MAPPING_APPLICATION_PREVIEW_PATH": str(
            paths["preview"]),
        "SENTIENTOS_HERMES_VARIABLE_MAPPING_APPLICATION_VERIFICATION_PATH": str(
            paths["verification"]),
        "SENTIENTOS_HERMES_VARIABLE_MAPPING_APPLICATION_ANALYSIS_PATH": str(
            paths["analysis"]),
        "SENTIENTOS_HERMES_VARIABLE_MAPPING_APPLICATION_SOURCE_CYCLE": str(
            paths["source"]),
        "SENTIENTOS_HERMES_VARIABLE_MAPPING_APPLICATION_JOURNAL_ROOT": str(
            paths["journal"]),
        "SENTIENTOS_HERMES_VARIABLE_MAPPING_APPLICATION_ROSTER_PATH": str(
            paths["roster"]),
        "SENTIENTOS_HERMES_VARIABLE_MAPPING_APPLICATION_ROSTER_KEY_PATH": str(
            paths["key"]),
        "SENTIENTOS_HERMES_VARIABLE_MAPPING_APPLICATION_ROSTER_SEED": str(
            args.roster_seed),
        "SENTIENTOS_ROOTLESS_PRIOR_HISTORY_ROOT": str(paths["prior"]),
        "SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE": str(workspace),
        "SENTIENTOS_HERMES_MODEL_MANIFEST_PATH": str(model_manifest),
    }
    from work.prepare_correct_subset_application_analysis import prepare
    from scripts.preflight_resident_historical_examples_pair import (
        _read_private_variable_mapping_key,
        _read_private_variable_mapping_roster,
    )
    from sentientos.developmental_model_replacement_experiment import (
        verify_variable_mapping_application_roster_v2,
    )
    from work.summarize_variable_mapping_application_cohort import _read
    cohort = _read(paths["cohort"])
    preview = _read(paths["preview"])
    verification = _read(paths["verification"])
    analysis = prepare(paths["preview"], paths["verification"])
    if _read(paths["analysis"]) != analysis:
        parser.error("saved pair analysis plan does not reconstruct")
    master_key, key_digest = _read_private_variable_mapping_key(paths["key"])
    roster = _read_private_variable_mapping_roster(paths["roster"])
    roster_check = verify_variable_mapping_application_roster_v2(master_key,
        roster_seed=args.roster_seed, roster=roster)
    if (key_digest != cohort.get("roster_key_file_sha256")
            or roster_check.get("roster_digest") != cohort.get("roster_digest")
            or preview.get("variable_mapping_pair_id") != args.pair_id
            or preview.get("variable_mapping_roster_digest") != cohort.get(
                "roster_digest")
            or verification.get("model_invoked") is not False
            or analysis.get("task_family_id") !=
                "integer_affine_prediction"):
        parser.error("private pair inputs do not match the frozen cohort")
    row = next((item for item in cohort.get("pairs", [])
        if isinstance(item, dict) and item.get("pair_id") == args.pair_id), None)
    if (row is None
            or row.get("task_digest") != preview.get("task_digest")
            or row.get("pair_preview_digest") != preview.get(
                "pair_preview_digest")
            or row.get("base_analysis_plan_digest") != analysis.get(
                "analysis_plan_digest")):
        parser.error("pair preview is not bound to the cohort plan")
    run_id = "rootless-cognition-cycle-" + analysis[
        "analysis_plan_digest"][7:27]
    if args.run and os.environ.get(
            "SENTIENTOS_HERMES_GPU_AVAILABLE_FOR_CYCLE") != run_id:
        parser.error("this run requires GPU availability confirmed for " + run_id)
    env.update({
        "SENTIENTOS_HERMES_CYCLE_ID": run_id,
        "SENTIENTOS_HERMES_PREREGISTRATION_DIGEST": analysis[
            "analysis_plan_digest"].removeprefix("sha256:"),
        "SENTIENTOS_HERMES_EXPERIMENT_SEED": str(
            preview["task_generation_seed"]),
    })
    manifest_digest, manifest_size = stream_sha256(model_manifest)
    if (manifest_digest != source_registration["model_identity"].get(
                "model_content_sha256")
            or manifest_size != source_registration["model_identity"].get(
                "artifact_size_bytes")):
        parser.error("model manifest bytes differ from the pinned source identity")
    model_options = source_registration[
        "model_configuration_observation"]["payload"]["options"]
    env["SENTIENTOS_HERMES_BACKEND_SEED"] = str(model_options["seed"])
    env["SENTIENTOS_HERMES_GPU_LAYERS"] = str(
        source_registration.get("gpu_layers_requested", 32))
    env["SENTIENTOS_HERMES_MODEL"] = model_options["model"]
    command = [sys.executable, str(REPO /
        "scripts/run_rootless_ollama_embodied_cognition_cycle.py"),
        "--check-variable-mapping-application-pair" if args.check
        else "--run-variable-mapping-application-pair"]
    return subprocess.run(command, env=env, cwd=REPO).returncode


if __name__ == "__main__":
    raise SystemExit(main())
