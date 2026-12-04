#!/usr/bin/env python3
"""Verify all 18 variable-mapping previews against their private roster."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.preflight_resident_historical_examples_pair import (
    _read_private_variable_mapping_key,
    _read_private_variable_mapping_roster,
    verify_variable_mapping_application_preflight,
)
from sentientos.developmental_model_replacement_experiment import (
    VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
    verify_variable_mapping_application_roster_v2,
)
from sentientos.developmental_history_intervention_experiment import (
    MAX_EXPERIMENT_ARTIFACT_BYTES,
)
from work.historical_examples_intervention import _digest


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("variable_mapping_cohort_duplicate_json_key")
        value[key] = item
    return value


def _read_cohort_object(path: Path, *, error_code: str) -> dict[str, Any]:
    current = Path(os.path.abspath(path))
    while True:
        if current.is_symlink():
            raise ValueError(error_code + "_symlink_rejected")
        if current.parent == current:
            break
        current = current.parent
    if not path.is_file() or path.stat().st_size > MAX_EXPERIMENT_ARTIFACT_BYTES:
        raise ValueError(error_code + "_file_invalid")
    try:
        value = json.loads(path.read_text(encoding="utf-8"),
            object_pairs_hook=_unique_object,
            parse_constant=lambda item: (_ for _ in ()).throw(
                ValueError("variable_mapping_cohort_nonstandard_json:" + item)))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(error_code + "_unreadable") from exc
    if not isinstance(value, dict):
        raise ValueError(error_code + "_object_required")
    return value


def audit_variable_mapping_preflight_cohort(*, reports: list[Path],
        verifications: list[Path], allowlists: list[Path],
        roster_file: Path, task_commitment_key_file: Path,
        roster_seed: int, cycle_root: Path, journal_root: Path,
        plan_path: Path | None = None, cycle_index: int = 0,
        response_contract_version: int = 1) -> dict[str, Any]:
    if (len(reports) != 18 or len(verifications) != 18
            or len(allowlists) != 18
            or type(roster_seed) is not int
            or not 0 < roster_seed <= 2**32 - 1
            or type(response_contract_version) is not int
            or response_contract_version not in {1, 2}):
        raise ValueError("variable_mapping_cohort_input_count_invalid")
    master_key, key_digest = _read_private_variable_mapping_key(
        task_commitment_key_file)
    roster = _read_private_variable_mapping_roster(roster_file)
    roster_check = verify_variable_mapping_application_roster_v2(master_key,
        roster_seed=roster_seed, roster=roster)
    rows = roster.get("pairs")
    if not isinstance(rows, list) or len(rows) != 18:
        raise ValueError("variable_mapping_cohort_roster_invalid")
    expected_ids = {row["pair_id"] for row in rows}
    if len(expected_ids) != 18:
        raise ValueError("variable_mapping_cohort_roster_pair_ids_invalid")

    trials: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    seen_seeds: set[int] = set()
    seen_arm_order_seeds: set[str] = set()
    seen_task_digests: set[str] = set()
    seen_protocol_digests: set[str] = set()
    seen_report_digests: set[str] = set()
    order_counts = {"examples_included_first": 0,
        "examples_omitted_first": 0}
    shared: dict[str, Any] | None = None
    for report_path, verification_path, allowlist_path in zip(
            reports, verifications, allowlists, strict=True):
        report = _read_cohort_object(report_path,
            error_code="variable_mapping_cohort_report")
        pair_id = report.get("variable_mapping_pair_id")
        seed = report.get("task_generation_seed")
        if (not isinstance(pair_id, str) or pair_id not in expected_ids
                or pair_id in seen_ids or type(seed) is not int
                or seed in seen_seeds
                or report.get("task_family_id") !=
                    VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY
                or report.get("transfer_probe_count") != 12
                or report.get("variable_mapping_roster_digest") !=
                    roster_check["roster_digest"]
                or report.get("task_commitment_key_file_sha256") != key_digest
                or report.get("protocol_persisted") is not True
                or report.get("source_history_mutated") is not False
                or report.get("model_loaded") is not False
                or report.get("model_invoked") is not False
                or report.get("inference_performed") is not False
                or report.get("learning_established") is not False
                or report.get("authority") is not False):
            raise ValueError("variable_mapping_cohort_report_binding_invalid")
        arm_seed = report.get("arm_order_seed")
        if (not isinstance(arm_seed, str) or len(arm_seed) != 64
                or any(c not in "0123456789abcdef" for c in arm_seed)
                or arm_seed in seen_arm_order_seeds
                or report.get("arm_order_policy") !=
                    "independent_os_random_seed_v1"):
            raise ValueError("variable_mapping_cohort_arm_order_seed_invalid")
        verification = _read_cohort_object(verification_path,
            error_code="variable_mapping_cohort_verification")
        reconstructed = verify_variable_mapping_application_preflight(
            cycle_root=cycle_root, journal_root=journal_root,
            report_path=report_path, seed=seed, roster_file=roster_file,
            task_commitment_key_file=task_commitment_key_file,
            roster_seed=roster_seed, pair_id=pair_id,
            history_record_allowlist_file=allowlist_path,
            response_contract_version=response_contract_version,
            plan_path=plan_path, cycle_index=cycle_index)
        if verification != reconstructed:
            raise ValueError(
                "variable_mapping_cohort_verification_reconstruction_mismatch")
        protocol = report.get("historical_examples_protocol")
        if not isinstance(protocol, dict):
            raise ValueError("variable_mapping_cohort_protocol_missing")
        task_digest = report.get("task_digest")
        protocol_digest = report.get("protocol_digest")
        report_digest = _digest(report)
        if (not isinstance(task_digest, str) or task_digest in seen_task_digests
                or protocol.get("task_digest") != task_digest
                or protocol.get("protocol_digest") != protocol_digest
                or not isinstance(protocol_digest, str)
                or protocol_digest in seen_protocol_digests
                or report_digest in seen_report_digests):
            raise ValueError("variable_mapping_cohort_task_or_protocol_collision")
        protocol_conditions = protocol.get("conditions")
        if (not isinstance(protocol_conditions, list)
                or len(protocol_conditions) != 2
                or set(protocol_conditions) != {
                    "examples_included", "examples_omitted"}):
            raise ValueError("variable_mapping_cohort_conditions_invalid")
        order_counts["examples_included_first" if protocol_conditions[0]
            == "examples_included" else "examples_omitted_first"] += 1
        shared_bindings = {key: report.get(key) for key in (
            "cycle_root_id", "source_receipt_id", "source_receipt_digest",
            "source_model_identity_digest", "snapshot_id", "snapshot_digest",
            "generation_config_digest", "task_family_id",
            "variable_mapping_roster_digest",
            "task_commitment_key_file_sha256", "owner_prompt_char_budget",
            "source_max_input_chars")}
        shared_bindings["transfer_response_contract_version"] = report.get(
            "transfer_response_contract_version", 1)
        if "model_identity_backend_seed" in report:
            shared_bindings["model_identity_backend_seed"] = report[
                "model_identity_backend_seed"]
        if shared is None:
            shared = shared_bindings
        elif shared_bindings != shared:
            raise ValueError("variable_mapping_cohort_shared_configuration_mismatch")
        trials.append({"pair_id": pair_id,
            "task_generation_seed": seed,
            "report_digest": report_digest,
            "verification_digest": _digest(verification),
            "task_digest": task_digest,
            "protocol_digest": protocol_digest,
            "arm_order_seed_digest": _digest(arm_seed),
            "arm_order": list(protocol_conditions),
            "probe_binding_set_digest": _digest(
                sorted(protocol.get("probe_binding_digests", ()))),
            "pair_preview_digest": report.get("owner_prompt_pair_preview_digest")})
        seen_ids.add(pair_id)
        seen_seeds.add(seed)
        seen_arm_order_seeds.add(arm_seed)
        seen_task_digests.add(task_digest)
        seen_protocol_digests.add(protocol_digest)
        seen_report_digests.add(report_digest)
    if seen_ids != expected_ids:
        raise ValueError("variable_mapping_cohort_pair_coverage_invalid")
    if order_counts != {"examples_included_first": 9,
            "examples_omitted_first": 9}:
        raise ValueError("variable_mapping_cohort_arm_order_balance_invalid")
    trials.sort(key=lambda row: row["pair_id"])
    semantic = {"schema_version":
            "sentientos.variable_mapping_preflight_cohort_audit:v1",
        "roster_digest": roster_check["roster_digest"],
        "trial_count": len(trials), "shared_configuration": shared,
        "arm_order_counts": order_counts, "trials": trials,
        "source_receipts_ready": True,
        "inference_performed": False, "learning_established": False,
        "authority": False}
    return {**semantic, "cohort_digest": _digest(semantic)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports", type=Path, nargs=18, required=True)
    parser.add_argument("--verifications", type=Path, nargs=18, required=True)
    parser.add_argument("--history-record-allowlists", type=Path, nargs=18,
        required=True)
    parser.add_argument("--roster-file", type=Path, required=True)
    parser.add_argument("--task-commitment-key-file", type=Path, required=True)
    parser.add_argument("--roster-seed", type=int, required=True)
    parser.add_argument("--cycle-root", type=Path, required=True)
    parser.add_argument("--journal-root", type=Path, required=True)
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--cycle-index", type=int, default=0)
    parser.add_argument("--response-contract-version", type=int, choices=(1, 2),
        default=1)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = audit_variable_mapping_preflight_cohort(reports=args.reports,
        verifications=args.verifications, allowlists=args.history_record_allowlists,
        roster_file=args.roster_file,
        task_commitment_key_file=args.task_commitment_key_file,
        roster_seed=args.roster_seed, cycle_root=args.cycle_root,
        journal_root=args.journal_root, plan_path=args.plan,
        cycle_index=args.cycle_index,
        response_contract_version=args.response_contract_version)
    encoded = json.dumps(report, sort_keys=True, indent=2) + "\n"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(encoded)
    print(json.dumps({"cohort_digest": report["cohort_digest"],
        "trial_count": report["trial_count"],
        "inference_performed": False, "authority": False}, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ValueError as exc:
        print(f"variable-mapping cohort audit failed: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
