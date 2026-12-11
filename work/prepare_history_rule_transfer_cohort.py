"""Freeze precommitted, owner-bound synthetic history-rule targets.

The required private precommit binds the builder and source roster before this
module resolves history. Its ordering claim remains an unauthenticated
operator attestation; the resulting transfer is controlled synthetic work.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import random
import re
import secrets
import stat
import sys
from pathlib import Path
from typing import Any, Mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.developmental_model_replacement_experiment import ObjectivePredictionTask
from work.audit_affine_support_owner_receipts import verify_cohort
from work.negative_guidance_intervention import digest
from work.verified_history_support_evidence import (
    HistorySupportEvidenceOwner,
    induce_verified_history_rule,
)
from work.verified_guideline_applicability import certify_history_rule_applicability
from sentientos.resident_developmental_cognition import _task_family_history_examples


SOURCE_FAMILY = "rootless_integer_affine_transfer_wide_range_v7"
TARGET_FAMILY = "integer_affine_prediction"
EXPECTED_SOURCE_CANDIDATE = (
    "sha256:ae61c8dfbd675c543dfd56ebf24b59b91752dc7bb1c23a5799f3a18c7e4bc4db")
NEGATIVE_RULES = ((5, 2), (-2, 7), (3, -5), (4, 19), (-5, -17), (9, 29))
POSITIVE_TARGET_COUNT = 3
NEGATIVE_TARGET_COUNT = len(NEGATIVE_RULES)
TARGET_TASK_COUNT = POSITIVE_TARGET_COUNT + NEGATIVE_TARGET_COUNT
PROBES_PER_TARGET = 12
MIN_PROBE_POPULATION = TARGET_TASK_COUNT * PROBES_PER_TARGET
MAX_PROBE_POPULATION = 100_000
PRECOMMIT_IMPLEMENTATION_FILES = (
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
DESCRIPTOR_FIELDS = {
    "task_digest", "task_digest_posture", "question", "answer_format",
    "probe_inputs", "probe_count", "task_family_id", "family_posture",
    "requires_task_family_history",
}


def canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def write(path: Path, value: Any) -> str:
    raw = canonical(value) + b"\n"
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return hashlib.sha256(raw).hexdigest()


def _precommit_implementation_sha256() -> dict[str, str]:
    repository = Path(__file__).resolve().parents[1]
    output = {}
    for relative in PRECOMMIT_IMPLEMENTATION_FILES:
        path = repository / relative
        if path.is_symlink() or not path.is_file():
            raise ValueError("history_target_precommit_source_invalid")
        output[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    return output


def _private_directory(path: Path) -> Path:
    if path.is_symlink():
        raise ValueError("history_target_cohort_path_invalid")
    resolved = path.resolve(strict=True)
    metadata = resolved.stat()
    if (not resolved.is_dir() or metadata.st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
        raise ValueError("history_target_cohort_path_not_private")
    return resolved


def _task(*, root: Path, pair: int, mapping: tuple[int, int],
        support_inputs: tuple[int, ...], probes: tuple[int, ...],
        commitment_nonce: str, builder_sha256: str) -> dict[str, Any]:
    root.mkdir(mode=0o700)
    os.chmod(root, 0o700)
    for name in ("target-request", "scoring-key", "support-key"):
        (root / name).mkdir(mode=0o700)
    multiplier, offset = mapping
    task = ObjectivePredictionTask(
        multiplier=multiplier,
        offset=offset,
        probe_input=probes[0],
        additional_probe_inputs=probes[1:],
        task_family_id=TARGET_FAMILY,
        requires_task_family_history=False,
        family_contract_version=4,
        response_contract_version=1,
        commitment_nonce=commitment_nonce,
    )
    full_descriptor = task.public_descriptor()
    descriptor = {key: value for key, value in full_descriptor.items()
        if key in DESCRIPTOR_FIELDS}
    support = [{"probe_input": x,
        "observed_answer": multiplier * x + offset,
        "evaluator_correct": True} for x in support_inputs]
    request = {
        "schema_version": "sentientos.affine_verified_guideline_request:v1",
        "task_descriptor": descriptor,
        "target_support_examples": support,
        "target_probes_included": True,
        "answer_keys_included": False,
        "candidate_authority": False,
        "model_inference_performed": False,
        "resident_integration": False,
    }
    request_path = root / "target-request" / "target-request.json"
    request_sha = write(request_path, request)
    key = {
        "schema_version": "sentientos.affine_verified_guideline_key:v1",
        "task_digest": descriptor["task_digest"],
        "multiplier": multiplier,
        "offset": offset,
        "commitment_nonce": commitment_nonce,
        "probe_inputs": list(probes),
        "expected_probe_outputs": [multiplier * x + offset for x in probes],
    }
    key_sha = write(root / "scoring-key" / "answer-key.json", key)
    support_key = {
        "schema_version": "sentientos.affine_support_owner_key:v1",
        "task_digest": descriptor["task_digest"],
        "multiplier": multiplier,
        "offset": offset,
        "commitment_nonce": commitment_nonce,
        "support_inputs": list(support_inputs),
    }
    support_key_sha = write(root / "support-key" / "support-oracle.json",
        support_key)
    support_receipt_body = {
        "schema_version": "sentientos.affine_support_owner_receipt:v1",
        "status": "support_rows_issued_by_registered_affine_task_builder",
        "task_digest": descriptor["task_digest"],
        "support_digest": digest(support),
        "support_key_file_sha256": support_key_sha,
        "public_request_file_sha256": request_sha,
        "task_builder_sha256": builder_sha256,
        "heldout_probe_outputs_included": False,
        "candidate_authority": False,
        "resident_integration": False,
    }
    support_receipt = {**support_receipt_body,
        "receipt_digest": digest(support_receipt_body)}
    support_receipt_sha = write(root / "support-key" / "support-owner-receipt.json",
        support_receipt)
    plan = {
        "schema_version": "sentientos.affine_verified_guideline_plan:v1",
        "task_digest": descriptor["task_digest"],
        "task_family_id": descriptor["task_family_id"],
        "matched_pair_index": pair,
        "matched_pair_id": f"history-transfer-context-{pair:02d}",
        "probe_scale": "high",
        "target_probe_count": len(probes),
        "target_support_example_count": len(support),
        "target_support_example_digest": digest(support),
        "target_public_request_file_sha256": request_sha,
        "private_key_file_sha256": key_sha,
        "support_key_file_sha256": support_key_sha,
        "support_owner_receipt_file_sha256": support_receipt_sha,
        "support_owner_receipt_digest": support_receipt["receipt_digest"],
        "task_builder_sha256": builder_sha256,
        "target_keys_separate_from_request": True,
        "inference_performed": False,
        "heldout_evaluation_performed": False,
        "source_target_probe_overlap_count": 0,
        "support_target_probe_overlap_count": 0,
        "candidate_authority": False,
        "resident_integration": False,
    }
    plan["plan_digest"] = digest(plan)
    write(root / "heldout-plan.json", plan)
    return {"request": request, "plan": plan, "root": root}


def prepare(*, output_root: Path, history_root: Path, cycle_index: Path,
        workspace: Path, precommit_path: Path) -> dict[str, Any]:
    if os.name != "posix":
        raise ValueError("history_target_cohort_output_invalid")
    workspace = _private_directory(workspace)
    history_root = _private_directory(history_root)
    cycle_index = _private_directory(cycle_index)
    if output_root.exists() or output_root.is_symlink():
        raise ValueError("history_target_cohort_output_invalid")
    output_parent = _private_directory(output_root.parent)
    if workspace not in output_parent.parents and output_parent != workspace:
        raise ValueError("history_target_cohort_outside_workspace")
    output_root = output_parent / output_root.name
    if precommit_path.is_symlink() or not precommit_path.is_file():
        raise ValueError("history_target_precommit_invalid")
    precommit_path = precommit_path.resolve(strict=True)
    if workspace not in precommit_path.parents:
        raise ValueError("history_target_precommit_outside_workspace")
    precommit_stat = precommit_path.stat()
    if precommit_stat.st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise ValueError("history_target_precommit_not_private")
    try:
        precommit_raw = precommit_path.read_bytes()
        precommit = json.loads(precommit_raw.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("history_target_precommit_invalid") from exc
    if canonical(precommit) + b"\n" != precommit_raw:
        raise ValueError("history_target_precommit_noncanonical")
    if not isinstance(precommit, dict):
        raise ValueError("history_target_precommit_object_required")
    precommit_body = dict(precommit)
    precommit_digest = precommit_body.pop("precommit_digest", None)
    required_precommit_fields = {
        "schema_version", "status", "source_record_ids",
        "source_candidate_digest_commitment", "source_family",
        "target_family", "generation_seed", "probe_input_range_exclusive",
        "positive_target_count", "negative_target_count",
        "negative_rule_roster", "builder_sha256", "implementation_sha256",
        "protocol_sha256", "ordering_attestation",
        "runtime_identity",
        "ordering_attestation_authenticated",
        "manual_target_mapping_edits_permitted",
        "abort_if_candidate_mismatches_commitment", "abort_conditions",
        "answer_keys_read",
        "target_outputs_read", "model_inference_performed",
        "candidate_authority", "resident_integration",
    }
    current_builder_sha256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    protocol_path = Path(__file__).with_name(
        "prospective_history_rule_behavior_protocol_20261208.md")
    if protocol_path.is_symlink() or not protocol_path.is_file():
        raise ValueError("history_target_precommit_protocol_invalid")
    protocol_sha256 = hashlib.sha256(protocol_path.read_bytes()).hexdigest()
    runtime_identity = {
        "implementation": sys.implementation.name,
        "python_version": platform.python_version(),
        "python_build": list(platform.python_build()),
        "system": platform.system(),
        "machine": platform.machine(),
    }
    if (set(precommit_body) != required_precommit_fields
            or precommit_digest != digest(precommit_body)
            or precommit.get("schema_version")
                != "sentientos.history_rule_transfer_precommit:v1"
            or precommit.get("status")
                != "history_target_inputs_frozen_ordering_unverified"
            or precommit.get("builder_sha256") != current_builder_sha256
            or precommit.get("implementation_sha256")
                != _precommit_implementation_sha256()
            or precommit.get("protocol_sha256") != protocol_sha256
            or precommit.get("runtime_identity") != runtime_identity
            or precommit.get("source_family") != SOURCE_FAMILY
            or precommit.get("target_family") != TARGET_FAMILY
            or precommit.get("source_candidate_digest_commitment")
                != EXPECTED_SOURCE_CANDIDATE
            or precommit.get("positive_target_count") != POSITIVE_TARGET_COUNT
            or precommit.get("negative_target_count") != NEGATIVE_TARGET_COUNT
            or precommit.get("negative_rule_roster")
                != [list(rule) for rule in NEGATIVE_RULES]
            or precommit.get("ordering_attestation")
                != "operator_asserted_created_before_source_candidate_inspection"
            or precommit.get("ordering_attestation_authenticated") is not False
            or precommit.get("manual_target_mapping_edits_permitted") is not False
            or precommit.get("abort_if_candidate_mismatches_commitment") is not True
            or precommit.get("abort_conditions") != [
                "source_record_or_score_owner_revalidation_failure",
                "candidate_digest_does_not_match_commitment",
                "candidate_is_not_unique_bounded_affine_rule",
                "target_sampling_constraints_cannot_be_satisfied",
                "source_target_probe_or_support_overlap",
                "support_owner_receipt_or_target_roster_invalid",
                "expected_three_matches_and_six_mismatches_not_verified",
            ]
            or precommit.get("answer_keys_read") is not False
            or precommit.get("target_outputs_read") is not False
            or precommit.get("model_inference_performed") is not False
            or precommit.get("candidate_authority") is not False
            or precommit.get("resident_integration") is not False):
        raise ValueError("history_target_precommit_binding_invalid")
    record_ids = precommit.get("source_record_ids")
    seed = precommit.get("generation_seed")
    probe_range = precommit.get("probe_input_range_exclusive")
    if (not isinstance(record_ids, list) or len(record_ids) not in {1, 2}
            or any(not isinstance(value, str)
                or re.fullmatch(r"devrec-[0-9a-f]{24}", value) is None
                for value in record_ids)
            or len(set(record_ids)) != len(record_ids)
            or type(seed) is not int or not 0 <= seed <= 2**32 - 1
            or not isinstance(probe_range, list) or len(probe_range) != 2
            or any(type(value) is not int for value in probe_range)
            or probe_range[0] >= probe_range[1]
            or probe_range[1] - probe_range[0] < MIN_PROBE_POPULATION
            or probe_range[1] - probe_range[0] > MAX_PROBE_POPULATION):
        raise ValueError("history_target_precommit_roster_invalid")
    probe_min, probe_max = probe_range
    expected_candidate_digest = precommit["source_candidate_digest_commitment"]

    owner = HistorySupportEvidenceOwner(history_root=history_root,
        cycle_index=cycle_index)
    source_bindings = []
    for record_id in record_ids:
        record_path = history_root / "records" / f"{record_id}.json"
        if record_path.is_symlink() or not record_path.is_file():
            raise ValueError("history_target_source_record_missing")
        record_payload = json.loads(record_path.read_text(encoding="utf-8"))
        record_digest = record_payload.get("record_digest")
        record, _receipt = owner._reload_record(record_id, record_digest)
        experiences = _task_family_history_examples(record["candidate"],
            task_family_id=SOURCE_FAMILY)
        fact_ids = [row.get("source_fact_id") for row in experiences
            if isinstance(row, Mapping)
            and isinstance(row.get("source_fact_id"), str)]
        if len(fact_ids) != 1:
            raise ValueError("history_target_source_fact_not_unique")
        source_bindings.append({"record_id": record_id,
            "record_digest": record_digest,
            "source_fact_id": fact_ids[0]})
    packet = (owner.issue(record_id=source_bindings[0]["record_id"],
            record_digest=source_bindings[0]["record_digest"],
            source_fact_id=source_bindings[0]["source_fact_id"],
            task_family_id=SOURCE_FAMILY)
        if len(source_bindings) == 1 else owner.issue_bundle(
            sources=source_bindings, task_family_id=SOURCE_FAMILY))
    candidate = induce_verified_history_rule(owner, packet=packet,
        task_family_id=SOURCE_FAMILY,
        source_fact_id=(source_bindings[0]["source_fact_id"]
            if len(source_bindings) == 1 else None))
    if (candidate.get("candidate_digest") != expected_candidate_digest
            or candidate.get("status") != "unique_bounded_affine_rule_induced"):
        raise ValueError("history_target_source_candidate_changed")
    rule = candidate.get("source_rule")
    if (not isinstance(rule, Mapping)
            or rule.get("dsl") != "sentientos.integer_rule_dsl:v1"
            or rule.get("operator") != "integer_affine"
            or type(rule.get("multiplier")) is not int
            or type(rule.get("offset")) is not int):
        raise ValueError("history_target_source_rule_invalid")

    rng = random.Random(seed)
    source_inputs = {row["probe_input"] for row in packet["examples"]
        if isinstance(row, Mapping) and type(row.get("probe_input")) is int}
    used_support = set(source_inputs)
    used_probes: set[int] = set()

    def sample(population: range, count: int, excluded: set[int]) -> tuple[int, ...]:
        available = [value for value in population if value not in excluded]
        if len(available) < count:
            raise ValueError("history_target_sampling_population_exhausted")
        return tuple(rng.sample(available, count))

    mappings = ([(rule["multiplier"], rule["offset"])]
        * POSITIVE_TARGET_COUNT + list(NEGATIVE_RULES))
    roles = (["positive_target"] * POSITIVE_TARGET_COUNT
        + ["negative_target"] * NEGATIVE_TARGET_COUNT)
    if (len(mappings) != TARGET_TASK_COUNT
            or len(set(NEGATIVE_RULES)) != NEGATIVE_TARGET_COUNT):
        raise ValueError("history_target_rule_roster_invalid")

    # Complete every seeded draw before creating the cohort directory. An
    # exhausted range must not strand a partial artifact root that prevents
    # an unmodified retry.
    draw_schedule = []
    for index, mapping, role in zip(range(1, TARGET_TASK_COUNT + 1), mappings, roles,
            strict=True):
        support_inputs = sample(range(10001, 20001), 4, used_support)
        used_support.update(support_inputs)
        probe_inputs = sample(range(probe_min, probe_max), PROBES_PER_TARGET,
            used_support | used_probes)
        used_probes.update(probe_inputs)
        draw_schedule.append((index, mapping, role, support_inputs,
            probe_inputs, secrets.token_hex(32)))

    output_root.mkdir(mode=0o700)
    os.chmod(output_root, 0o700)
    output_root = output_root.resolve(strict=True)
    write(output_root / "precommit.json", precommit)
    contexts = output_root / "contexts"
    contexts.mkdir(mode=0o700)
    tasks = []
    relations = []
    target_requests: list[tuple[dict[str, Any], dict[str, Any]]] = []
    builder_sha256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    source_support_digest = digest(packet["examples"])
    for index, mapping, role, support_inputs, probe_inputs, nonce in draw_schedule:
        parent = contexts / f"context-pair-{index:02d}"
        parent.mkdir(mode=0o700)
        made = _task(root=parent / f"magnitude-pair-{index:02d}-high",
            pair=index, mapping=mapping, support_inputs=support_inputs,
            probes=probe_inputs, commitment_nonce=nonce,
            builder_sha256=builder_sha256)
        request, plan = made["request"], made["plan"]
        support = request["target_support_examples"]
        task_row = {
            "role": role,
            "task_digest": plan["task_digest"],
            "pair_index": index,
            "scale": "high",
            "support_digest": plan["target_support_example_digest"],
            "support_owner_receipt_digest": plan["support_owner_receipt_digest"],
            "plan_digest": plan["plan_digest"],
        }
        tasks.append(task_row)
        target_requests.append((request, task_row))
        target_inputs = {row["probe_input"] for row in support}
        overlap = len(source_inputs & target_inputs)
        relations.append({
            "pair_index": index,
            "mapping_family": TARGET_FAMILY,
            "source_support_digest": source_support_digest,
            "target_support_digest": digest(support),
            "source_target_support_overlap_count": overlap,
            "source_target_support_disjoint": overlap == 0,
            "support_draws_independent": True,
        })

    owner_evidence = output_root / "owner-evidence"
    owner_evidence.mkdir(mode=0o700)
    write(owner_evidence / "source-evidence-bundle.json", packet)
    write(owner_evidence / "source-rule-candidate.json", candidate)
    write(owner_evidence / "source-owner-bindings.json", {
        "schema_version": "sentientos.history_target_source_owner_bindings:v1",
        "record_bindings": source_bindings,
        "candidate_digest": candidate["candidate_digest"],
        "answer_keys_read": False,
        "candidate_authority": False,
        "resident_integration": False,
    })

    manifest_body = {
        "schema_version": "sentientos.affine_guideline_transfer_cohort:v1",
        "status": "history_rule_target_contexts_frozen_before_answer_inference",
        "task_builder_sha256": builder_sha256,
        "cohort_profile": (
            "controlled_synthetic_history_transfer_with_"
            "unverified_precommit_ordering"),
        "precommit_digest": precommit_digest,
        "precommit_ordering_attestation": precommit[
            "ordering_attestation"],
        "precommit_ordering_attestation_authenticated": False,
        "generator_runtime_identity": runtime_identity,
        "generation_seed": seed,
        "task_digest_salt_posture": (
            "independent_os_random_256_bit_private_nonce"),
        "target_probe_input_range_exclusive": [probe_min, probe_max],
        "candidate_digest": candidate["candidate_digest"],
        "source_evidence_digest": packet["evidence_digest"],
        "source_record_binding_digest": digest(source_bindings),
        "target_family_id": TARGET_FAMILY,
        "positive_target_count": 3,
        "negative_target_count": 6,
        "target_task_count": len(tasks),
        "support_design": "independent_seeded_target_support_disjoint_from_source",
        "pair_support_relations": relations,
        "tasks": tasks,
        "answer_keys_read": False,
        "target_outputs_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
    }
    manifest = {**manifest_body,
        "manifest_digest": digest(manifest_body)}
    write(output_root / "cohort-manifest.json", manifest)

    applicability_root = output_root / "applicability"
    applicability_root.mkdir(mode=0o700)
    audit = verify_cohort(output_root)
    certificates = []
    for request, task_row in target_requests:
        certificate = certify_history_rule_applicability(
            target_request=request,
            target_cohort=output_root,
            history_owner=owner,
            source_packet=packet,
            source_rule_candidate=candidate,
            source_task_family_id=SOURCE_FAMILY,
            source_fact_id=(source_bindings[0]["source_fact_id"]
                if len(source_bindings) == 1 else None),
        )
        filename = f"{task_row['pair_index']:02d}-applicability.json"
        write(applicability_root / filename, certificate)
        certificates.append(certificate)
    selected = sum(row.get("selected") is True for row in certificates)
    expected_selected = POSITIVE_TARGET_COUNT
    if (selected != expected_selected
            or len(certificates) != TARGET_TASK_COUNT):
        raise ValueError("history_target_applicability_roster_invalid")
    cert_summary = {
        "schema_version": "sentientos.history_target_applicability_summary:v1",
        "status": "three_history_matches_and_six_mismatches_owner_verified",
        "cohort_manifest_digest": manifest["manifest_digest"],
        "support_owner_audit_digest": audit["audit_digest"],
        "source_candidate_digest": candidate["candidate_digest"],
        "task_count": len(certificates),
        "selected_count": selected,
        "withheld_count": len(certificates) - selected,
        "source_target_support_overlap_count": sum(
            row.get("source_target_support_overlap_count", 0)
            for row in certificates),
        "answer_keys_read": False,
        "target_outputs_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
    }
    cert_summary["summary_digest"] = digest(cert_summary)
    write(output_root / "applicability-summary.json", cert_summary)
    return {
        "status": "history_rule_target_contexts_frozen_before_answer_inference",
        "cohort_path": str(output_root),
        "cohort_profile": manifest["cohort_profile"],
        "precommit_digest": precommit_digest,
        "precommit_ordering_attestation_authenticated": False,
        "candidate_digest": candidate["candidate_digest"],
        "manifest_digest": manifest["manifest_digest"],
        "support_owner_audit_digest": audit["audit_digest"],
        "applicability_summary_digest": cert_summary["summary_digest"],
        "target_task_count": len(tasks),
        "positive_target_count": 3,
        "negative_target_count": 6,
        "selected_count": selected,
        "withheld_count": len(certificates) - selected,
        "verified_support_count": audit["verified_support_count"],
        "answer_keys_read": False,
        "target_outputs_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--history-root", type=Path, required=True)
    parser.add_argument("--cycle-index", type=Path, required=True)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--precommit", type=Path, required=True)
    args = parser.parse_args()
    os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"] = str(
        args.workspace.resolve(strict=True))
    print(json.dumps(prepare(output_root=args.output_root,
        history_root=args.history_root, cycle_index=args.cycle_index,
        workspace=args.workspace, precommit_path=args.precommit),
        sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
