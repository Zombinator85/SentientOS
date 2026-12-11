"""Freeze task-digest-visible prompts for one owner-verified history candidate."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work import experience_induction_target_evaluation as target
from work.audit_affine_support_owner_receipts import verify_cohort
from work.negative_guidance_intervention import digest
from work.verified_history_support_evidence import HistorySupportEvidenceOwner
from work.verified_guideline_applicability import (
    project_history_rule_to_guideline,
    verify_history_rule_guideline_projection,
)
from work.freeze_history_rule_transfer_precommit import (
    _implementation_sha256,
)

WORKSPACE = Path("/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl")
SOURCE_CYCLE = WORKSPACE / "sentientos-data/rootless-experimental/developmental-cognition-cycles/rootless-cognition-cycle-5e350fd54a40e08b3642"
HISTORY_ROOT = SOURCE_CYCLE / "resident-cognition/history"
CYCLE_INDEX = WORKSPACE / "sentientos-data/rootless-experimental/developmental-cognition-cycles"
SOURCE_FAMILY = "rootless_integer_affine_transfer_wide_range_v7"


def read(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 4_000_000:
        raise ValueError("history_transfer_input_invalid")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("history_transfer_json_invalid")
    return value


def write(path: Path, value: Any) -> None:
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def private(path: Path) -> Path:
    if path.is_symlink():
        raise ValueError("history_transfer_output_invalid")
    path.mkdir(mode=0o700, parents=True)
    os.chmod(path, 0o700)
    if path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise ValueError("history_transfer_output_not_private")
    return path.resolve(strict=True)


def prepare(*, cohort: Path, answer_root: Path,
        tokenizer_url: str = "http://127.0.0.1:11436/tokenize",
        tokenizer_pid: int = 1684472,
        include_current_support: bool = False) -> dict[str, Any]:
    if type(include_current_support) is not bool:
        raise ValueError("history_transfer_current_support_flag_invalid")
    cohort = cohort.resolve(strict=True)
    audit = verify_cohort(cohort)
    manifest = read(cohort / "cohort-manifest.json")
    precommit = read(cohort / "precommit.json")
    novelty = read(cohort / "probe-novelty-audit.json")
    summary = read(cohort / "applicability-summary.json")
    packet = read(cohort / "owner-evidence/source-evidence-bundle.json")
    candidate = read(cohort / "owner-evidence/source-rule-candidate.json")
    bindings = read(cohort / "owner-evidence/source-owner-bindings.json")
    source_rows = bindings.get("record_bindings")
    source_record_ids = ([row.get("record_id") for row in source_rows]
        if isinstance(source_rows, list) else [])
    precommit_body = dict(precommit)
    recorded_precommit_digest = precommit_body.pop("precommit_digest", None)
    protocol_path = Path(__file__).with_name(
        "prospective_history_rule_behavior_protocol_20261208.md")
    if (protocol_path.is_symlink() or not protocol_path.is_file()
            or recorded_precommit_digest != digest(precommit_body)
            or precommit.get("schema_version")
                != "sentientos.history_rule_transfer_precommit:v1"
            or precommit.get("status")
                != "history_target_inputs_frozen_ordering_unverified"
            or precommit.get("precommit_digest")
                != manifest.get("precommit_digest")
            or precommit.get("builder_sha256")
                != manifest.get("task_builder_sha256")
            or precommit.get("implementation_sha256")
                != _implementation_sha256()
            or precommit.get("protocol_sha256")
                != hashlib.sha256(protocol_path.read_bytes()).hexdigest()
            or precommit.get("runtime_identity")
                != manifest.get("generator_runtime_identity")
            or manifest.get("task_digest_salt_posture")
                != "independent_os_random_256_bit_private_nonce"
            or precommit.get("source_record_ids") != source_record_ids
            or precommit.get("source_candidate_digest_commitment")
                != candidate.get("candidate_digest")
            or precommit.get("ordering_attestation_authenticated") is not False
            or precommit.get("manual_target_mapping_edits_permitted") is not False
            or manifest.get("precommit_ordering_attestation_authenticated") is not False
            or manifest.get("candidate_digest") != candidate.get("candidate_digest")
            or novelty.get("status")
                != "all_target_probes_unseen_in_retained_history_and_prior_cohorts"
            or novelty.get("cohort_manifest_digest") != manifest.get("manifest_digest")
            or novelty.get("history_probe_overlap_count") != 0
            or novelty.get("prior_probe_overlap_count") != 0
            or novelty.get("prior_task_digest_overlap_count") != 0
            or summary.get("source_candidate_digest") != candidate.get("candidate_digest")
            or bindings.get("candidate_digest") != candidate.get("candidate_digest")
            or not isinstance(source_rows, list)
            or len(source_rows) not in {1, 2}
            or len(set(source_record_ids)) != len(source_record_ids)
            or manifest.get("source_record_binding_digest")
                != digest(source_rows)
            or packet.get("task_family_id") != SOURCE_FAMILY
            or manifest.get("source_evidence_digest")
                != packet.get("evidence_digest")
            or candidate.get("status") != "unique_bounded_affine_rule_induced"):
        raise ValueError("history_transfer_source_binding_invalid")
    if (summary.get("selected_count") != 3 or summary.get("withheld_count") != 6
            or len(manifest.get("tasks", [])) != 9):
        raise ValueError("history_transfer_applicability_roster_invalid")

    owner = HistorySupportEvidenceOwner(history_root=HISTORY_ROOT,
        cycle_index=CYCLE_INDEX)
    source_fact_id = (source_rows[0]["source_fact_id"]
        if len(source_rows) == 1 else None)
    out = private(answer_root)
    prompt_dir = private(out / "prompts")
    temp = private(out / "tokenizer-tmp")
    calls: list[dict[str, Any]] = []
    aliases: list[dict[str, str]] = []
    condition_records = []
    tasks = sorted(manifest["tasks"], key=lambda row: row["pair_index"])
    for task in tasks:
        idx = task["pair_index"]
        taskroot = cohort / "contexts" / f"context-pair-{idx:02d}" / f"magnitude-pair-{idx:02d}-high"
        request = read(taskroot / "target-request/target-request.json")
        cert = read(cohort / "applicability" / f"{idx:02d}-applicability.json")
        projected = project_history_rule_to_guideline(certificate=cert,
            target_request=request, target_cohort=cohort,
            history_owner=owner, source_packet=packet,
            source_rule_candidate=candidate,
            source_task_family_id=SOURCE_FAMILY,
            source_fact_id=source_fact_id)
        verify_history_rule_guideline_projection(projected,
            certificate=cert, target_request=request, target_cohort=cohort,
            history_owner=owner, source_packet=packet,
            source_rule_candidate=candidate,
            source_task_family_id=SOURCE_FAMILY,
            source_fact_id=source_fact_id)
        selected = task["role"] == "positive_target"
        if (selected != (projected.get("guideline") is not None)
                or selected != (cert.get("selected") is True)):
            raise ValueError("history_transfer_projection_selection_mismatch")
        descriptor = request["task_descriptor"]
        no_payload = {
            "experiment": "Solve each fresh integer affine prediction task.",
            "task_digest": descriptor["task_digest"],
            "task_family": descriptor["task_family_id"],
            "probe_inputs": descriptor["probe_inputs"],
            "instruction": "Infer the task's rule and return one answer for each probe in order. Use null only when you cannot infer an answer.",
            "output_format": (
                "Return exactly one JSON object with one key, answers. The answers "
                "value must contain exactly 12 integers or nulls in probe order."),
        }
        if include_current_support:
            no_payload["current_task_support_examples"] = request[
                "target_support_examples"]
        all_payload = dict(no_payload)
        guideline = {
            "source_candidate_digest": candidate["candidate_digest"],
            "applicability_condition": "This rule applies only when the current task digest exactly equals a listed digest.",
            "matching_task_digests": [row["task_digest"] for row in tasks
                if row["role"] == "positive_target"],
            "rule": candidate["source_rule"],
            "scope": "Only the listed task digests.",
            "authority": "non-authoritative developmental guidance",
        }
        all_payload["retrieved_non_authoritative_experience"] = guideline
        selected_payload = dict(no_payload)
        if selected:
            selected_payload["retrieved_non_authoritative_experience"] = guideline
        raws = {"no_guidelines": json.dumps(no_payload, sort_keys=True,
                separators=(",", ":"), ensure_ascii=False).encode(),
            "all_guidelines": json.dumps(all_payload, sort_keys=True,
                separators=(",", ":"), ensure_ascii=False).encode()}
        matched, counts = target._equalize(raws,
            tokenizer=Path("/unused-tokenizer"), model=Path("/unused-model"),
            temp=temp, tokenizer_url=tokenizer_url)
        matched_token_count = max(counts.values())
        if matched_token_count + 2048 > 8192:
            raise ValueError("history_transfer_prompt_context_budget_failed")
        measured_counts = {arm: target._token_count(raw,
            tokenizer=Path("/unused-tokenizer"), model=Path("/unused-model"),
            temp=temp, tokenizer_url=tokenizer_url)
            for arm, raw in matched.items()}
        if set(measured_counts.values()) != {matched_token_count}:
            raise ValueError("history_transfer_prompt_token_match_failed")
        selected_prompt_arm = "all_guidelines" if selected else "no_guidelines"
        selected_raw = json.dumps(selected_payload, sort_keys=True,
            separators=(",", ":"), ensure_ascii=False).encode()
        if selected_raw != raws[selected_prompt_arm]:
            raise ValueError("history_transfer_selected_alias_content_invalid")
        conditions_digest = digest({
            "no_guidelines": hashlib.sha256(matched["no_guidelines"]).hexdigest(),
            "all_guidelines": hashlib.sha256(matched["all_guidelines"]).hexdigest(),
            "selected_guidelines": hashlib.sha256(matched[selected_prompt_arm]).hexdigest(),
            "selected_policy": "owner_verified_applicable_candidate_or_empty_set"})
        selector_id = f"history-transfer-{idx:02d}"
        for condition in ("no_guidelines", "all_guidelines"):
            filename = f"{idx:02d}-{condition}.txt"
            (prompt_dir / filename).write_bytes(matched[condition])
            os.chmod(prompt_dir / filename, 0o600)
            prompt_sha = hashlib.sha256(matched[condition]).hexdigest()
            calls.append({"sequence": len(calls) + 1,
                "selector_call_id": selector_id,
                "task_digest": task["task_digest"], "condition": condition,
                "prompt_file": filename, "prompt_sha256": prompt_sha,
                "prompt_tokens": matched_token_count,
                "conditions_digest": conditions_digest,
                "request_digest": digest({"task_digest": task["task_digest"],
                    "condition": condition, "prompt_sha256": prompt_sha,
                    "cohort_manifest_digest": manifest["manifest_digest"]}),
                "answer_key_included": False})
        aliases.append({"selector_call_id": selector_id,
            "condition": "selected_guidelines",
            "equivalent_to": selected_prompt_arm,
            "basis": ("owner_verified_applicability_selected" if selected
                else "owner_verified_applicability_withheld")})
        condition_records.append({"selector_call_id": selector_id,
            "task_digest": task["task_digest"], "role": task["role"],
            "certificate_digest": cert["certificate_digest"],
            "projection_digest": projected["projection_digest"],
            "selected": selected,
            "selected_guideline_alias": selected_prompt_arm,
            "condition_slot_names": ["no_guidelines", "all_guidelines",
                "selected_guidelines"]})

    if len(calls) != 18 or len(aliases) != 9:
        raise ValueError("history_transfer_frozen_call_roster_invalid")
    source_files = [Path(__file__), Path(target.__file__),
        Path(__file__).with_name("audit_affine_support_owner_receipts.py"),
        Path(__file__).with_name("audit_history_rule_transfer_probe_novelty.py"),
        Path(__file__).with_name("prepare_history_rule_transfer_cohort.py"),
        Path(__file__).with_name("verify_history_rule_transfer_prompt_freeze.py"),
        Path(__file__).with_name("verified_guideline_applicability.py"),
        Path(__file__).with_name("verified_history_support_evidence.py"),
        Path(__file__).with_name("run_modular_guideline_answer_comparison.py"),
        Path(__file__).with_name("negative_guidance_intervention.py"),
        Path(__file__).parents[1] / "sentientos/rootless_experimental_ollama_epistemic_session.py",
        Path(__file__).parents[1] / "sentientos/governed_local_model_invocation.py",
        Path(__file__).parents[1] / "sentientos/local_model_authority.py",
        Path(__file__).parents[1] / "sentientos/local_runtime_provisioning.py"]
    repo = Path(__file__).resolve().parents[1]
    source_hashes = {path.resolve().relative_to(repo).as_posix():
        hashlib.sha256(path.read_bytes()).hexdigest() for path in source_files}
    body = {
        "schema_version": "sentientos.modular_guideline_answer_protocol:v1",
        "status": "fresh_answer_prompts_frozen_after_support_owner_receipts_verified",
        "experiment_profile": (
            "candidate_conditional_controlled_synthetic_rule_and_scope_only_transfer_with_current_support"
            if include_current_support else
            "candidate_conditional_controlled_synthetic_rule_and_scope_only_transfer"),
        "current_task_support_included": include_current_support,
        "cohort_manifest_digest": manifest["manifest_digest"],
        "support_owner_audit_digest": audit["audit_digest"],
        "probe_novelty_audit_digest": novelty["audit_digest"],
        "source_candidate_digest": candidate["candidate_digest"],
        "source_record_binding_digest": manifest["source_record_binding_digest"],
        "source_evidence_digest": packet["evidence_digest"],
        "source_sha256": source_hashes,
        "conditions": ["no_guidelines", "all_guidelines"],
        "declared_condition_slots": ["no_guidelines", "all_guidelines",
            "selected_guidelines"],
        "planned_condition_slot_count": len(tasks) * 3,
        "planned_model_call_count": len(calls),
        "task_count": len(tasks), "calls": calls,
        "selected_condition_aliases": aliases,
        "selected_policy": "all_guidelines_always_contains_the_candidate; selected_guidelines_contains_only_owner_verified_applicable_candidates_or_is_empty",
        "applicability_projection_bindings": condition_records,
        "tokenizer_identity": {"endpoint": tokenizer_url,
            "pid": tokenizer_pid, "n_gpu_layers": 0, "threads": 1},
        "model_manifest_digest": target._MANIFEST_DIGEST,
        "template_digest": target._TEMPLATE_DIGEST,
        "model_context_tokens": 8192, "max_new_tokens": 2048,
        "answer_keys_read": False, "target_outcomes_read": False,
        "candidate_authority": False, "resident_integration": False,
    }
    body["preregistration_digest"] = digest(body)
    write(out / "answer-preregistration.json", body)
    return {"status": body["status"], "answer_root": str(out),
        "call_count": len(calls), "task_count": len(tasks),
        "selected_alias_count": len(aliases),
        "condition_slot_count": len(tasks) * 3,
        "matched_token_count_per_task": sorted({row["prompt_tokens"] for row in calls}),
        "support_owner_audit_digest": audit["audit_digest"],
        "cohort_manifest_digest": manifest["manifest_digest"],
        "candidate_digest": candidate["candidate_digest"],
        "current_task_support_included": include_current_support,
        "answer_keys_read": False, "target_outcomes_read": False}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", type=Path, required=True)
    parser.add_argument("--answer-root", type=Path, required=True)
    parser.add_argument("--tokenizer-url", default="http://127.0.0.1:11436/tokenize")
    parser.add_argument("--tokenizer-pid", type=int, default=1684472)
    parser.add_argument("--include-current-support", action="store_true",
        help="Include identical owner-verified target support in every arm.")
    args = parser.parse_args()
    os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"] = str(WORKSPACE)
    print(json.dumps(prepare(cohort=args.cohort, answer_root=args.answer_root,
        tokenizer_url=args.tokenizer_url, tokenizer_pid=args.tokenizer_pid,
        include_current_support=args.include_current_support),
        sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
