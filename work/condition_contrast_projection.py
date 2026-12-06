"""Project receipt-bound history-condition outcomes without calling them conflicts.

This workbench projection adapts condition-aware experience representation to
SentientOS's existing controlled-task history effect. It is descriptive only:
it grants no authority, does not establish transfer applicability, and cannot
turn an exposure effect into a general abstention or conflict policy.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from sentientos.federated_history_source_manifest import digest_payload


SCHEMA_VERSION = "sentientos.condition_contrast_projection:v1"
_CONDITIONS = ("history_present", "history_withheld", "history_restored")
_SHA256 = re.compile(r"sha256:[0-9a-f]{64}\Z")


def _outcome(correct: object, abstained: object) -> str:
    if type(abstained) is not bool or type(correct) not in {bool, type(None)}:
        raise ValueError("condition_contrast_probe_outcome_invalid")
    if abstained:
        if correct is not None:
            raise ValueError("condition_contrast_abstention_score_invalid")
        return "abstained"
    if correct is None:
        raise ValueError("condition_contrast_unscored_answer_invalid")
    return "correct" if correct else "incorrect"


def project_condition_contrast(effect: object) -> dict[str, Any]:
    """Project per-probe dispositions from a complete, digest-bound effect.

    The input is the v2 ``controlled_task_history_effect`` emitted by the
    resident cognition source. The projection retains exact task and probe
    scope, all three exposure-condition outcomes, and the score/receipt
    bindings. It deliberately emits no ``CONFLICT`` disposition: condition
    contrasts describe what changed under history exposure, not whether
    independently supported rules disagree.
    """
    if not isinstance(effect, Mapping):
        raise ValueError("condition_contrast_effect_invalid")
    semantic = dict(effect)
    claimed_digest = semantic.pop("comparison_digest", None)
    if (effect.get("schema_version") != "sentientos.controlled_task_history_effect:v2"
            or claimed_digest != digest_payload(semantic)
            or effect.get("posture") != "complete_comparable_condition_scores"
            or effect.get("historical_only") is not True
            or effect.get("current_truth") is not False
            or effect.get("authority") is not False
            or effect.get("learning_established") is not False
            or not isinstance(effect.get("task_family_id"), str)
            or not effect.get("task_family_id")
            or not isinstance(effect.get("task_digest"), str)
            or _SHA256.fullmatch(effect["task_digest"]) is None):
        raise ValueError("condition_contrast_effect_unverified")

    bindings = effect.get("condition_score_bindings")
    if not isinstance(bindings, list) or len(bindings) != len(_CONDITIONS):
        raise ValueError("condition_contrast_score_bindings_invalid")
    binding_map: dict[str, dict[str, str]] = {}
    for row in bindings:
        if (not isinstance(row, Mapping)
                or set(row) != {"condition_id", "score_digest",
                    "inference_receipt_id", "inference_receipt_digest"}
                or row.get("condition_id") not in _CONDITIONS
                or not isinstance(row.get("score_digest"), str)
                or _SHA256.fullmatch(row["score_digest"]) is None
                or not isinstance(row.get("inference_receipt_id"), str)
                or not row["inference_receipt_id"]
                or not isinstance(row.get("inference_receipt_digest"), str)
                or re.fullmatch(r"(?:sha256:)?[0-9a-f]{64}",
                    row["inference_receipt_digest"]) is None):
            raise ValueError("condition_contrast_score_binding_invalid")
        condition = row["condition_id"]
        if condition in binding_map:
            raise ValueError("condition_contrast_duplicate_score_binding")
        binding_map[condition] = {
            key: row[key] for key in ("score_digest", "inference_receipt_id",
                "inference_receipt_digest")}
    if set(binding_map) != set(_CONDITIONS):
        raise ValueError("condition_contrast_condition_bindings_incomplete")

    transitions = effect.get("probe_transitions")
    if (not isinstance(transitions, list)
            or type(effect.get("probe_count")) is not int
            or not 1 <= effect["probe_count"] <= 16
            or len(transitions) != effect["probe_count"]):
        raise ValueError("condition_contrast_transitions_invalid")
    seen: set[int] = set()
    projected: list[dict[str, Any]] = []
    for row in transitions:
        if not isinstance(row, Mapping) or type(row.get("probe_input")) is not int:
            raise ValueError("condition_contrast_transition_invalid")
        probe = row["probe_input"]
        if probe in seen:
            raise ValueError("condition_contrast_duplicate_probe")
        seen.add(probe)
        correct = row.get("correct_by_condition")
        abstained = row.get("abstained_by_condition")
        if (not isinstance(correct, Mapping) or set(correct) != set(_CONDITIONS)
                or not isinstance(abstained, Mapping)
                or set(abstained) != set(_CONDITIONS)):
            raise ValueError("condition_contrast_condition_outcomes_invalid")
        outcomes = {condition: _outcome(correct[condition], abstained[condition])
            for condition in _CONDITIONS}
        present = outcomes["history_present"]
        withheld = outcomes["history_withheld"]
        restored = outcomes["history_restored"]
        if present == withheld == restored:
            pattern = "condition_invariant"
        elif restored == present:
            pattern = "history_effect_reversed_by_restoration"
        else:
            pattern = "restoration_did_not_match_present"
        projected.append({
            "probe_input": probe,
            "outcome_by_condition": outcomes,
            "condition_pattern": pattern,
            "knowledge_conflict": "not_inferred_from_condition_contrast",
        })

    if len(seen) != effect["probe_count"]:
        raise ValueError("condition_contrast_probe_coverage_invalid")
    body: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "task_family_id": effect["task_family_id"],
        "source_task_digest": effect["task_digest"],
        "source_comparison_digest": claimed_digest,
        "source_condition_score_bindings": [
            {"condition_id": condition, **binding_map[condition]}
            for condition in _CONDITIONS],
        "probe_contrasts": sorted(projected, key=lambda item: item["probe_input"]),
        "scope": "same_task_probe_history_exposure_contrast",
        "historical_only": True,
        "current_truth": False,
        "authority": False,
        "knowledge_conflict_inferred": False,
        "transfer_applicability_established": False,
    }
    body["projection_digest"] = digest_payload(body)
    return body


def verify_condition_contrast_projection(projection: object) -> None:
    """Check projection shape and digest; source receipt validation stays upstream."""
    if not isinstance(projection, Mapping):
        raise ValueError("condition_contrast_projection_invalid")
    expected_fields = {
        "schema_version", "task_family_id", "source_task_digest",
        "source_comparison_digest", "source_condition_score_bindings",
        "probe_contrasts", "scope", "historical_only", "current_truth",
        "authority", "knowledge_conflict_inferred",
        "transfer_applicability_established", "projection_digest",
    }
    semantic = dict(projection)
    claimed_digest = semantic.pop("projection_digest", None)
    if (set(projection) != expected_fields
            or projection.get("schema_version") != SCHEMA_VERSION
            or claimed_digest != digest_payload(semantic)
            or not isinstance(projection.get("task_family_id"), str)
            or not projection["task_family_id"]
            or not isinstance(projection.get("source_task_digest"), str)
            or _SHA256.fullmatch(projection["source_task_digest"]) is None
            or not isinstance(projection.get("source_comparison_digest"), str)
            or _SHA256.fullmatch(projection["source_comparison_digest"]) is None
            or projection.get("scope") != "same_task_probe_history_exposure_contrast"
            or projection.get("historical_only") is not True
            or projection.get("current_truth") is not False
            or projection.get("authority") is not False
            or projection.get("knowledge_conflict_inferred") is not False
            or projection.get("transfer_applicability_established") is not False
            or not isinstance(projection.get("probe_contrasts"), list)
            or not 1 <= len(projection["probe_contrasts"]) <= 16):
        raise ValueError("condition_contrast_projection_digest_or_posture_invalid")
    bindings = projection.get("source_condition_score_bindings")
    if (not isinstance(bindings, list) or len(bindings) != len(_CONDITIONS)
            or any(not isinstance(row, Mapping)
                or set(row) != {"condition_id", "score_digest",
                    "inference_receipt_id", "inference_receipt_digest"}
                or row.get("condition_id") != condition
                or not isinstance(row.get("score_digest"), str)
                or _SHA256.fullmatch(row["score_digest"]) is None
                or not isinstance(row.get("inference_receipt_id"), str)
                or not row["inference_receipt_id"]
                or not isinstance(row.get("inference_receipt_digest"), str)
                or re.fullmatch(r"(?:sha256:)?[0-9a-f]{64}",
                    row["inference_receipt_digest"]) is None
                for row, condition in zip(bindings, _CONDITIONS, strict=True))):
        raise ValueError("condition_contrast_projection_bindings_invalid")
    # Reconstructing from a minimal source-shaped effect is intentionally not
    # attempted here: source receipt validation belongs to the resident ledger.
    seen: set[int] = set()
    for row in projection["probe_contrasts"]:
        if (not isinstance(row, Mapping)
                or set(row) != {"probe_input", "outcome_by_condition",
                    "condition_pattern", "knowledge_conflict"}
                or type(row.get("probe_input")) is not int
                or row["probe_input"] in seen
                or row.get("condition_pattern") not in {
                    "condition_invariant", "history_effect_reversed_by_restoration",
                    "restoration_did_not_match_present"}
                or row.get("knowledge_conflict")
                    != "not_inferred_from_condition_contrast"):
            raise ValueError("condition_contrast_projection_row_invalid")
        seen.add(row["probe_input"])
        outcomes = row.get("outcome_by_condition")
        if (not isinstance(outcomes, Mapping) or set(outcomes) != set(_CONDITIONS)
                or any(value not in {"correct", "incorrect", "abstained"}
                    for value in outcomes.values())):
            raise ValueError("condition_contrast_projection_outcome_invalid")
        expected_pattern = (
            "condition_invariant"
            if outcomes["history_present"] == outcomes["history_withheld"]
                == outcomes["history_restored"]
            else "history_effect_reversed_by_restoration"
            if outcomes["history_restored"] == outcomes["history_present"]
            else "restoration_did_not_match_present")
        if row["condition_pattern"] != expected_pattern:
            raise ValueError("condition_contrast_projection_pattern_mismatch")
