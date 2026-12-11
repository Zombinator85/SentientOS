"""Verify v6/v7 experience packets and private token/source-intake bindings."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from work.contrastive_candidate_induction import (
    _PACKET_SCHEMA_V6,
    _PACKET_SCHEMA_V7,
    _PACKET_SCHEMA_V8,
    _PACKET_SCHEMA_V9,
    _condition_aware_case,
    digest,
    project_verified_history_example,
)
from work.verify_rootless_partial_transfer_score_audit import _score_summary
from work.verify_contrastive_candidate_packet_rebinding import (
    _read_json,
    _semantic_digest,
    _verify_packet,
)
from sentientos.developmental_history_intervention_experiment import (
    DevelopmentalHistoryInterventionProtocol,
    _digest as _experiment_digest,
    verify_protocol,
)
from sentientos.developmental_model_replacement_experiment import (
    _verify_objective_score,
)
from sentientos.governed_local_model_invocation import validate_receipt


def _canonical_request(packet: dict[str, Any]) -> bytes:
    return json.dumps(packet["request"], ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _source_file(root: Path, *parts: str) -> Path:
    candidate = root.joinpath(*parts)
    try:
        candidate.resolve(strict=True).relative_to(root.resolve(strict=True))
    except (OSError, RuntimeError, ValueError) as exc:
        raise ValueError("experience_source_path_invalid") from exc
    current = root
    for part in parts:
        current = current / part
        if current.is_symlink():
            raise ValueError("experience_source_symlink_forbidden")
    if not candidate.is_file():
        raise ValueError("experience_source_file_missing")
    return candidate


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _verify_v7_intake_rebinding(*, prior_packet: dict[str, Any],
        packet: dict[str, Any], prior_intake: dict[str, Any],
        intake: dict[str, Any], rebinding: dict[str, Any]) -> str:
    _verify_packet(prior_packet, _PACKET_SCHEMA_V6)
    if (prior_intake.get("schema_version") !=
            "sentientos.contrastive_source_intake:v1"
            or _semantic_digest(prior_intake, "intake_digest") !=
                prior_intake.get("intake_digest")
            or intake.get("schema_version") !=
                "sentientos.contrastive_source_intake:v2"
            or _semantic_digest(intake, "intake_digest") !=
                intake.get("intake_digest")):
        raise ValueError("v7_intake_digest_or_schema_invalid")
    prior_packet_cases = prior_packet.get("source_cases")
    packet_cases = packet.get("source_cases")
    old_evidence = prior_intake.get("source_case_evidence_digests")
    new_evidence = intake.get("source_case_evidence_digests")
    if (not isinstance(prior_packet_cases, list)
            or not isinstance(packet_cases, list)
            or len(prior_packet_cases) != len(packet_cases)
            or not isinstance(old_evidence, list)
            or old_evidence != new_evidence
            or old_evidence != [row.get("evidence_digest")
                for row in packet_cases]
            or intake.get("source_provenance") !=
                prior_intake.get("source_provenance")
            or intake.get("source_context_digest") !=
                prior_intake.get("source_context_digest")
            or intake.get("source_probe_count") !=
                prior_intake.get("source_probe_count")
            or intake.get("source_record_count") !=
                prior_intake.get("source_record_count")
            or intake.get("source_task_digest_count") !=
                prior_intake.get("source_task_digest_count")):
        raise ValueError("v7_intake_source_lineage_changed")

    for old, new in zip(prior_packet_cases, packet_cases, strict=True):
        if (not isinstance(old, dict) or not isinstance(new, dict)
                or any(old.get(key) != new.get(key) for key in (
                    "record_id", "record_digest", "score_digest",
                    "evidence_digest", "source_task_digest", "context_summary"))):
            raise ValueError("v7_intake_source_case_identity_changed")

    prior_rows = {row["evidence_digest"]: row for row in prior_packet_cases}
    neutralized = 0
    for row in packet_cases:
        old = prior_rows.get(row.get("evidence_digest"))
        if not isinstance(old, dict):
            raise ValueError("v7_intake_source_case_missing")
        try:
            prior_response = json.loads(old["observed_response_summary"])
            current_response = json.loads(row["observed_response_summary"])
        except (KeyError, json.JSONDecodeError):
            raise ValueError("v7_intake_source_case_response_invalid") from None
        is_abstention = (prior_response.get("abstained") is True
            or prior_response.get("observed_answer") is None)
        if is_abstention:
            neutralized += 1
            if (row.get("outcome") != "abstention_unclassified"
                    or current_response.get("independent_evaluator_outcome")
                        != "abstention_unclassified"):
                raise ValueError("v7_intake_abstention_not_neutralized")
        elif row.get("outcome") != old.get("outcome"):
            raise ValueError("v7_intake_answered_outcome_changed")
    expected_rebinding = {
        "schema_version": "sentientos.contrastive_source_intake_rebinding:v1",
        "prior_packet_digest": prior_packet["packet_digest"],
        "prior_intake_digest": prior_intake["intake_digest"],
        "prior_source_cases_digest": prior_packet["source_cases_digest"],
        "new_packet_digest": packet["packet_digest"],
        "new_intake_digest": intake["intake_digest"],
        "new_source_cases_digest": packet["source_cases_digest"],
        "source_case_count": len(packet_cases),
        "source_case_evidence_digests_unchanged": True,
        "reclassified_abstention_count": neutralized,
        "prior_exact_answer_failure_count": prior_intake["failure_case_count"],
        "new_objectively_wrong_answer_count": packet["failure_case_count"],
        "abstention_appropriateness_independently_scored": False,
        "held_out_material_included": False,
        "answer_keys_included": False,
        "model_inference_performed": False,
    }
    if ({key: value for key, value in rebinding.items()
            if key != "rebinding_digest"} != expected_rebinding
            or _semantic_digest(rebinding, "rebinding_digest") !=
                rebinding.get("rebinding_digest")):
        raise ValueError("v7_intake_rebinding_receipt_invalid")
    if (intake.get("packet_digest") != packet.get("packet_digest")
            or intake.get("source_cases_digest") !=
                packet.get("source_cases_digest")
            or intake.get("success_case_count") !=
                packet.get("success_case_count")
            or intake.get("failure_case_count") !=
                packet.get("failure_case_count")):
        raise ValueError("v7_intake_new_packet_binding_invalid")
    return rebinding["rebinding_digest"]


def _verify_source_intake(*, archive_root: Path, packet: dict[str, Any],
        intake: dict[str, Any]) -> None:
    provenance_rows = intake.get("source_provenance")
    if not isinstance(provenance_rows, list) or len(provenance_rows) != 1:
        raise ValueError("experience_source_provenance_invalid")
    source = provenance_rows[0]
    cycle_name = source.get("source_cycle_directory")
    run_id = source.get("source_run_id")
    if (not isinstance(cycle_name, str) or not cycle_name.startswith(
            "rootless-cognition-cycle-") or "/" in cycle_name or "\\" in cycle_name
            or not isinstance(run_id, str) or not run_id.startswith("devexp-run-")):
        raise ValueError("experience_source_identity_invalid")
    cycle = (cycle_name,)
    run_path = _source_file(archive_root, *cycle, "resident-cognition", "state",
        "developmental_experiments", "runs", run_id + ".json")
    run_raw = run_path.read_bytes()
    run = json.loads(run_raw.decode("utf-8"))
    task = run.get("protocol", {}).get("objective_task_descriptor", {})
    if (_sha256_file(run_path) != source.get("source_run_file_sha256")
            or "sha256:" + _sha256_file(run_path) != source.get(
                "source_record_digest")
            or run.get("run_id") != run_id
            or run.get("run_digest") != source.get("source_run_digest")
            or task.get("task_digest") != source.get("source_task_digest")
            or task.get("task_family_id") != packet.get("task_family_id")
            or type(source.get("task_family_history_required")) is not bool
            or task.get("requires_task_family_history") is not
                source.get("task_family_history_required")):
        raise ValueError("experience_source_run_binding_invalid")
    _score_summary(run, expected_run_id=run_id, source_run={
        "task_digest": task["task_digest"],
        "task_family_id": task["task_family_id"],
    })

    protocol_payload = run["protocol"]
    protocol_values = dict(protocol_payload)
    tuple_fields = ("current_fact_ids", "record_ids", "record_digests",
        "condition_order", "planned_comparisons", "non_claims",
        "epistemic_state_digests", "epistemic_evidence_set_digests",
        "self_model_claim_ids", "self_model_claim_digests")
    for key in tuple_fields:
        protocol_values[key] = tuple(protocol_values.get(key, ()))
    protocol = DevelopmentalHistoryInterventionProtocol(**protocol_values)
    verify_protocol(protocol)
    protocol_path = _source_file(archive_root, *cycle, "resident-cognition", "state",
        "developmental_experiments", "protocols", protocol.protocol_id + ".json")
    stored_protocol = json.loads(protocol_path.read_text(encoding="utf-8"))
    if (stored_protocol != protocol_payload
            or protocol.protocol_id != source.get("protocol_id")
            or protocol.protocol_digest != source.get("protocol_digest")
            or _sha256_file(protocol_path) != source.get("protocol_file_sha256")):
        raise ValueError("experience_source_protocol_binding_invalid")

    plan_path = _source_file(archive_root, *cycle, "resident-cognition", "state",
        "developmental_experiments", "protocols",
        "objective-task-plan-" + protocol.protocol_id + ".json")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    semantic = {key: value for key, value in plan.items() if key != "plan_digest"}
    public = {key: value for key, value in semantic.items()
        if key not in {"task", "task_commitment_nonce"}}
    if (plan.get("plan_digest") != _experiment_digest(public)
            or plan.get("protocol_id") != protocol.protocol_id
            or plan.get("protocol_digest") != protocol.protocol_digest
            or plan.get("authority") is not False
            or _sha256_file(plan_path) != source.get("task_plan_file_sha256")
            or plan.get("plan_digest") != source.get("task_plan_digest")):
        raise ValueError("experience_source_task_plan_invalid")

    score_rows = {row.get("condition_id"): row
        for row in run.get("objective_scores", []) if isinstance(row, dict)}
    conditions = {row.get("condition_id"): row
        for row in run.get("conditions", []) if isinstance(row, dict)}
    if set(score_rows) != {"history_present", "history_withheld", "history_restored"}:
        raise ValueError("experience_source_condition_set_invalid")
    for condition_id, row in score_rows.items():
        _verify_objective_score(plan, row["score"],
            row["invocation_output_digest"],
            output_truncated=row.get("output_truncated", False))
    selected_conditions = {"history_present", "history_withheld"}
    if ({condition: row["score"]["score_digest"] for condition, row in score_rows.items()
            if condition in selected_conditions}
            != source.get("condition_score_digests")):
        raise ValueError("experience_source_score_digest_mismatch")
    expected_counts = {condition: {
        key: score_rows[condition]["score"].get(key)
        for key in ("probe_count", "correct_count", "answered_count",
            "abstained_count")}
        for condition in selected_conditions}
    if expected_counts != source.get("condition_counts"):
        raise ValueError("experience_source_condition_counts_mismatch")

    receipt_rows = source.get("inference_receipts")
    if not isinstance(receipt_rows, list) or len(receipt_rows) != 3:
        raise ValueError("experience_source_receipts_invalid")
    receipt_refs = {row.get("condition_id"): row for row in receipt_rows
        if isinstance(row, dict)}
    for condition_id, condition in conditions.items():
        receipt_ref = receipt_refs.get(condition_id)
        if not isinstance(receipt_ref, dict):
            raise ValueError("experience_source_receipt_condition_missing")
        receipt_path = _source_file(archive_root, *cycle,
            "inference-custody", "receipts", str(condition.get(
                "inference_receipt_id")) + ".json")
        receipt_raw = receipt_path.read_bytes()
        receipt = json.loads(receipt_raw.decode("utf-8"))
        valid, reasons = validate_receipt(receipt)
        request = receipt.get("request", {})
        if (not valid or reasons
                or _sha256_file(receipt_path) != receipt_ref.get(
                    "receipt_file_sha256")
                or receipt.get("receipt_id") != condition.get("inference_receipt_id")
                or receipt.get("receipt_digest") != condition.get(
                    "inference_receipt_digest")
                or receipt.get("receipt_digest") != receipt_ref.get("receipt_digest")
                or receipt.get("output_digest") != condition.get("output_digest")
                or request.get("request_id") != condition.get("request_id")
                or request.get("request_digest") != condition.get("request_digest")
                or request.get("active_model_identity") != condition.get(
                    "active_model_identity")):
            raise ValueError("experience_source_receipt_binding_invalid")

    for case in packet["source_cases"]:
        case_context = json.loads(case["context_summary"])
        condition_id = case_context["source_condition_id"]
        input_value = case_context["probe_input"]
        score = score_rows[condition_id]["score"]
        matches = [row for row in score["probe_results"]
            if row.get("probe_input") == input_value]
        if len(matches) != 1:
            raise ValueError("experience_source_probe_not_unique")
        result = matches[0]
        observed = result.get("observed_answer")
        abstained = observed is None or result.get("abstained") is True
        projected = project_verified_history_example(
            task_family_id=packet["task_family_id"],
            record_id=f"{run_id}:{condition_id}",
            record_digest="sha256:" + _sha256_file(run_path),
            source_task_digest=task["task_digest"],
            source_score_digest=score["score_digest"],
            source_condition_id=condition_id,
            example={"probe_input": input_value,
                "observed_answer": observed,
                "evaluator_correct": result.get("correct") is True,
                "abstained": abstained})
        if packet.get("schema_version") in {_PACKET_SCHEMA_V7,
                _PACKET_SCHEMA_V8, _PACKET_SCHEMA_V9}:
            projected = _condition_aware_case(projected)
        if projected != case:
            raise ValueError("experience_source_case_projection_mismatch")


def _verify_multi_source_intake(*, archive_root: Path,
        packet: dict[str, Any], intake: dict[str, Any]) -> None:
    """Reopen every source run in a v3 multi-run intake independently."""
    provenance_rows = intake.get("source_provenance")
    cases = packet.get("source_cases")
    if (not isinstance(provenance_rows, list) or not provenance_rows
            or not isinstance(cases, list)):
        raise ValueError("experience_multi_source_provenance_invalid")
    rows_by_run: dict[str, dict[str, Any]] = {}
    for source in provenance_rows:
        if not isinstance(source, dict):
            raise ValueError("experience_multi_source_row_invalid")
        run_id = source.get("source_run_id")
        if not isinstance(run_id, str) or run_id in rows_by_run:
            raise ValueError("experience_multi_source_run_duplicate")
        rows_by_run[run_id] = source
    cases_by_run: dict[str, list[dict[str, Any]]] = {
        run_id: [] for run_id in rows_by_run}
    for case in cases:
        if not isinstance(case, dict):
            raise ValueError("experience_multi_source_case_invalid")
        record_id = case.get("record_id")
        if not isinstance(record_id, str) or ":" not in record_id:
            raise ValueError("experience_multi_source_case_identity_invalid")
        run_id, _condition = record_id.rsplit(":", 1)
        source = rows_by_run.get(run_id)
        if (source is None or case.get("source_task_digest") !=
                source.get("source_task_digest")):
            raise ValueError("experience_multi_source_case_binding_invalid")
        cases_by_run[run_id].append(case)
    if any(not selected for selected in cases_by_run.values()):
        raise ValueError("experience_multi_source_case_set_incomplete")
    for run_id, source in rows_by_run.items():
        source_packet = dict(packet)
        source_packet["source_cases"] = cases_by_run[run_id]
        _verify_source_intake(archive_root=archive_root,
            packet=source_packet,
            intake={"source_provenance": [source]})


def verify_experience_packet(*, packet_path: Path, context_path: Path,
        intake_path: Path, prior_packet_path: Path, prior_prompt_path: Path,
        prompt_path: Path, token_audit_path: Path,
        prior_intake_path: Path | None = None,
        intake_rebinding_path: Path | None = None,
        archive_root: Path | None = None) -> dict[str, Any]:
    packet = _read_json(packet_path)
    context = _read_json(context_path)
    intake = _read_json(intake_path)
    prior_packet = _read_json(prior_packet_path)
    token_audit = _read_json(token_audit_path)
    packet_schema = packet.get("schema_version")
    if packet_schema not in {_PACKET_SCHEMA_V6, _PACKET_SCHEMA_V7,
            _PACKET_SCHEMA_V8, _PACKET_SCHEMA_V9}:
        raise ValueError("experience_packet_schema_invalid")
    _verify_packet(packet, packet_schema)
    intake_rebinding_digest = None
    is_multi_source_intake = (packet_schema in {_PACKET_SCHEMA_V8,
        _PACKET_SCHEMA_V9} and
        intake.get("schema_version") == "sentientos.contrastive_source_intake:v3")
    multi_source_rows = intake.get("source_provenance")
    multi_source_count = (len(multi_source_rows)
        if is_multi_source_intake and isinstance(multi_source_rows, list)
        else -1)
    expected_intake_schema = ("sentientos.contrastive_source_intake:v2"
        if packet_schema == _PACKET_SCHEMA_V7 else
        "sentientos.contrastive_source_intake:v3" if is_multi_source_intake else
        "sentientos.contrastive_source_intake:v1")
    if packet_schema == _PACKET_SCHEMA_V7:
        if prior_intake_path is None or intake_rebinding_path is None:
            raise ValueError("v7_intake_rebinding_inputs_required")
        prior_intake = _read_json(prior_intake_path)
        intake_rebinding = _read_json(intake_rebinding_path)
        intake_rebinding_digest = _verify_v7_intake_rebinding(
            prior_packet=prior_packet, packet=packet,
            prior_intake=prior_intake, intake=intake,
            rebinding=intake_rebinding)
    if (context != packet.get("experience_context")
            or intake.get("schema_version") != expected_intake_schema
            or _semantic_digest(intake, "intake_digest") !=
                intake.get("intake_digest")
            or intake.get("packet_digest") != packet.get("packet_digest")
            or intake.get("source_cases_digest") !=
                packet.get("source_cases_digest")
            or intake.get("source_case_evidence_digests") != [
                case.get("evidence_digest") for case in packet["source_cases"]]
            or intake.get("source_case_count") != len(packet["source_cases"])
            or intake.get("source_probe_count") != len({
                (case.get("source_task_digest"),
                    json.loads(case["context_summary"]).get("probe_input"))
                for case in packet["source_cases"]})
            or intake.get("source_record_count") != (
                multi_source_count if is_multi_source_intake else 1)
            or intake.get("source_task_digest_count") != (
                len({case.get("source_task_digest")
                    for case in packet["source_cases"]})
                if is_multi_source_intake else 1)
            or intake.get("success_case_count") !=
                packet.get("success_case_count")
            or intake.get("failure_case_count") !=
                packet.get("failure_case_count")
            or intake.get("future_target_probe_values_included") is not False
            or intake.get("model_inference_performed") is not False):
        raise ValueError("experience_source_intake_binding_invalid")
    if archive_root is not None:
        if is_multi_source_intake:
            _verify_multi_source_intake(archive_root=archive_root,
                packet=packet, intake=intake)
        else:
            _verify_source_intake(archive_root=archive_root, packet=packet,
                intake=intake)

    prior_prompt = prior_prompt_path.read_bytes()
    prompt = prompt_path.read_bytes()
    prior_request = _canonical_request(prior_packet)
    request = _canonical_request(packet)
    if (prior_prompt.count(prior_request) != 1
            or prompt.count(request) != 1):
        raise ValueError("experience_prompt_request_missing_or_duplicated")
    prior_prefix, prior_suffix = prior_prompt.split(prior_request)
    prefix, suffix = prompt.split(request)
    if (prefix != prior_prefix or suffix != prior_suffix):
        raise ValueError("experience_prompt_template_changed")

    prompt_digest = "sha256:" + hashlib.sha256(prompt).hexdigest()
    _semantic_digest(token_audit, "audit_digest")
    context_digest = packet["experience_context"]["context_digest"]
    expected_audit_values = {
        "schema_version": "sentientos.contrastive_candidate_prompt_token_audit:v3",
        "packet_digest": packet["packet_digest"],
        "request_digest": packet["request_digest"],
        "request_utf8_bytes": packet["request_utf8_bytes"],
        "experience_context_digest": context_digest,
        "prompt_digest": prompt_digest,
        "prompt_utf8_bytes": len(prompt),
        "answer_keys_included": False,
        "source_answer_values_included": True,
        "held_out_material_included": False,
        "inference_performed": False,
        "target_probe_values_included": False,
        "model_tag": "sentientos-hermes4:14b-q4km",
        "model_blob_digest": "sha256:7ad9be1e446e3da0c149fdf55284c90be666d3e13c6e2581587853f4f9538073",
        "model_blob_size": 9001753536,
        "ollama_template_digest": "sha256:13584952422bdecb6144b2071ce16c7e4fa90b37c89d7b99fec2c206d690c4292",
        "tokenizer_build": "llama.cpp b13016 Windows x64 CPU",
        "tokenizer_archive_digest": "sha256:7e207a3cc9308f053f217bbf8b4f073625cff47bc48a54e6cf1132afb2a892aa",
        "prompt_template": "exact local Ollama template rendered with no system message",
        "model_context_tokens": 4096,
        "tokenizer_options": {"add_bos": "model_default", "cuda_visible_devices": "", "parse_special": True, "threads": 1},
    }
    audit_mismatches = [key for key, expected in expected_audit_values.items()
        if token_audit.get(key) != expected]
    if type(token_audit.get("token_count")) is not int:
        audit_mismatches.append("token_count_type")
    if type(token_audit.get("generation_reserve_tokens")) is not int:
        audit_mismatches.append("generation_reserve_tokens_type")
    if (type(token_audit.get("generation_reserve_tokens")) is int
            and token_audit["generation_reserve_tokens"] <= 0):
        audit_mismatches.append("generation_reserve_tokens_value")
    if (type(token_audit.get("token_count")) is int
            and type(token_audit.get("generation_reserve_tokens")) is int
            and token_audit["token_count"] + token_audit["generation_reserve_tokens"] > 4096):
        audit_mismatches.append("generation_reserve_exceeds_context")
    if (type(token_audit.get("token_count")) is int
            and token_audit["token_count"] > 4096):
        audit_mismatches.append("input_exceeds_context")
    if audit_mismatches:
        raise ValueError("experience_token_audit_binding_invalid:" + ",".join(audit_mismatches))
    body = {
        "schema_version": "sentientos.experience_packet_verification_audit:v1",
        "status": "experience_packet_bindings_verified",
        "packet_digest": packet["packet_digest"],
        "source_cases_digest": packet["source_cases_digest"],
        "experience_context_digest": context_digest,
        "source_case_count": len(packet["source_cases"]),
        "source_probe_count": intake["source_probe_count"],
        "source_provenance_verified": archive_root is not None,
        "verification_posture": (
            "source_archive_receipts_and_scores_reopened"
            if archive_root is not None else
            "packet_prompt_bindings_only_source_receipts_not_reopened"),
        "token_count": token_audit["token_count"],
        "generation_reserve_tokens": token_audit[
            "generation_reserve_tokens"],
        "model_context_tokens": token_audit["model_context_tokens"],
        "source_intake_rebinding_digest": intake_rebinding_digest,
        "inference_performed": False}
    return {**body, "audit_digest": digest(body)}


def main() -> int:
    parser = argparse.ArgumentParser()
    for name in ("packet", "context", "intake", "prior-packet", "prior-prompt",
            "prompt", "token-audit"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--prior-intake", type=Path)
    parser.add_argument("--intake-rebinding", type=Path)
    parser.add_argument("--archive-root", type=Path)
    args = parser.parse_args()
    result = verify_experience_packet(packet_path=args.packet,
        context_path=args.context, intake_path=args.intake,
        prior_packet_path=args.prior_packet,
        prior_prompt_path=args.prior_prompt, prompt_path=args.prompt,
        token_audit_path=args.token_audit,
        prior_intake_path=args.prior_intake,
        intake_rebinding_path=args.intake_rebinding,
        archive_root=args.archive_root)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
