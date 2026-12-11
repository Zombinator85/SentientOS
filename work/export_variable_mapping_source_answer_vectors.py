"""Publish receipt-bound answer vectors from a completed synthetic source cohort.

The exporter consumes private source plans, owner scores, cycle receipts, and
candidate-audit inputs. Its public artifact contains only expected and observed
answer vectors with opaque per-task references; it excludes probe values,
mapping identifiers, source task IDs, prompts, and held-out materials.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
from typing import Any, Mapping

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.prepare_variable_mapping_source_task import (
    _require_private_directory,
    load_verified_source_cohort_plan,
    load_verified_source_task_plan,
)
from scripts.preflight_resident_historical_examples_pair import (
    _read_private_variable_mapping_key,
    _read_private_variable_mapping_roster,
    VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
)
from sentientos.developmental_model_replacement_experiment import (
    verify_variable_mapping_application_roster,
)
from sentientos.governed_local_model_invocation import validate_receipt
from work.audit_variable_mapping_history_candidates import audit as audit_candidates
from work.negative_guidance_intervention import digest


ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = (ROOT / "artifacts" / "experiments").resolve()
SOURCE_RUN_CONDITIONS = (
    "history_present", "history_withheld", "history_restored")
SOURCE_COHORT_SHAPES = {
    "sentientos.variable_mapping_source_cohort_plan:v4": {
        "source_slots": 36, "source_runs_per_pair": 2,
        "probes_per_source_task": 2, "artifact_schema":
            "sentientos.variable_mapping_source_answer_vectors:v1"},
    "sentientos.variable_mapping_source_cohort_plan:v6": {
        "source_slots": 54, "source_runs_per_pair": 3,
        "probes_per_source_task": 14, "artifact_schema":
            "sentientos.variable_mapping_source_answer_vectors:v2"},
    "sentientos.variable_mapping_source_cohort_plan:v7": {
        "source_slots": 54, "source_runs_per_pair": 3,
        "probes_per_source_task": 14, "artifact_schema":
            "sentientos.variable_mapping_source_answer_vectors:v2"},
}
MAX_RECEIPT_BYTES = 16 * 1024 * 1024
MAX_OUTPUT_BYTES = 1024


def _read_json(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_RECEIPT_BYTES:
        raise ValueError("source_vector_input_file_invalid")
    raw = path.read_bytes()

    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("source_vector_duplicate_json_key")
            result[key] = value
        return result

    value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
        parse_constant=lambda item: (_ for _ in ()).throw(
            ValueError("source_vector_nonfinite_json_number")))
    if not isinstance(value, dict):
        raise ValueError("source_vector_json_object_required")
    return value


def _canonical_bytes(value: Mapping[str, Any]) -> bytes:
    return json.dumps(dict(value), sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _verified_legacy_audit_relation(saved: Mapping[str, Any],
        current: Mapping[str, Any]) -> str:
    saved_body = {key: value for key, value in saved.items()
        if key != "audit_digest"}
    current_body = {key: value for key, value in current.items()
        if key != "audit_digest"}
    if (saved.get("audit_digest") != digest(saved_body)
            or current.get("audit_digest") != digest(current_body)):
        raise ValueError("source_vector_audit_digest_invalid")
    if dict(saved) == dict(current):
        return "saved_audit_exactly_reconstructed"
    current_without_added_field = {
        key: value for key, value in current_body.items()
        if key != "source_runs_per_pair"}
    if ("source_runs_per_pair" not in current_body
            or saved_body != current_without_added_field
            or digest(current_without_added_field) != saved.get("audit_digest")):
        raise ValueError("source_vector_saved_audit_reconstruction_mismatch")
    return "saved_audit_reconstructed_with_current_source_runs_per_pair_field"


def _parse_answer_vector(output_text: Any, expected_count: int, task: Any
        ) -> tuple[str, list[int | None] | None]:
    if not isinstance(output_text, str):
        return "invalid_output", None
    if len(output_text.encode("utf-8")) > MAX_OUTPUT_BYTES:
        return "invalid_output", None

    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("source_vector_duplicate_response_key")
            result[key] = value
        return result

    try:
        parsed = json.loads(output_text, object_pairs_hook=unique_object,
            parse_constant=lambda item: (_ for _ in ()).throw(
                ValueError("source_vector_nonfinite_response_number")))
    except (json.JSONDecodeError, TypeError, ValueError, RecursionError):
        return "invalid_output", None
    expected_fields = {"answers"}
    if task.family_contract_version in {5, 6}:
        expected_fields.add("confidence_basis_points")
    if (not isinstance(parsed, dict) or set(parsed) != expected_fields
            or not isinstance(parsed["answers"], list)
            or len(parsed["answers"]) != expected_count
            or any(value is not None and type(value) is not int
                for value in parsed["answers"])):
        return "invalid_output", None
    if task.family_contract_version in {5, 6}:
        confidence = parsed["confidence_basis_points"]
        if (not isinstance(confidence, list) or len(confidence) != expected_count
                or any(value is not None and (type(value) is not int
                    or not 0 <= value <= 10_000) for value in confidence)
                or any(answer is None and confidence_value is not None
                    for answer, confidence_value in zip(parsed["answers"],
                        confidence, strict=True))):
            return "invalid_output", None
    return "valid_answer_vector", parsed["answers"]

def _validate_output_path(output: Path, private_roots: list[Path]) -> Path:
    if not output.is_absolute():
        raise ValueError("source_vector_output_path_must_be_absolute")
    parent = output.parent.resolve(strict=True)
    target = parent / output.name
    if output.is_symlink() or target.exists():
        raise ValueError("source_vector_output_must_be_new_regular_path")
    resolved_artifacts = ARTIFACTS.resolve(strict=True)
    if resolved_artifacts not in target.parents:
        raise ValueError("source_vector_output_must_be_under_experiment_artifacts")
    for private in private_roots:
        root = private.resolve(strict=True)
        if target == root or root in target.parents or target in root.parents:
            raise ValueError("source_vector_output_overlaps_private_input")
    return target


def export_vectors(*, source_root: Path, cycle_root: Path,
        output_path: Path) -> dict[str, Any]:
    source_root = _require_private_directory(source_root)
    if cycle_root.is_symlink() or not cycle_root.is_dir():
        raise ValueError("source_vector_cycle_index_root_invalid")
    cycle_root = cycle_root.resolve(strict=True)
    cohort_plan_path = source_root / "plans" / "source-cohort-plan.json"
    roster_path = source_root / "roster" / "variable-mapping-private-roster.json"
    key_path = source_root / "roster" / "variable-mapping-task-commitment.key"
    roster_receipt_path = source_root / "roster-generation-receipt.json"
    saved_audit_path = source_root / "candidate-audit.json"
    for path in (cohort_plan_path, roster_path, key_path,
            roster_receipt_path, saved_audit_path):
        if path.is_symlink() or not path.is_file():
            raise ValueError("source_vector_private_cohort_input_missing")

    key, key_file_sha256 = _read_private_variable_mapping_key(key_path)
    roster = _read_private_variable_mapping_roster(roster_path)
    roster_receipt = _read_json(roster_receipt_path)
    if (roster_receipt.get("roster_digest") != roster.get("roster_digest")
            or roster_receipt.get("task_commitment_key_file_sha256")
                != key_file_sha256.removeprefix("sha256:")):
        raise ValueError("source_vector_roster_receipt_binding_invalid")
    roster_seed = roster_receipt.get("roster_seed")
    checked_roster = verify_variable_mapping_application_roster(
        key, roster_seed=roster_seed, roster=roster)
    if (checked_roster.get("pair_count") != 18
            or roster.get("pair_count") != 18):
        raise ValueError("source_vector_roster_shape_invalid")

    cohort = load_verified_source_cohort_plan(
        cohort_plan_path=cohort_plan_path,
        target_plan_path=None,
        roster_path=roster_path,
        key_path=key_path)
    source_slots = cohort.get("source_slots")
    cohort_shape = SOURCE_COHORT_SHAPES.get(cohort.get("schema_version"))
    expected_source_slots = (cohort_shape["source_slots"]
        if cohort_shape is not None else None)
    if (cohort_shape is None
            or cohort.get("source_slot_count") != expected_source_slots
            or cohort.get("pair_count") != 18
            or not isinstance(source_slots, list)
            or len(source_slots) != expected_source_slots
            or any(type(slot.get("source_run_index")) is not int
                or not 1 <= slot["source_run_index"]
                    <= cohort_shape["source_runs_per_pair"]
                for slot in source_slots if isinstance(slot, Mapping))
            or any(not isinstance(slot, Mapping) for slot in source_slots)):
        raise ValueError("source_vector_source_only_cohort_required")

    plan_paths: list[Path] = []
    run_roots: list[Path] = []
    score_paths: list[Path] = []
    for slot in source_slots:
        relative = Path(slot["plan_path"])
        run_id = slot.get("run_id")
        if (relative.is_absolute() or ".." in relative.parts
                or not isinstance(run_id, str)
                or Path(run_id).name != run_id or "/" in run_id or "\\" in run_id):
            raise ValueError("source_vector_source_slot_path_invalid")
        plan_path = (cohort_plan_path.parent / relative).resolve(strict=True)
        run_root = _require_private_directory(cycle_root / run_id)
        plan_paths.append(plan_path)
        run_roots.append(run_root)
        score_paths.append(run_root / "variable-mapping-source-task-score.json")

    current_audit = audit_candidates(
        roster_path=roster_path,
        key_path=key_path,
        roster_seed=roster_seed,
        cohort_plan_path=cohort_plan_path,
        plan_paths=plan_paths,
        score_paths=score_paths,
        run_roots=run_roots)
    saved_audit = _read_json(saved_audit_path)
    audit_relation = _verified_legacy_audit_relation(saved_audit, current_audit)
    if (current_audit.get("cohort_plan_digest") !=
            cohort.get("cohort_plan_digest")
            or current_audit.get("source_task_count") != expected_source_slots
            or current_audit.get("source_runs_per_pair")
                != cohort_shape["source_runs_per_pair"]
            or current_audit.get("inference_performed") is not False
            or current_audit.get("authority") is not False):
        raise ValueError("source_vector_candidate_audit_scope_invalid")

    model_manifest_digests: set[str] = set()
    model_identity_digests: set[str] = set()
    model_configuration_digests: set[str] = set()
    records: list[dict[str, Any]] = []
    trial_refs: set[str] = set()
    for slot, plan_path, run_root in zip(
            source_slots, plan_paths, run_roots, strict=True):
        task_plan, task = load_verified_source_task_plan(
            plan_path=plan_path, roster_path=roster_path, key_path=key_path)
        if (task_plan.get("plan_digest") != slot.get("plan_digest")
                or task_plan.get("run_id") != slot.get("run_id")
                or task_plan.get("pair_id") != slot.get("pair_id")
                or task_plan.get("source_run_index") != slot.get(
                    "source_run_index")
                or task.task_family_id != VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY):
            raise ValueError("source_vector_task_plan_binding_invalid")
        if (task.response_contract_version != 1
                or task.family_contract_version not in {4, 5, 6}):
            raise ValueError("source_vector_answer_contract_unsupported")
        specification = task.specification()
        probes = specification.get("probe_inputs")
        if (not isinstance(probes, list)
                or len(probes) != cohort_shape["probes_per_source_task"]
                or any(type(value) is not int for value in probes)):
            raise ValueError("source_vector_private_probe_shape_invalid")
        expected = [task.multiplier * value + task.offset for value in probes]
        descriptor = task_plan.get("task_descriptor")
        task_digest = descriptor.get("task_digest") if isinstance(
            descriptor, Mapping) else None
        if not isinstance(task_digest, str) or re.fullmatch(
                r"sha256:[0-9a-f]{64}", task_digest) is None:
            raise ValueError("source_vector_task_commitment_missing")
        trial_ref = "source-trial-" + hashlib.sha256(
            (cohort["cohort_plan_digest"] + ":" + task_digest
                + ":public-answer-vector-"
                + cohort_shape["artifact_schema"].rsplit(":", 1)[1]
                ).encode("ascii")).hexdigest()[:24]
        if trial_ref in trial_refs:
            raise ValueError("source_vector_trial_reference_collision")
        trial_refs.add(trial_ref)

        score_path = run_root / "variable-mapping-source-task-score.json"
        score = _read_json(score_path)
        if (score.get("plan_digest") != task_plan.get("plan_digest")
                or score.get("cohort_plan_digest") != cohort.get(
                    "cohort_plan_digest")
                or score.get("task_digest") != task_digest
                or score.get("probe_count") != len(expected)):
            raise ValueError("source_vector_score_binding_invalid")
        model_manifest_digests.add(score.get("model_manifest_digest"))
        model_identity_digests.add(score.get("model_identity_digest"))
        model_configuration_digests.add(score.get("model_configuration_digest"))

        receipt_rows = score.get("source_receipts")
        if (not isinstance(receipt_rows, list) or len(receipt_rows) != 3
                or {row.get("condition_id") for row in receipt_rows
                    if isinstance(row, Mapping)} != set(SOURCE_RUN_CONDITIONS)):
            raise ValueError("source_vector_receipt_condition_set_invalid")
        condition_records: dict[str, dict[str, Any]] = {}
        receipt_root = run_root / "inference-custody" / "receipts"
        if receipt_root.is_symlink() or not receipt_root.is_dir():
            raise ValueError("source_vector_receipt_root_invalid")
        for summary in receipt_rows:
            condition = summary["condition_id"]
            receipt_id = summary.get("inference_receipt_id")
            if (not isinstance(receipt_id, str)
                    or re.fullmatch(r"lmrec-[0-9a-f]{24}", receipt_id) is None):
                raise ValueError("source_vector_receipt_id_invalid")
            receipt_path = receipt_root / (receipt_id + ".json")
            receipt = _read_json(receipt_path)
            valid, _reasons = validate_receipt(receipt)
            request = receipt.get("request")
            linkage = request.get("linkage") if isinstance(request, Mapping) else None
            session = (linkage.get("rootless_experimental_session")
                if isinstance(linkage, Mapping) else None)
            expected_history_presence = condition != "history_withheld"
            if (not valid
                    or receipt.get("receipt_id") != receipt_id
                    or receipt.get("receipt_digest") != summary.get(
                        "inference_receipt_digest")
                    or receipt.get("output_digest") != summary.get("output_digest")
                    or receipt.get("output_text") is None
                    or not isinstance(request, Mapping)
                    or request.get("request_digest") != summary.get("request_digest")
                    or not isinstance(linkage, Mapping)
                    or linkage.get("condition_id") != condition
                    or type(linkage.get("history_present")) is not bool
                    or linkage.get("history_present") is not expected_history_presence
                    or not isinstance(session, Mapping)
                    or session.get("run_id") != run_root.name):
                raise ValueError("source_vector_receipt_condition_binding_invalid")
            response_status, observed = _parse_answer_vector(
                receipt.get("output_text"), len(expected), task)
            condition_records[condition] = {
                "response_status": response_status,
                "observed_answers": observed,
                "receipt_digest": receipt["receipt_digest"],
            }
        if set(condition_records) != set(SOURCE_RUN_CONDITIONS):
            raise ValueError("source_vector_condition_records_incomplete")
        records.append({
            "trial_ref": trial_ref,
            "expected_answers": expected,
            "conditions": condition_records,
        })

    if (len(records) != expected_source_slots
            or len(trial_refs) != expected_source_slots
            or len(model_manifest_digests) != 1
            or len(model_identity_digests) != 1
            or len(model_configuration_digests) != 1
            or any(not isinstance(value, str) for value in (
                *model_manifest_digests, *model_identity_digests,
                *model_configuration_digests))):
        raise ValueError("source_vector_cohort_model_or_slot_consistency_invalid")
    records.sort(key=lambda row: row["trial_ref"])

    body: dict[str, Any] = {
        "schema_version": cohort_shape["artifact_schema"],
        "scope": "synthetic_variable_mapping_source_tasks_with_observed_local_model_outputs",
        "source_cohort_plan_digest": cohort["cohort_plan_digest"],
        "source_repository_revision": current_audit["source_repository_revision"],
        "source_audit": {
            "saved_digest": saved_audit["audit_digest"],
            "recomputed_digest": current_audit["audit_digest"],
            "reconstruction_relation": audit_relation,
            "source_task_count": current_audit["source_task_count"],
            "source_runs_per_pair": current_audit["source_runs_per_pair"],
            "candidate_available_count": current_audit[
                "candidate_available_count"],
            "candidate_match_count": current_audit["candidate_match_count"],
            "candidate_mismatch_count": current_audit[
                "candidate_mismatch_count"],
            "unscorable_pair_count": current_audit["unscorable_pair_count"],
            "status_counts": current_audit["status_counts"],
        },
        "model_manifest_digest": next(iter(model_manifest_digests)),
        "model_identity_digest": next(iter(model_identity_digests)),
        "model_configuration_digest": next(iter(model_configuration_digests)),
        "condition_ids": list(SOURCE_RUN_CONDITIONS),
        "records": records,
        "source_inference_performed": True,
        "inference_performed_during_export": False,
        "held_out_tasks_or_answers_included": False,
        "probe_values_included": False,
        "mapping_ids_or_parameters_included": False,
        "pair_linkage_included": False,
        "prompt_text_or_task_keys_included": False,
        "resident_history_store_modified": False,
        "learning_established": False,
        "authority": False,
    }
    if cohort_shape["artifact_schema"] == (
            "sentientos.variable_mapping_source_answer_vectors:v2"):
        body.update({
            "source_task_count": expected_source_slots,
            "source_runs_per_pair": cohort_shape["source_runs_per_pair"],
            "probes_per_source_task": cohort_shape["probes_per_source_task"],
        })
    if (len(body["records"]) != expected_source_slots
            or any(set(row) != {"trial_ref", "expected_answers", "conditions"}
                or set(row["conditions"]) != set(SOURCE_RUN_CONDITIONS)
                or any(set(value) != {"response_status", "observed_answers",
                    "receipt_digest"} for value in row["conditions"].values())
                for row in records)):
        raise ValueError("source_vector_public_shape_invalid")
    return {**body, "artifact_digest": "sha256:" + digest(body).removeprefix(
        "sha256:")}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True,
        help="owner-private v4 or v6 source cohort root containing plans, "
            "roster, and audit")
    parser.add_argument("--cycle-root", type=Path, required=True,
        help="owner-private developmental-cognition-cycles root")
    parser.add_argument("--output", type=Path, required=True,
        help="new file under repository artifacts/experiments")
    args = parser.parse_args()
    try:
        output = _validate_output_path(args.output, [args.source_root,
            args.cycle_root])
        report = export_vectors(source_root=args.source_root,
            cycle_root=args.cycle_root, output_path=output)
        raw = json.dumps(report, sort_keys=True, indent=2,
            ensure_ascii=False, allow_nan=False).encode("utf-8") + b"\n"
        descriptor = os.open(output,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
            0o644)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        parser.exit(2, f"blocked: {exc}\n")
    print(json.dumps({
        "output": str(output),
        "artifact_digest": report["artifact_digest"],
        "record_count": len(report["records"]),
        "source_task_count": report["source_audit"]["source_task_count"],
        "conditions_per_task": len(report["condition_ids"]),
        "source_audit_reconstruction": report["source_audit"][
            "reconstruction_relation"],
        "inference_performed_during_export": False,
        "held_out_tasks_or_answers_included": False,
        "authority": False,
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
