"""Aggregate the three preregistered same-rule history-source replications."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work.negative_guidance_intervention import digest


def read(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 8_000_000:
        raise ValueError("multisource_summary_input_invalid")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("multisource_summary_object_required")
    return value


def summarize(*, cohorts: list[Path], answer_roots: list[Path],
        run_roots: list[Path], false_analyses: list[Path],
        case_ids: list[str], output: Path) -> dict[str, Any]:
    if (len(cohorts) != 3 or len(answer_roots) != 3
            or len(run_roots) != 3 or len(false_analyses) != 3
            or len(case_ids) != 3 or len(set(case_ids)) != 3):
        raise ValueError("multisource_summary_case_roster_invalid")
    from sentientos.local_runtime_provisioning import semantic_digest

    cases = []
    candidate_digests = set()
    source_bindings = set()
    source_tasks = set()
    rule_digests = set()
    total_positive_base = total_positive_treatment = 0
    total_negative_false = total_negative_distinguishable = 0
    for cohort_path, answer_path, run_path, false_path, case_id in zip(
            cohorts, answer_roots, run_roots, false_analyses, case_ids,
            strict=True):
        cohort = cohort_path.resolve(strict=True)
        answer_root = answer_path.resolve(strict=True)
        runroot = run_path.resolve(strict=True)
        prereg = read(answer_root / "answer-preregistration.json")
        pbody = dict(prereg)
        protocol_digest = pbody.pop("preregistration_digest", None)
        if protocol_digest != digest(pbody):
            raise ValueError("multisource_summary_protocol_digest_invalid")
        manifest = read(cohort / "cohort-manifest.json")
        candidate = read(cohort / "owner-evidence/source-rule-candidate.json")
        bindings = read(cohort / "owner-evidence/source-owner-bindings.json")
        manifest_body = dict(manifest)
        manifest_digest = manifest_body.pop("manifest_digest", None)
        candidate_body = dict(candidate)
        candidate_digest_recorded = candidate_body.pop("candidate_digest", None)
        if (manifest_digest != digest(manifest_body)
                or candidate_digest_recorded != digest(candidate_body)):
            raise ValueError("multisource_summary_cohort_identity_invalid")
        applicability_summary = read(cohort / "applicability-summary.json")
        applicability_summary_body = dict(applicability_summary)
        applicability_summary_digest = applicability_summary_body.pop(
            "summary_digest", None)
        if (applicability_summary_digest != digest(applicability_summary_body)
                or applicability_summary.get("schema_version") !=
                    "sentientos.history_target_applicability_summary:v1"
                or applicability_summary.get("status") !=
                    "three_history_matches_and_six_mismatches_owner_verified"
                or applicability_summary.get("cohort_manifest_digest") !=
                    manifest.get("manifest_digest")
                or applicability_summary.get("source_candidate_digest") !=
                    candidate.get("candidate_digest")
                or applicability_summary.get("task_count") != 9
                or applicability_summary.get("selected_count") != 3
                or applicability_summary.get("withheld_count") != 6):
            raise ValueError("multisource_summary_applicability_summary_invalid")
        tasks = manifest.get("tasks")
        if not isinstance(tasks, list) or len(tasks) != 9:
            raise ValueError("multisource_summary_target_roster_invalid")
        confusion = {"true_positive": 0, "false_positive": 0,
            "true_negative": 0, "false_negative": 0}
        seen_pairs: set[int] = set()
        for task in tasks:
            if (not isinstance(task, dict)
                    or type(task.get("pair_index")) is not int
                    or task["pair_index"] in seen_pairs
                    or task.get("role") not in {
                        "positive_target", "negative_target"}):
                raise ValueError("multisource_summary_target_roster_invalid")
            seen_pairs.add(task["pair_index"])
            certificate = read(cohort / "applicability" /
                f"{task['pair_index']:02d}-applicability.json")
            certificate_body = dict(certificate)
            certificate_digest = certificate_body.pop(
                "certificate_digest", None)
            selected = certificate.get("selected")
            expected_positive = task["role"] == "positive_target"
            target_rule_matches_source = (
                isinstance(certificate.get("source_rule_digest"), str)
                and certificate.get("source_rule_digest") ==
                    certificate.get("target_rule_digest"))
            if (certificate_digest != digest(certificate_body)
                    or type(selected) is not bool
                    or certificate.get("target_cohort_manifest_digest") !=
                        manifest.get("manifest_digest")
                    or certificate.get("target_task_digest") !=
                        task.get("task_digest")
                    or certificate.get("source_candidate_digest") !=
                        candidate.get("candidate_digest")
                    or target_rule_matches_source != expected_positive
                    or (selected and certificate.get("target_rule_digest")
                        != certificate.get("source_rule_digest"))):
                raise ValueError(
                    "multisource_summary_applicability_certificate_invalid")
            metric = ("true_positive" if selected else "false_negative"
                ) if expected_positive else (
                    "false_positive" if selected else "true_negative")
            confusion[metric] += 1
        if (len(seen_pairs) != 9
                or sum(task.get("role") == "positive_target" for task in tasks) != 3
                or sum(task.get("role") == "negative_target" for task in tasks) != 6
                or sum(confusion.values()) != 9
                or applicability_summary.get("selected_count")
                    != confusion["true_positive"] + confusion["false_positive"]
                or applicability_summary.get("withheld_count")
                    != confusion["true_negative"] + confusion["false_negative"]):
            raise ValueError("multisource_summary_applicability_roster_invalid")
        run = read(runroot / "run-receipt.json")
        rbody = dict(run)
        run_digest = rbody.pop("run_digest", None)
        score = read(runroot / "answer-score.json")
        sbody = dict(score)
        score_digest = sbody.pop("score_digest", None)
        receipt_audit = read(runroot / "answer-receipt-audit.json")
        abody = dict(receipt_audit)
        receipt_audit_digest = abody.pop("audit_digest", None)
        false = read(false_path)
        fbody = dict(false)
        false_digest = fbody.pop("analysis_digest", None)
        freeze = read(answer_root / "independent-prompt-freeze-audit.json")
        freeze_body = dict(freeze)
        freeze_digest = freeze_body.pop("audit_digest", None)

        if (manifest.get("candidate_digest") != candidate.get("candidate_digest")
                or prereg.get("cohort_manifest_digest") != manifest.get("manifest_digest")
                or prereg.get("source_candidate_digest") != candidate.get("candidate_digest")
                or prereg.get("source_record_binding_digest")
                    != manifest.get("source_record_binding_digest")
                or prereg.get("experiment_profile")
                    != "candidate_conditional_controlled_synthetic_rule_and_scope_only_transfer"
                or prereg.get("planned_model_call_count") != 18
                or freeze_digest != digest(freeze_body)
                or freeze.get("answer_protocol_digest") != protocol_digest
                or freeze.get("cohort_manifest_digest") != manifest.get("manifest_digest")
                or freeze.get("status") != "all_frozen_prompts_and_condition_bindings_verified_without_inference"
                or freeze.get("source_owner_reverification_status") != "history_rule_candidate_reverified"
                or run_digest != semantic_digest(rbody)
                or run.get("status") != "all_planned_calls_completed"
                or run.get("planned_call_count") != 18
                or len(run.get("calls", [])) != 18
                or run.get("answer_protocol_digest") != protocol_digest
                or run.get("answer_keys_read") is not False
                or run.get("answer_scoring_performed") is not False
                or score_digest != semantic_digest(sbody)
                or score.get("status") != "answer_scored_after_complete_historical_receipt_verification"
                or score.get("answer_run_digest") != run_digest
                or score.get("answer_protocol_digest") != protocol_digest
                or score.get("treatment_condition") != "all_guidelines"
                or score.get("receipt_verification", {}).get(
                    "all_verified_before_key_access") is not True
                or receipt_audit_digest != digest(abody)
                or receipt_audit.get("status") != "all_answer_receipts_verified_before_key_access"
                or receipt_audit.get("score_digest") != score_digest
                or receipt_audit.get("verified_receipt_count") != len(prereg.get("calls", []))
                or false_digest != digest(fbody)
                or false.get("answer_protocol_digest") != protocol_digest
                or false.get("answer_run_digest") != run_digest
                or false.get("answer_score_digest") != score_digest
                or false.get("candidate_digest") != candidate.get("candidate_digest")
                or false.get("all_model_receipts_verified_before_answer_key_access") is not True
                or false.get("negative_task_count") != 6
                or score.get("task_count") != 9
                or score.get("positive_contexts", {}).get("task_count") != 3
                or score.get("negative_contexts", {}).get("task_count") != 6):
            raise ValueError("multisource_summary_provenance_invalid")

        candidate_digest = candidate["candidate_digest"]
        binding_digest = manifest["source_record_binding_digest"]
        packet = read(cohort / "owner-evidence/source-evidence-bundle.json")
        source_packets = (packet.get("source_packets", [])
            if packet.get("schema_version")
                == "sentientos.verified_history_support_evidence_bundle:v1"
            else [packet])
        source_task_digest = (source_packets[0].get("source_task_digest")
            if len(source_packets) == 1 else None)
        if (candidate_digest in candidate_digests
                or binding_digest in source_bindings
                or not isinstance(source_task_digest, str)
                or source_task_digest in source_tasks):
            raise ValueError("multisource_summary_candidates_not_independent")
        candidate_digests.add(candidate_digest)
        source_bindings.add(binding_digest)
        source_tasks.add(source_task_digest)
        rule_digests.add(digest(candidate.get("source_rule")))

        positive_control = score["positive_contexts"]["no_guidelines"]
        positive_treatment = score["positive_contexts"]["treatment"]
        negative_control = score["negative_contexts"]["no_guidelines"]
        negative_treatment = score["negative_contexts"]["treatment"]
        false_count = false["candidate_false_application_count"]
        distinguishable = false["candidate_distinguishable_probe_count"]
        negative_score_digests = {row.get("task_digest") for row in score["tasks"]
            if row.get("context_role") == "negative_target"}
        false_task_digests = {row.get("task_digest") for row in false.get("tasks", [])}
        if (distinguishable != 72
                or false_count < 0 or false_count > distinguishable
                or len(negative_score_digests) != 6
                or false_task_digests != negative_score_digests
                or sum(row.get("candidate_false_application_count", 0)
                    for row in false.get("tasks", [])) != false_count
                or sum(row.get("candidate_distinguishable_probe_count", 0)
                    for row in false.get("tasks", [])) != distinguishable
                or false.get("false_application_rate_on_distinguishable_probes")
                    != false_count / distinguishable
                or positive_control.get("probe_count") != 36
                or positive_treatment.get("probe_count") != 36
                or negative_control.get("probe_count") != 72
                or negative_treatment.get("probe_count") != 72):
            raise ValueError("multisource_summary_metric_shape_invalid")

        base_correct = positive_control["correct_count"]
        treatment_correct = positive_treatment["correct_count"]
        total_positive_base += base_correct
        total_positive_treatment += treatment_correct
        total_negative_false += false_count
        total_negative_distinguishable += distinguishable
        cases.append({
            "case_id": case_id,
            "source_task_digest": source_task_digest,
            "candidate_digest": candidate_digest,
            "source_record_binding_digest": binding_digest,
            "cohort_manifest_digest": manifest["manifest_digest"],
            "controlled_roster_gate_confusion": confusion,
            "controlled_roster_gate_precision": (
                confusion["true_positive"] /
                    (confusion["true_positive"] + confusion["false_positive"])
                if confusion["true_positive"] + confusion["false_positive"]
                else None),
            "controlled_roster_gate_recall": (
                confusion["true_positive"] /
                    (confusion["true_positive"] + confusion["false_negative"])
                if confusion["true_positive"] + confusion["false_negative"]
                else None),
            "controlled_roster_gate_status": (
                "owner_certificate_selection_compared_with_builder_role_labels"),
            "applicability_summary_digest": applicability_summary_digest,
            "answer_protocol_digest": protocol_digest,
            "answer_run_digest": run_digest,
            "answer_score_digest": score_digest,
            "false_application_analysis_digest": false_digest,
            "positive_correct_no_guidelines": base_correct,
            "positive_correct_all_guidelines": treatment_correct,
            "positive_correct_delta": treatment_correct - base_correct,
            "negative_false_applications": false_count,
            "negative_distinguishable_probes": distinguishable,
            "negative_false_application_rate": false_count / distinguishable,
            "negative_false_application_rate_among_answered": (
                false_count / negative_treatment["answered_count"]
                if negative_treatment["answered_count"] else None),
            "negative_other_wrong_answers": negative_treatment[
                "incorrect_other_count"],
            "negative_abstentions_no_guidelines": negative_control[
                "abstained_count"],
            "negative_abstentions_all_guidelines": negative_treatment[
                "abstained_count"],
        })

    if len(rule_digests) != 1:
        raise ValueError("multisource_summary_rule_diversity_unexpected")
    body = {
        "schema_version": "sentientos.history_rule_multisource_replication_summary:v2",
        "status": "three_independent_source_task_cases_scored_after_receipt_verification",
        "estimand_unit": "independently_owner_verified_source_task_candidate",
        "candidate_unit_count": 3,
        "unique_rule_digest_count": 1,
        "positive_probe_counts_are_descriptive_not_independent_samples": True,
        "positive_correct_no_guidelines_total": total_positive_base,
        "positive_correct_all_guidelines_total": total_positive_treatment,
        "positive_correct_delta_total": total_positive_treatment - total_positive_base,
        "negative_false_applications_total": total_negative_false,
        "negative_distinguishable_probes_total": total_negative_distinguishable,
        "negative_false_application_rate_descriptive": (
            total_negative_false / total_negative_distinguishable),
        "controlled_roster_gate_unit": (
            "candidate_task_slots_from_three_positive_six_negative_"
            "candidate_conditioned_synthetic_tasks_per_source_candidate"),
        "controlled_roster_gate_confusion_total": {
            key: sum(row["controlled_roster_gate_confusion"][key]
                for row in cases)
            for key in ("true_positive", "false_positive",
                "true_negative", "false_negative")},
        "controlled_roster_gate_precision_total": (
            sum(row["controlled_roster_gate_confusion"]["true_positive"]
                for row in cases)
            / max(1, sum(row["controlled_roster_gate_confusion"][key]
                for row in cases for key in ("true_positive", "false_positive")))),
        "controlled_roster_gate_recall_total": (
            sum(row["controlled_roster_gate_confusion"]["true_positive"]
                for row in cases)
            / max(1, sum(row["controlled_roster_gate_confusion"][key]
                for row in cases for key in ("true_positive", "false_negative")))),
        "controlled_roster_gate_totals_are_independent_samples": False,
        "source_candidate_cases": cases,
        "answer_keys_read_by_summary": False,
        "raw_model_outputs_read_by_summary": False,
        "candidate_authority": False,
        "resident_integration": False,
        "implementation_sha256": hashlib.sha256(
            Path(__file__).read_bytes()).hexdigest(),
    }
    body["summary_digest"] = digest(body)
    if output.exists() or output.is_symlink():
        raise ValueError("multisource_summary_output_exists")
    raw = (json.dumps(body, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode()
    fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return body


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", type=Path, nargs=3, required=True)
    parser.add_argument("--answer-root", type=Path, nargs=3, required=True)
    parser.add_argument("--run-root", type=Path, nargs=3, required=True)
    parser.add_argument("--false-analysis", type=Path, nargs=3, required=True)
    parser.add_argument("--case-id", nargs=3, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = summarize(cohorts=args.cohort,
        answer_roots=args.answer_root, run_roots=args.run_root,
        false_analyses=args.false_analysis, case_ids=args.case_id,
        output=args.output)
    print(json.dumps({key: value for key, value in result.items()
        if key != "source_candidate_cases"}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
