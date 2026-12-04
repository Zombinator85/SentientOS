#!/usr/bin/env python3
"""Independently verify receipt and outcome bindings for one private cognition cycle.

The report intentionally excludes prompts, raw answers, task details, and local paths.
It validates recorded bindings; it does not establish answer correctness or causality.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any, Mapping


_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_LEGACY_KEYS = (
    "request", "status", "reason_codes", "output_digest", "output_size_bytes",
    "generation_config", "admission_decision_ref", "purpose", "output_truncated",
    "fallback_occurred", "effects",
)
_FORBIDDEN_EFFECTS = ("provider_network", "tool", "memory", "action", "adoption",
                     "repository_mutation")


class VerificationError(ValueError):
    pass


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")


def _digest(value: Any) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def _read_json(path: Path) -> Any:
    if path.is_symlink() or not path.is_file():
        raise VerificationError("unsafe_or_missing_json_file")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise VerificationError("invalid_json_file") from exc


def _receipt_semantic_payload(receipt: Mapping[str, Any]) -> dict[str, Any]:
    schema = receipt.get("schema_version")
    if schema is None:
        return {key: receipt.get(key) for key in _LEGACY_KEYS}
    if schema not in {
        "sentientos.local_model_invocation_receipt:v2",
        "sentientos.local_model_invocation_receipt:v3",
    }:
        raise VerificationError("unsupported_receipt_schema")
    keys = ("schema_version", *_LEGACY_KEYS, "observed_at")
    semantic = {key: receipt.get(key) for key in keys}
    if schema.endswith(":v3"):
        semantic["backend_completion"] = receipt.get("backend_completion")
    return semantic


def _verify_receipt(receipt: Mapping[str, Any], expected_id: str) -> None:
    semantic = _receipt_semantic_payload(receipt)
    digest = _digest(semantic)
    if receipt.get("receipt_digest") != digest:
        raise VerificationError("receipt_digest_mismatch")
    if expected_id != "lmrec-" + digest[:24] or receipt.get("receipt_id") != expected_id:
        raise VerificationError("receipt_id_mismatch")
    request = receipt.get("request")
    if not isinstance(request, Mapping) or not _HEX64.fullmatch(
            str(request.get("prompt_digest", ""))):
        raise VerificationError("receipt_prompt_binding_invalid")
    output_digest = receipt.get("output_digest")
    if output_digest is not None and not _HEX64.fullmatch(str(output_digest)):
        raise VerificationError("receipt_output_binding_invalid")
    effects = receipt.get("effects")
    if not isinstance(effects, Mapping) or any(bool(effects.get(key))
            for key in _FORBIDDEN_EFFECTS):
        raise VerificationError("receipt_effect_posture_invalid")
    if receipt.get("fallback_occurred") is True or receipt.get("output_truncated") is True:
        raise VerificationError("receipt_fallback_or_truncation_present")
    allocation = receipt.get("resource_allocation_digest")
    attempt = receipt.get("resource_attempt_id")
    consumption = receipt.get("resource_consumption_receipt_digests") or []
    if allocation is not None or attempt is not None or consumption:
        if not isinstance(allocation, str) or not isinstance(attempt, str) or not consumption:
            raise VerificationError("receipt_resource_linkage_incomplete")
        linkage = {
            "receipt_digest": receipt.get("receipt_digest"),
            "allocation_digest": allocation,
            "attempt_id": attempt,
            "consumption_receipt_digests": tuple(consumption),
        }
        if receipt.get("resource_linkage_digest") != _digest(linkage):
            raise VerificationError("receipt_resource_linkage_mismatch")


def _walk(value: Any):
    if isinstance(value, Mapping):
        yield value
        for child in value.values():
            yield from _walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk(child)


def verify(run_root: Path) -> dict[str, Any]:
    if run_root.is_symlink() or not run_root.is_dir():
        raise VerificationError("run_root_invalid")
    root = run_root.resolve(strict=True)
    if not root.is_dir():
        raise VerificationError("run_root_invalid")
    result = _read_json(root / "cycle-result.json")
    if not isinstance(result, Mapping):
        raise VerificationError("cycle_result_invalid")
    if result.get("status") not in {"complete", "completed"}:
        raise VerificationError("cycle_result_not_complete")
    if result.get("causal_or_learning_claim_made") is True:
        raise VerificationError("unsupported_claim_present")

    receipt_dir = root / "inference-custody" / "receipts"
    if receipt_dir.is_symlink() or not receipt_dir.is_dir():
        raise VerificationError("receipt_directory_missing_or_unsafe")
    receipts: dict[str, Mapping[str, Any]] = {}
    for path in sorted(receipt_dir.glob("lmrec-*.json")):
        payload = _read_json(path)
        if not isinstance(payload, Mapping):
            raise VerificationError("receipt_payload_invalid")
        receipt_id = payload.get("receipt_id")
        if not isinstance(receipt_id, str) or path.stem != receipt_id:
            raise VerificationError("receipt_filename_binding_mismatch")
        if receipt_id in receipts:
            raise VerificationError("duplicate_receipt_id")
        _verify_receipt(payload, receipt_id)
        receipts[receipt_id] = payload

    bindings: dict[str, str] = {}
    cited = 0
    for node in _walk(result):
        receipt_id = node.get("inference_receipt_id")
        if receipt_id is None:
            continue
        cited += 1
        receipt_digest = node.get("inference_receipt_digest")
        if (not isinstance(receipt_id, str) or receipt_id not in receipts
                or receipt_digest != receipts[receipt_id].get("receipt_digest")):
            raise VerificationError("result_receipt_reference_mismatch")
        prior = bindings.setdefault(receipt_id, receipt_digest)
        if prior != receipt_digest:
            raise VerificationError("conflicting_receipt_reference")
        receipt = receipts[receipt_id]
        request = receipt["request"]
        result_prompt_digest = node.get("prompt_digest")
        receipt_prompt_digest = request.get("prompt_digest")
        if result_prompt_digest is not None and result_prompt_digest not in {
                receipt_prompt_digest, "sha256:" + str(receipt_prompt_digest)}:
            raise VerificationError("result_prompt_digest_mismatch")
        if node.get("output_digest") is not None and (
                node.get("output_digest") != receipt.get("output_digest")):
            raise VerificationError("result_output_digest_mismatch")
        if node.get("generation_config") is not None and (
                node.get("generation_config") != receipt.get("generation_config")):
            raise VerificationError("result_generation_config_mismatch")
        model_identity = node.get("active_model_identity")
        if model_identity is not None and model_identity != request.get("active_model_identity"):
            raise VerificationError("result_model_identity_mismatch")
        response_digest = node.get("response_digest")
        response = node.get("validated_response", node.get("response"))
        if isinstance(response_digest, str) and isinstance(response, str):
            actual = _digest({"text": response})
            if response_digest != actual:
                raise VerificationError("result_response_digest_mismatch")

    if cited == 0:
        raise VerificationError("no_receipt_references_found")

    recall = result.get("historical_companion_recall")
    if isinstance(recall, Mapping):
        history = recall.get("history_record_ids", [])
        retrieved = recall.get("prior_record_ids", [])
        if not isinstance(history, list) or not isinstance(retrieved, list):
            raise VerificationError("history_citation_shape_invalid")
        history_bound = bool(history) and set(history).issubset(set(retrieved))
        reports_past_idle = recall.get("reports_past_idle") is True
        demonstrated = reports_past_idle and history_bound and (
            recall.get("response_lineage_verified") is True)
        if ("history_citation_bound" in recall
                and recall.get("history_citation_bound") is not history_bound):
            raise VerificationError("history_citation_classification_mismatch")
        if ("demonstrated_history_use" in recall
                and recall.get("demonstrated_history_use") is not demonstrated):
            raise VerificationError("history_use_classification_mismatch")
        if ("reports_past_idle" not in recall
                or "demonstrated_history_use" not in recall):
            demonstrated = None

    dispositions = Counter()
    intervention = result.get("later_companion_decision_intervention")
    conditions = intervention.get("conditions", []) if isinstance(intervention, Mapping) else []
    for condition in conditions if isinstance(conditions, list) else []:
        if isinstance(condition, Mapping):
            disposition = condition.get("disposition")
            if isinstance(disposition, str):
                dispositions[disposition] += 1

    replay_measurement = None
    replay = result.get("history_intervention")
    replay_conditions = replay.get("conditions") if isinstance(replay, Mapping) else None
    if isinstance(replay_conditions, list):
        by_condition = {item.get("condition_id"): item for item in replay_conditions
                        if isinstance(item, Mapping)}
        present = by_condition.get("history_present")
        withheld = by_condition.get("history_withheld")
        restored = by_condition.get("history_restored")
        if present is None or withheld is None or restored is None:
            raise VerificationError("history_replay_conditions_incomplete")
        calculated = {
            "prompt_digest_matches": present.get("prompt_digest") == restored.get("prompt_digest"),
            "generation_config_matches": present.get("generation_config") == restored.get("generation_config"),
            "active_model_identity_matches": present.get("active_model_identity") == restored.get("active_model_identity"),
            "output_digest_matches": present.get("output_digest") == restored.get("output_digest"),
        }
        recorded = replay.get("same_history_replay")
        if not isinstance(recorded, Mapping) or any(
                recorded.get(key) is not value for key, value in calculated.items()):
            raise VerificationError("history_replay_classification_mismatch")
        if present.get("developmental_projection_present") is not True:
            raise VerificationError("history_present_projection_mismatch")
        if withheld.get("developmental_projection_present") is not False:
            raise VerificationError("history_withheld_projection_mismatch")
        if restored.get("developmental_projection_present") is not True:
            raise VerificationError("history_restored_projection_mismatch")
        replay_measurement = calculated

    proposal_measurement = None
    proposal = result.get("model_proposal_before_synthetic_action")
    if isinstance(proposal, Mapping):
        requested = proposal.get("requested_pose")
        predicted = proposal.get("predicted_pose")
        if requested not in {"reach", "idle"} or predicted not in {"reach", "idle"}:
            raise VerificationError("proposal_pose_measurement_invalid")
        goal_aligned = requested == "reach"
        prediction_consistent = predicted == requested
        proposal_measurement = {
            "requested_pose": requested,
            "predicted_pose": predicted,
            "goal_aligned": goal_aligned,
            "prediction_consistent_with_request": prediction_consistent,
        }
        claimed = result.get("pre_action_decision_measurement")
        if isinstance(claimed, Mapping):
            if claimed.get("prediction_consistent_with_request") is not prediction_consistent:
                raise VerificationError("proposal_prediction_consistency_mismatch")
            if ("requested_action_goal_aligned" in claimed
                    and claimed.get("requested_action_goal_aligned") is not goal_aligned):
                raise VerificationError("proposal_goal_boolean_mismatch")
            if ("prediction_matches_requested_pose" in claimed
                    and claimed.get("prediction_matches_requested_pose")
                        is not prediction_consistent):
                raise VerificationError("proposal_prediction_boolean_mismatch")
            expected_label = "goal_aligned" if goal_aligned else "goal_not_aligned"
            if claimed.get("goal_alignment") != expected_label:
                raise VerificationError("proposal_goal_alignment_mismatch")

    transfer_measurement = None
    transfer = result.get("objective_task_family_transfer")
    outcome = transfer.get("acquisition_task_outcome") if isinstance(transfer, Mapping) else None
    eligibility = transfer.get("transfer_eligibility") if isinstance(transfer, Mapping) else None
    if isinstance(outcome, Mapping) and isinstance(eligibility, Mapping):
        correct_counts = outcome.get("condition_correct_counts")
        probe_count = outcome.get("probe_count")
        accurate_count = outcome.get("retained_accurate_example_count")
        inaccurate_count = outcome.get("retained_inaccurate_example_count")
        eligible_count = eligibility.get("accurate_example_count")
        required_count = eligibility.get("required_accurate_example_count")
        if (not isinstance(correct_counts, list)
                or not all(type(value) is int and value >= 0 for value in correct_counts)
                or type(probe_count) is not int or probe_count != len(correct_counts)
                or type(accurate_count) is not int or accurate_count < 0
                or type(inaccurate_count) is not int or inaccurate_count < 0
                or type(eligible_count) is not int or eligible_count != accurate_count
                or type(required_count) is not int or required_count < 1):
            raise VerificationError("task_family_transfer_preflight_shape_invalid")
        if outcome.get("history_present_correct_count") != (
                correct_counts[0] if correct_counts else 0):
            raise VerificationError("task_family_transfer_score_mismatch")
        has_baseline_gate = (
            "history_withheld_baseline_competence_qualified" in eligibility)
        baseline_qualified = eligibility.get(
            "history_withheld_baseline_competence_qualified",
            outcome.get("baseline_competence_qualified", True))
        if type(baseline_qualified) is not bool:
            raise VerificationError("task_family_baseline_qualification_invalid")
        baseline_count = outcome.get("history_withheld_baseline_correct_count")
        baseline_threshold = outcome.get("baseline_competence_threshold")
        if baseline_threshold is not None:
            if (type(baseline_threshold) is not int or baseline_threshold < 1
                    or type(baseline_count) is not int
                    or baseline_count != (correct_counts[1] if len(correct_counts) > 1 else 0)):
                raise VerificationError("task_family_baseline_score_mismatch")
            measured_baseline = baseline_count >= baseline_threshold
            recorded_baseline = outcome.get("baseline_competence_qualified")
            if recorded_baseline is not None and recorded_baseline is not measured_baseline:
                raise VerificationError("task_family_baseline_qualification_mismatch")
            if has_baseline_gate and baseline_qualified is not measured_baseline:
                raise VerificationError("task_family_baseline_score_mismatch")
        enough_examples = accurate_count >= required_count
        expected_eligible = enough_examples and (
            baseline_qualified if has_baseline_gate else True)
        if eligibility.get("eligible") is not expected_eligible:
            raise VerificationError("task_family_transfer_eligibility_mismatch")
        if not expected_eligible:
            expected_reason = (
                "skipped_history_withheld_baseline_competence_not_demonstrated"
                if enough_examples and not baseline_qualified else
                "skipped_insufficient_accurate_acquisition_examples")
            if transfer.get("status") != expected_reason:
                raise VerificationError("task_family_transfer_skip_reason_mismatch")
        transfer_measurement = {
            "status": transfer.get("status"),
            "probe_count": probe_count,
            "acquisition_condition_correct_counts": correct_counts,
            "retained_accurate_examples": accurate_count,
            "required_accurate_examples": required_count,
            "baseline_competence_qualified": baseline_qualified,
            "eligible": expected_eligible,
            "scope": "recorded preflight arithmetic; not transfer performance",
        }

    scored_transfer = None
    if (isinstance(transfer, Mapping)
            and transfer.get("status") == "completed_scored_intervention"):
        conditions = transfer.get("conditions")
        counts = transfer.get("condition_correct_counts")
        required_probe_count = transfer.get("required_probe_count")
        condition_order = ("history_present", "history_withheld", "history_restored")
        if (required_probe_count is None and isinstance(conditions, list)
                and conditions and isinstance(conditions[0], Mapping)):
            required_probe_count = conditions[0].get("probe_count")
        if (not isinstance(conditions, list) or len(conditions) != 3
                or tuple(item.get("condition_id") for item in conditions
                         if isinstance(item, Mapping)) != condition_order
                or not isinstance(counts, list) or len(counts) != 3
                or not all(type(count) is int and count >= 0 for count in counts)
                or type(required_probe_count) is not int or required_probe_count < 1):
            raise VerificationError("task_family_scored_intervention_shape_invalid")
        observed_counts = []
        for item in conditions:
            count = item.get("correct_count")
            probes = item.get("probe_count")
            retrieved = item.get("retrieved_record_ids")
            if (type(count) is not int or count < 0
                    or type(probes) is not int or probes != required_probe_count
                    or count > probes or not isinstance(retrieved, list)):
                raise VerificationError("task_family_condition_score_invalid")
            observed_counts.append(count)
            history_record_id = transfer.get("acquisition_history_record_id")
            expected_retrieved = (
                isinstance(history_record_id, str) and history_record_id in retrieved)
            if ("task_family_history_record_id_retrieved" in item
                    and item.get("task_family_history_record_id_retrieved") is not expected_retrieved):
                raise VerificationError("task_family_history_retrieval_mismatch")
        if list(counts) != observed_counts:
            raise VerificationError("task_family_condition_counts_mismatch")
        history_delta = counts[0] - counts[1]
        restoration_delta = counts[0] - counts[2]
        if transfer.get("history_correct_probe_delta") != history_delta:
            raise VerificationError("task_family_history_delta_mismatch")
        if transfer.get("restoration_correct_probe_delta") != restoration_delta:
            raise VerificationError("task_family_restoration_delta_mismatch")
        if transfer.get("history_condition_difference_observed") is not (
                history_delta != 0):
            raise VerificationError("task_family_history_difference_mismatch")
        if transfer.get("restoration_matches_present") is not (
                counts[0] == counts[2]):
            raise VerificationError("task_family_restoration_classification_mismatch")
        scored_transfer = {
            "condition_correct_counts": list(counts),
            "probe_count_per_condition": required_probe_count,
            "history_present_minus_withheld": history_delta,
            "present_minus_restored": restoration_delta,
            "restoration_correct_count_matches_present": counts[0] == counts[2],
            "scope": "artifact-recorded scores; evaluator outputs not independently rescored",
        }

    return {
        "status": "verified",
        "run_id": result.get("run_id"),
        "receipt_files_verified": len(receipts),
        "result_receipt_references_verified": cited,
        "unique_result_receipts_bound": len(bindings),
        "intervention_conditions": sum(dispositions.values()),
        "intervention_dispositions": dict(sorted(dispositions.items())),
        "history_restoration_replay": replay_measurement,
        "pre_action_proposal_alignment": proposal_measurement,
        "task_family_transfer_preflight": transfer_measurement,
        "task_family_transfer_scoring": scored_transfer,
        "history_citation_bound": (
            recall.get("history_citation_bound") if isinstance(recall, Mapping) else None),
        "history_use_demonstrated": (
            recall.get("demonstrated_history_use") if isinstance(recall, Mapping) else None),
        "interpretation_limit": "recorded bindings only; no answer-correctness or causal claim",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", required=True, type=Path)
    args = parser.parse_args()
    try:
        report = verify(args.run_root)
    except (OSError, VerificationError) as exc:
        code = str(exc) if isinstance(exc, VerificationError) else "verification_io_error"
        print(json.dumps({"status": "failed_closed", "reason": code}, sort_keys=True))
        return 2
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
