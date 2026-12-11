"""Freeze exact CPU answers from current target support, without history."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import sys
from pathlib import Path
from typing import Any, Mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work.executable_developmental_candidate import (
    AFFINE_FAMILY, _OPTIONAL_FALSE_POSTURE_FIELDS,
    _PUBLIC_DESCRIPTOR_FIELDS, _PUBLIC_REQUEST_FIELDS,
    _REQUIRED_FALSE_POSTURE_FIELDS, _contains_forbidden_field, _digest,
    _is_sha256_digest, evaluate, induce,
)
from work.negative_guidance_intervention import digest


MAX_INPUT_BYTES = 4_000_000
TARGET_TASK_COUNT = 9
TARGET_PROBE_COUNT = 12


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _read_object(path: Path) -> tuple[dict[str, Any], bytes]:
    if path.is_symlink() or not path.is_file():
        raise ValueError("support_baseline_input_path_invalid")
    raw = path.read_bytes()
    if len(raw) > MAX_INPUT_BYTES:
        raise ValueError("support_baseline_input_too_large")
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("support_baseline_input_json_invalid") from exc
    if (not isinstance(value, dict)
            or _canonical(value) + b"\n" != raw):
        raise ValueError("support_baseline_input_not_canonical_object")
    return value, raw


def _private_directory(path: Path) -> Path:
    if path.is_symlink():
        raise ValueError("support_baseline_directory_invalid")
    resolved = path.resolve(strict=True)
    metadata = resolved.stat()
    if (not resolved.is_dir()
            or metadata.st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
        raise ValueError("support_baseline_directory_not_private")
    return resolved


def _safe_file(root: Path, relative: Path) -> Path:
    current = root
    for part in relative.parts:
        current = current / part
        if current.is_symlink():
            raise ValueError("support_baseline_input_path_invalid")
    if not current.is_file():
        raise ValueError("support_baseline_input_path_invalid")
    return current


def _validate_public_request_envelope(request: Mapping[str, Any]) -> None:
    """Reject private or malformed fields before any sparse-support branch."""
    descriptor = request.get("task_descriptor")
    if (not isinstance(descriptor, Mapping)
            or request.get("schema_version")
                != "sentientos.affine_verified_guideline_request:v1"
            or not isinstance(request.get("target_support_examples"), list)
            or len(request["target_support_examples"]) > 16
            or _contains_forbidden_field(request)
            or not set(request).issubset(_PUBLIC_REQUEST_FIELDS)
            or not set(descriptor).issubset(_PUBLIC_DESCRIPTOR_FIELDS)
            or any(request.get(field) is not False
                for field in _REQUIRED_FALSE_POSTURE_FIELDS)
            or any(field in request and request.get(field) is not False
                for field in _OPTIONAL_FALSE_POSTURE_FIELDS)
            or request.get("target_probes_included") is not True
            or not _is_sha256_digest(descriptor.get("task_digest"))):
        raise ValueError("support_baseline_request_not_public")
    if ("request_digest" in request
            and request["request_digest"] != _digest({
                key: value for key, value in request.items()
                if key != "request_digest"})):
        raise ValueError("support_baseline_request_digest_invalid")


def prepare(*, cohort: Path, workspace: Path, output: Path) -> dict[str, Any]:
    """Produce a private support-only baseline receipt without scoring keys."""
    workspace = _private_directory(workspace)
    cohort = _private_directory(cohort)
    if workspace not in cohort.parents:
        raise ValueError("support_baseline_cohort_outside_workspace")
    if output.exists() or output.is_symlink():
        raise ValueError("support_baseline_output_exists")
    output_parent = _private_directory(output.parent)
    if workspace not in output_parent.parents and output_parent != workspace:
        raise ValueError("support_baseline_output_outside_workspace")

    baseline_tasks = []
    seen_digests: set[str] = set()
    request_bindings = []
    for pair_index in range(1, TARGET_TASK_COUNT + 1):
        request_path = _safe_file(cohort, Path("contexts")
            / f"context-pair-{pair_index:02d}"
            / f"magnitude-pair-{pair_index:02d}-high"
            / "target-request" / "target-request.json")
        request, request_raw = _read_object(request_path)
        _validate_public_request_envelope(request)
        descriptor = request.get("task_descriptor")
        task_digest = (descriptor.get("task_digest")
            if isinstance(descriptor, Mapping) else None)
        if (not isinstance(task_digest, str)
                or not task_digest.startswith("sha256:")
                or len(task_digest) != 71
                or any(character not in "0123456789abcdef"
                    for character in task_digest[7:])
                or task_digest in seen_digests
                or descriptor.get("task_family_id") != AFFINE_FAMILY):
            raise ValueError("support_baseline_request_binding_invalid")
        seen_digests.add(task_digest)

        support = request.get("target_support_examples")
        probes = descriptor.get("probe_inputs")
        if (not isinstance(support, list) or not isinstance(probes, list)
                or len(probes) != TARGET_PROBE_COUNT
                or any(type(value) is not int for value in probes)
                or len(set(probes)) != TARGET_PROBE_COUNT
                or type(descriptor.get("probe_count")) is not int
                or descriptor.get("probe_count") != TARGET_PROBE_COUNT):
            raise ValueError("support_baseline_request_scope_invalid")
        support_pairs: dict[int, int] = {}
        conflicting_inputs = set()
        redundant_support_rows = 0
        unique_support_rows = []
        for row in support:
            if (not isinstance(row, Mapping)
                    or set(row) != {"probe_input", "observed_answer",
                        "evaluator_correct"}
                    or type(row.get("probe_input")) is not int
                    or type(row.get("observed_answer")) is not int
                    or row.get("evaluator_correct") is not True):
                raise ValueError("support_baseline_support_evidence_invalid")
            input_value = row["probe_input"]
            if (input_value in support_pairs
                    and support_pairs[input_value] != row["observed_answer"]):
                conflicting_inputs.add(input_value)
            if input_value in support_pairs:
                redundant_support_rows += 1
            else:
                support_pairs[input_value] = row["observed_answer"]
                unique_support_rows.append(dict(row))
        support_inputs = set(support_pairs)
        if support_inputs.intersection(probes):
            raise ValueError("support_baseline_support_probe_overlap")
        if conflicting_inputs:
            status = "conflicting_current_support"
            compatible_rule_count = 0
            answers: list[int | None] = [None] * len(probes)
        elif len(support_inputs) < 2:
            status = "underdetermined_current_support"
            compatible_rule_count = None
            answers = [None] * len(probes)
        else:
            fit_request = dict(request)
            fit_request["target_support_examples"] = unique_support_rows
            if "request_digest" in fit_request:
                fit_request["request_digest"] = _digest({
                    key: value for key, value in fit_request.items()
                    if key != "request_digest"})
            induction = induce(fit_request)
            candidate = induction.get("candidate")
            status = induction.get("status")
            compatible_rule_count = induction.get("compatible_rule_count")
            if status == "unique_bounded_candidate_induced":
                mechanism = (candidate.get("mechanism")
                    if isinstance(candidate, Mapping) else None)
                if (not isinstance(mechanism, Mapping)
                        or any(type(value) is not int for value in probes)):
                    raise ValueError("support_baseline_unique_candidate_invalid")
                answers = [evaluate(mechanism, probe) for probe in probes]
            else:
                answers = [None] * len(probes)
                if status == "no_rule_in_declared_dsl_fits_support":
                    status = "inconsistent_or_outside_declared_affine_dsl"
        baseline_tasks.append({
            "task_digest": task_digest,
            "pair_index": pair_index,
            "public_request_sha256": hashlib.sha256(request_raw).hexdigest(),
            "support_example_count": len(support) if isinstance(support, list) else 0,
            "distinct_evaluator_correct_input_count": len(support_inputs),
            "redundant_identical_support_row_count": redundant_support_rows,
            "probe_count": len(probes) if isinstance(probes, list) else 0,
            "induction_status": status,
            "compatible_rule_count": compatible_rule_count,
            "answers": answers,
        })
        request_bindings.append({"task_digest": task_digest,
            "request_sha256": hashlib.sha256(request_raw).hexdigest()})

    if len(baseline_tasks) != TARGET_TASK_COUNT:
        raise ValueError("support_baseline_task_count_invalid")
    body = {
        "schema_version": "sentientos.history_rule_support_only_cpu_baseline:v1",
        "status": "current_support_only_cpu_answers_frozen",
        "policy": "bounded_affine_fit_from_current_public_support_then_exact_execution",
        "target_request_roster_digest": digest(request_bindings),
        "baseline_implementation_sha256": hashlib.sha256(
            Path(__file__).read_bytes()).hexdigest(),
        "bounded_inducer_sha256": hashlib.sha256(
            (Path(__file__).resolve().parents[1] / "work"
                / "executable_developmental_candidate.py").read_bytes()).hexdigest(),
        "task_count": TARGET_TASK_COUNT,
        "tasks": baseline_tasks,
        "support_rows_treated_as_evaluator_correct_claims": True,
        "support_label_oracle_independently_validated": False,
        "historical_source_candidate_read": False,
        "task_family_mapping_registry_read": False,
        "support_oracle_read": False,
        "target_scoring_key_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
    }
    result = {**body, "baseline_digest": digest(body)}
    output = output_parent / output.name
    raw = _canonical(result) + b"\n"
    descriptor = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"status": result["status"], "output": str(output),
        "baseline_digest": result["baseline_digest"],
        "task_count": len(baseline_tasks),
        "unique_fit_count": sum(row["induction_status"]
            == "unique_bounded_candidate_induced" for row in baseline_tasks),
        "answer_keys_read": False, "model_inference_performed": False}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", type=Path, required=True)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(cohort=args.cohort, workspace=args.workspace,
        output=args.output), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
