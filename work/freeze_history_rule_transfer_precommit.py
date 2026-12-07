"""Freeze controlled history-rule cohort inputs before source resolution.

The artifact pins the existing deterministic target builder, source-record
roster, candidate digest commitment, seed, task ranges, and rule roster. It
contains no task outputs or answer keys. Its ordering claim is an operator
attestation; a digest alone cannot prove when the file was created.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import stat
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work.prepare_history_rule_transfer_cohort import (
    EXPECTED_SOURCE_CANDIDATE, MAX_PROBE_POPULATION,
    MIN_PROBE_POPULATION, NEGATIVE_RULES, NEGATIVE_TARGET_COUNT,
    POSITIVE_TARGET_COUNT,
)
from work.negative_guidance_intervention import digest


SCHEMA = "sentientos.history_rule_transfer_precommit:v1"
BUILDER = Path(__file__).with_name("prepare_history_rule_transfer_cohort.py")
PROTOCOL = Path(__file__).with_name(
    "prospective_history_rule_behavior_protocol_20261208.md")
IMPLEMENTATION_FILES = (
    "work/prepare_history_rule_transfer_cohort.py",
    "work/freeze_history_rule_transfer_precommit.py",
    "work/prepare_history_rule_transfer_prompts_v7.py",
    "work/audit_history_rule_transfer_probe_novelty.py",
    "work/prepare_history_rule_response_inference.py",
    "work/run_modular_guideline_answer_comparison.py",
    "work/score_modular_guideline_answer_comparison.py",
    "work/summarize_history_rule_response_effect.py",
    "work/verify_history_rule_transfer_prompt_freeze.py",
    "work/token_match_history_rule_response_prompts.py",
    "work/experience_induction_target_evaluation.py",
    "work/audit_token_matched_representation_prompts.py",
    "work/run_modular_rule_application_cohort.py",
    "work/verified_history_support_evidence.py",
    "work/verified_guideline_applicability.py",
    "work/executable_developmental_candidate.py",
    "work/audit_affine_support_owner_receipts.py",
    "work/negative_guidance_intervention.py",
    "sentientos/developmental_model_replacement_experiment.py",
    "sentientos/resident_developmental_cognition.py",
    "sentientos/resident_developmental_writeback.py",
    "sentientos/developmental_history_intervention_experiment.py",
    "sentientos/rootless_experimental_ollama_epistemic_session.py",
    "sentientos/governed_local_model_invocation.py",
    "sentientos/local_model_authority.py",
    "sentientos/local_runtime_provisioning.py",
)


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _private_directory(path: Path) -> Path:
    if path.is_symlink():
        raise ValueError("history_precommit_directory_invalid")
    resolved = path.resolve(strict=True)
    metadata = resolved.stat()
    if (not resolved.is_dir()
            or metadata.st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
        raise ValueError("history_precommit_directory_not_private")
    return resolved


def _implementation_sha256() -> dict[str, str]:
    repository = Path(__file__).resolve().parents[1]
    output = {}
    for relative in IMPLEMENTATION_FILES:
        path = repository / relative
        if path.is_symlink() or not path.is_file():
            raise ValueError("history_precommit_implementation_source_invalid")
        output[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    return output


def freeze(*, output: Path, workspace: Path, record_ids: tuple[str, ...],
        seed: int, probe_min: int = 1001, probe_max: int = 10001) -> dict[str, Any]:
    if os.name != "posix":
        raise ValueError("history_precommit_posix_environment_required")
    workspace = _private_directory(workspace)
    if (output.exists() or output.is_symlink()
            or type(seed) is not int or not 0 <= seed <= 2**32 - 1
            or type(probe_min) is not int or type(probe_max) is not int
            or probe_min >= probe_max
            or probe_max - probe_min < MIN_PROBE_POPULATION
            or probe_max - probe_min > MAX_PROBE_POPULATION
            or len(record_ids) not in {1, 2}
            or any(not isinstance(value, str)
                or re.fullmatch(r"devrec-[0-9a-f]{24}", value) is None
                for value in record_ids)
            or len(set(record_ids)) != len(record_ids)):
        raise ValueError("history_precommit_inputs_invalid")
    output_parent = _private_directory(output.parent)
    if workspace not in output_parent.parents and output_parent != workspace:
        raise ValueError("history_precommit_output_outside_workspace")
    output = output_parent / output.name
    for source in (BUILDER, PROTOCOL):
        if source.is_symlink() or not source.is_file():
            raise ValueError("history_precommit_source_file_invalid")
    body = {
        "schema_version": SCHEMA,
        "status": "history_target_inputs_frozen_ordering_unverified",
        "source_record_ids": list(record_ids),
        "source_candidate_digest_commitment": EXPECTED_SOURCE_CANDIDATE,
        "source_family": "rootless_integer_affine_transfer_wide_range_v7",
        "target_family": "integer_affine_prediction",
        "generation_seed": seed,
        "probe_input_range_exclusive": [probe_min, probe_max],
        "positive_target_count": POSITIVE_TARGET_COUNT,
        "negative_target_count": NEGATIVE_TARGET_COUNT,
        "negative_rule_roster": [list(rule) for rule in NEGATIVE_RULES],
        "builder_sha256": hashlib.sha256(BUILDER.read_bytes()).hexdigest(),
        "implementation_sha256": _implementation_sha256(),
        "protocol_sha256": hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(),
        "runtime_identity": {
            "implementation": sys.implementation.name,
            "python_version": platform.python_version(),
            "python_build": list(platform.python_build()),
            "system": platform.system(),
            "machine": platform.machine(),
        },
        "ordering_attestation": "operator_asserted_created_before_source_candidate_inspection",
        "ordering_attestation_authenticated": False,
        "manual_target_mapping_edits_permitted": False,
        "abort_if_candidate_mismatches_commitment": True,
        "abort_conditions": [
            "source_record_or_score_owner_revalidation_failure",
            "candidate_digest_does_not_match_commitment",
            "candidate_is_not_unique_bounded_affine_rule",
            "target_sampling_constraints_cannot_be_satisfied",
            "source_target_probe_or_support_overlap",
            "support_owner_receipt_or_target_roster_invalid",
            "expected_three_matches_and_six_mismatches_not_verified",
        ],
        "answer_keys_read": False,
        "target_outputs_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
    }
    result = {**body, "precommit_digest": digest(body)}
    raw = _canonical(result) + b"\n"
    descriptor = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"status": result["status"],
        "precommit_digest": result["precommit_digest"],
        "builder_sha256": result["builder_sha256"],
        "ordering_attestation_authenticated": False,
        "answer_keys_read": False,
        "model_inference_performed": False}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--record-id", action="append", required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--probe-min", type=int, default=1001)
    parser.add_argument("--probe-max", type=int, default=10001)
    args = parser.parse_args()
    print(json.dumps(freeze(output=args.output, workspace=args.workspace,
        record_ids=tuple(args.record_id), seed=args.seed,
        probe_min=args.probe_min, probe_max=args.probe_max), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
