"""Join verified request exposure to answer-free vector-check score reports."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work.negative_guidance_intervention import digest
from work.summarize_rootless_history_campaign_calibration import _read_json


EXPOSURE_SCHEMA = "sentientos.verified_history_prompt_exposure:v1"
SCORE_SCHEMAS = {
    "sentientos.affine_vector_check_pair_score:v1",
    "sentientos.affine_vector_check_pair_score:v2",
    "sentientos.affine_vector_check_pair_score:v3",
}
OUTCOMES = {"correct", "repeated_rejected_error", "other_error", "abstained"}
DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
SHA256_TEXT = re.compile(r"(?:sha256:)?[0-9a-f]{64}\Z")


def _canonical_sha256(value: Any) -> str | None:
    if not isinstance(value, str) or SHA256_TEXT.fullmatch(value) is None:
        return None
    return "sha256:" + value.removeprefix("sha256:")


def join(exposure: dict[str, Any], score: dict[str, Any]) -> dict[str, Any]:
    """Require one exact receipt/request match; emit counts, never answer content."""
    if not isinstance(exposure, dict) or not isinstance(score, dict):
        raise ValueError("exposure and score inputs must be JSON objects")
    if (exposure.get("schema_version") != EXPOSURE_SCHEMA
            or not isinstance(exposure.get("observation_id"), str)
            or not exposure["observation_id"]
            or exposure.get("historical_only") is not True
            or exposure.get("authority") is not False
            or exposure.get("exposure_claim") !=
                "request_content_only_no_attention_or_causal_claim"
            or exposure.get("posture") !=
                "exact_governed_request_prompt_digest"
            or not isinstance(exposure.get("exposure_digest"), str)
            or DIGEST.fullmatch(exposure["exposure_digest"]) is None
            or not isinstance(exposure.get("projection_digest"), str)
            or DIGEST.fullmatch(exposure["projection_digest"]) is None
            or not isinstance(exposure.get("inference_receipt_id"), str)
            or not exposure["inference_receipt_id"]
            or not all(_canonical_sha256(exposure.get(key)) is not None
                for key in ("inference_receipt_digest", "request_digest",
                    "observation_digest", "output_digest",
                    "active_model_identity_digest"))
            or _canonical_sha256(exposure.get("objective_task_digest")) is None
            or _canonical_sha256(exposure.get("objective_task_plan_digest")) is None
            or not isinstance(exposure.get("request_prompt_digest"), str)
            or SHA256_TEXT.fullmatch(
                exposure["request_prompt_digest"]) is None
            or not isinstance(exposure.get("task_family_id"), str)
            or not exposure["task_family_id"]
            or exposure.get("task_binding_posture") !=
                "exact_task_plan_and_probe_set"
            or type(exposure.get("task_probe_input_count")) is not int
            or exposure["task_probe_input_count"] <= 0
            or _canonical_sha256(exposure.get("task_probe_input_digest")) is None):
        raise ValueError("history exposure record is not a verified invocation projection")
    if digest({key: value for key, value in exposure.items()
            if key != "exposure_digest"}) != exposure["exposure_digest"]:
        raise ValueError("history exposure digest mismatch")
    if (score.get("schema_version") not in SCORE_SCHEMAS
            or score.get("inference_performed") is not True
            or not isinstance(score.get("score_digest"), str)
            or DIGEST.fullmatch(score["score_digest"]) is None
            or not isinstance(score.get("analysis_plan_digest"), str)
            or DIGEST.fullmatch(score["analysis_plan_digest"]) is None
            or score.get("learning_established") is not False
            or any(key in score for key in (
                "answers", "answer_key", "answer_vector", "probe_results",
                "raw_model_output"))
            or digest({key: value for key, value in score.items()
                if key != "score_digest"}) != score["score_digest"]):
        raise ValueError("score report is not an integrity-valid inference score")
    by_arm = score.get("by_arm")
    if (not isinstance(by_arm, dict)
            or set(by_arm) != {"vector_check_omitted", "vector_check_present"}
            or type(score.get("probe_count")) is not int
            or score["probe_count"] <= 0):
        raise ValueError("score report has no per-arm outcomes")
    matches = []
    for arm, row in by_arm.items():
        if not isinstance(row, dict):
            raise ValueError("score report arm summary is malformed")
        receipt_digest = _canonical_sha256(row.get("receipt_digest"))
        request_digest = _canonical_sha256(row.get("request_digest"))
        if receipt_digest is None or request_digest is None:
            raise ValueError("score report arm lacks exact invocation digests")
        if (receipt_digest == _canonical_sha256(
                    exposure["inference_receipt_digest"])
                and request_digest == _canonical_sha256(
                    exposure["request_digest"])):
            counts = row.get("outcome_counts")
            if (not isinstance(counts, dict) or set(counts) != OUTCOMES
                    or any(type(value) is not int or value < 0
                        for value in counts.values())
                    or sum(counts.values()) != score["probe_count"]
                    or row.get("answered_count") != score["probe_count"]
                        - counts["abstained"]
                    or not isinstance(row.get("objective_score_digest"), str)
                    or DIGEST.fullmatch(row["objective_score_digest"]) is None):
                raise ValueError("matched score arm outcome counts are malformed")
            matches.append((arm, row, counts))
    if len(matches) != 1:
        raise ValueError("exposure does not match exactly one scored invocation")
    arm, row, counts = matches[0]
    exposure_task = _canonical_sha256(exposure.get("objective_task_digest"))
    score_task = score.get("task_digest")
    if (score_task is not None
            and (_canonical_sha256(score_task) is None
                or exposure_task != _canonical_sha256(score_task))):
        raise ValueError("matched invocation task digest disagrees with score report")
    exposed_records = exposure.get("records")
    if not isinstance(exposed_records, list):
        raise ValueError("exposure projection records are malformed")
    exposed_record_summaries = []
    for item in exposed_records:
        if (not isinstance(item, dict)
                or not isinstance(item.get("record_digest"), str)
                or DIGEST.fullmatch(item["record_digest"]) is None):
            raise ValueError("exposure projection record reference is malformed")
        refs = {}
        for field in ("source_score_digests", "rejected_guess_digests",
                "candidate_strategy_digests"):
            values = item.get(field)
            if (not isinstance(values, list)
                    or any(not isinstance(value, str)
                        or DIGEST.fullmatch(value) is None for value in values)):
                raise ValueError("exposure projection digest references are malformed")
            refs[field] = list(values)
        exposed_record_summaries.append({
            "record_digest": item["record_digest"], **refs})
    return {
        "schema_version": "sentientos.history_prompt_exposure_score_join:v1",
        "posture": "exact_receipt_and_request_digest_match",
        "exposure_observation_id": exposure["observation_id"],
        "exposure_observation_digest": exposure["observation_digest"],
        "inference_receipt_id": exposure["inference_receipt_id"],
        "inference_receipt_digest": _canonical_sha256(
            exposure["inference_receipt_digest"]),
        "request_digest": _canonical_sha256(exposure["request_digest"]),
        "output_digest": _canonical_sha256(exposure["output_digest"]),
        "active_model_identity_digest": _canonical_sha256(
            exposure["active_model_identity_digest"]),
        "task_family_id": exposure.get("task_family_id"),
        "objective_task_digest": exposure_task,
        "objective_task_plan_digest": exposure.get("objective_task_plan_digest"),
        "history_projection_digest": exposure.get("projection_digest"),
        "exposed_history_records": exposed_record_summaries,
        "score_digest": score["score_digest"],
        "analysis_plan_digest": score.get("analysis_plan_digest"),
        "matched_arm": arm,
        "objective_score_digest": row.get("objective_score_digest"),
        "outcome_counts": {key: counts[key] for key in sorted(OUTCOMES)},
        "score_report_integrity_checked_not_rescored": True,
        "causal_influence_established": False,
        "authority": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exposure", type=Path, required=True,
        help="owner-verified answer-free exposure projection")
    parser.add_argument("--score", type=Path, required=True,
        help="integrity-valid answer-free paired score report")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = join(_read_json(args.exposure), _read_json(args.score))
    encoded = json.dumps(report, indent=2, sort_keys=True) + "\n"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(encoded, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
