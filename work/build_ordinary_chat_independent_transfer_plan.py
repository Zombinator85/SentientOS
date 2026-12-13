"""Build a CPU-only plan for independent ordinary-chat transfer trials.

This module generates no model calls. It separates the public execution plan
from the scoring key so an inference runner can keep expected outputs out of
all model-visible prompts.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import random
import re
from typing import Any

from sentientos.cognition_retrieval import (
    derive_ordinary_chat_integer_affine_hypothesis,
    derive_ordinary_chat_integer_affine_hypothesis_from_correct_rows,
    derive_ordinary_chat_integer_affine_negative_control,
)
from sentientos.developmental_model_replacement_experiment import (
    FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS,
    FIXED_OBJECTIVE_TASK_FAMILY_PROBE_RANGES,
)
from work.ordinary_chat_transfer_model_identity import (
    LEGACY_IDENTITY_NORMALIZATION, MODEL_ARTIFACT_BRIDGE_AUDIT_SHA256,
    LEGACY_MANIFEST_SIZE_BYTES, MODEL_ARTIFACT_SIZE_BYTES,
    MODEL_CONTENT_SHA256, MODEL_MANIFEST_SHA256,
)


ARMS = ("raw_history", "derived_rule", "sham_rule", "empty_history")
SESSIONS = ("immediate", "later")
TIERS = {
    "near": (10_001, 20_000),
    "middle": (50_000, 100_000),
    "far": (200_000, 1_000_000),
}
TASK_FAMILY_ID = "rootless_integer_affine_transfer_novel_range_v8"
TASK_MAPPING = (2, 1)
SUPPORT_INPUT_RANGE = (1_001, 10_000)
OUTPUT_CONSTRAINT = (
    "[RESPONSE_FORMAT_CONSTRAINT]\n"
    "JSON only: {\"answers\":[9 integers/null]}, in order.")
_HEX_DIGEST = re.compile(r"(?:sha256:)?[0-9a-f]{64}")


def _canonical_digest(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=True).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def _balanced_arm_orders(block_count: int, rng: random.Random
        ) -> list[tuple[str, ...]]:
    """Return seeded, randomized arm orders with balanced position exposure.

    The current draft has six task/session blocks and four arms. A randomized
    set of six permutations can leave an arm concentrated at one position.
    Four cyclic rows cover every arm once in every position; two additional
    non-overlapping rows raise each arm/position count to either one or two.
    """
    if type(block_count) is not int or block_count != 6:
        raise ValueError("balanced arm ordering requires six task/session blocks")
    base = list(ARMS)
    rng.shuffle(base)
    cyclic = [tuple(base[offset:] + base[:offset]) for offset in range(len(ARMS))]
    cyclic_set = set(cyclic)
    candidates = [order for order in itertools.permutations(ARMS)
        if order not in cyclic_set]
    pairs = [(first, second) for index, first in enumerate(candidates)
        for second in candidates[index + 1:]
        if all(left != right for left, right in zip(first, second))]
    if not pairs:
        raise AssertionError("six-block balanced arm schedule is unavailable")
    rng.shuffle(pairs)
    orders = cyclic + list(pairs[0])
    rng.shuffle(orders)
    return orders


def validate_prior_exposure_inventory(plan: dict[str, Any], *,
        require_supplied: bool) -> list[int]:
    """Validate the plan's prior-exposure denylist and held-out disjointness."""
    values = plan.get("prior_exposure_inputs")
    status = plan.get("prior_exposure_inventory_status")
    if (not isinstance(values, list)
            or any(type(value) is not int or value < 0 or value > 1_000_000
                for value in values)
            or values != sorted(set(values))
            or plan.get("prior_exposure_inputs_digest")
                != _canonical_digest(values)):
        raise ValueError("prior exposure input inventory is invalid")
    manifest_digest = plan.get("prior_exposure_source_manifest_digest")
    manifest = plan.get("prior_exposure_source_manifest")
    manifest_artifacts = (manifest.get("source_artifacts")
        if isinstance(manifest, dict) else None)
    valid_artifacts = (isinstance(manifest_artifacts, list)
        and all(isinstance(row, dict)
            and isinstance(row.get("artifact"), str)
            and row.get("artifact", "").startswith("artifacts/experiments/")
            and isinstance(row.get("artifact_sha256"), str)
            and _HEX_DIGEST.fullmatch(row["artifact_sha256"]) is not None
            and type(row.get("scoped_object_count")) is int
            and row["scoped_object_count"] >= 0
            and type(row.get("distinct_probe_input_count")) is int
            and row["distinct_probe_input_count"] >= 0
            and isinstance(row.get("probe_input_values_digest"), str)
            and _HEX_DIGEST.fullmatch(row["probe_input_values_digest"]) is not None
            for row in manifest_artifacts)
        and [row["artifact"] for row in manifest_artifacts]
            == sorted({row["artifact"] for row in manifest_artifacts}))
    valid_manifest = (isinstance(manifest, dict)
        and manifest.get("schema") ==
            "sentientos.ordinary_chat_prior_probe_exposure_source_manifest:v1"
        and manifest.get("task_family_id") == TASK_FAMILY_ID
        and isinstance(manifest.get("repository_revision"), str)
        and re.fullmatch(r"[0-9a-f]{40}", manifest["repository_revision"]) is not None
        and manifest.get("artifact_root") == "artifacts/experiments"
        and isinstance(manifest.get("collector_script_sha256"), str)
        and _HEX_DIGEST.fullmatch(manifest["collector_script_sha256"]) is not None
        and manifest.get("unscoped_literal_artifact_count") == 0
        and type(manifest.get("tracked_json_artifact_count")) is int
        and manifest["tracked_json_artifact_count"] >= 0
        and type(manifest.get("family_literal_artifact_count")) is int
        and manifest["family_literal_artifact_count"] == len(manifest_artifacts)
        and manifest["tracked_json_artifact_count"]
            >= manifest["family_literal_artifact_count"]
        and type(manifest.get("recognized_probe_input_value_count_with_repeats")) is int
        and manifest["recognized_probe_input_value_count_with_repeats"] >= 0
        and manifest["recognized_probe_input_value_count_with_repeats"] >= len(values)
        and valid_artifacts
        and manifest.get("unique_prior_probe_input_count") == len(values)
        and manifest.get("unique_prior_probe_inputs_digest")
            == _canonical_digest(values)
        and isinstance(manifest_digest, str)
        and _HEX_DIGEST.fullmatch(manifest_digest) is not None
        and manifest_digest == _canonical_digest(manifest))
    expected_status = ("not_supplied" if status == "not_supplied" else
        "caller_supplied_without_source_manifest" if not valid_manifest else
        "caller_supplied_with_source_manifest_not_independently_authenticated")
    if (status != expected_status
            or (status == "not_supplied"
                and (values or manifest_digest is not None or manifest is not None))
            or (status == "caller_supplied_without_source_manifest"
                and (manifest_digest is not None or manifest is not None))):
        raise ValueError("prior exposure inventory status is invalid")
    if require_supplied and status != (
            "caller_supplied_with_source_manifest_not_independently_authenticated"):
        raise ValueError("reviewable prior exposure inventory is required before inference")
    exposed = set(values)
    for task in plan.get("tasks", []):
        for session_probes in task.get("probe_inputs", {}).values():
            for probes in session_probes.values():
                if exposed.intersection(probes):
                    raise ValueError("held-out probes overlap a prior exposure")
    return values


def _fixed_rule(multiplier: int, offset: int) -> str:
    return f"output = {multiplier:+04d} * input {offset:+05d}"


def _score_bound_evidence_digest(record_binding: dict[str, Any] | None,
        task_family_id: str, examples: list[dict[str, Any]]) -> str:
    if record_binding is None:
        # Synthetic-only fixture shape. Real owner projections include source provenance.
        return _canonical_digest(examples)
    projection = {"record_id": record_binding["record_id"],
        "source_run_id": record_binding["source_run_id"],
        "source_score_digest": record_binding["source_score_digest"],
        "task_family_id": task_family_id, "examples": examples}
    return _canonical_digest([projection])


def _validate_source_supports(source_supports: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not isinstance(source_supports, list) or len(source_supports) != 3:
        raise ValueError("exactly three independently sourced support records are required")
    normalized = []
    record_ids: set[str] = set()
    run_ids: set[str] = set()
    cycle_ids: set[str] = set()
    source_model_content_digests: set[str] = set()
    required_digests = (
        "record_digest", "receipt_digest", "source_run_digest", "source_score_digest",
        "source_cycle_preregistration_digest", "source_cycle_terminal_digest",
        "source_history_manifest_digest", "source_model_content_sha256",
        "source_manifest_sha256", "source_legacy_model_content_sha256",
        "model_artifact_identity_bridge_audit_sha256",
        "source_semantic_artifact_identity",
        "source_configuration_digest")
    for support in source_supports:
        if not isinstance(support, dict):
            raise ValueError("source support record must be an object")
        record_id = support.get("record_id")
        run_id = support.get("source_run_id")
        cycle_id = support.get("source_cycle_id")
        source_model_identity_digest = support.get(
            "source_active_model_identity_digest")
        examples = support.get("examples")
        if (not isinstance(record_id, str) or not record_id or record_id in record_ids
                or not isinstance(run_id, str) or not run_id or run_id in run_ids
                or not isinstance(cycle_id, str) or not cycle_id
                or cycle_id in cycle_ids
                or support.get("task_family_id") not in FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS
                or FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS.get(
                    support.get("task_family_id")) != TASK_MAPPING
                or not isinstance(source_model_identity_digest, str)
                or _HEX_DIGEST.fullmatch(source_model_identity_digest) is None
                or support.get("source_model_content_sha256")
                    != "sha256:" + MODEL_CONTENT_SHA256
                or support.get("source_manifest_sha256")
                    != "sha256:" + MODEL_MANIFEST_SHA256
                or support.get("source_semantic_artifact_identity")
                    != "sha256:" + MODEL_MANIFEST_SHA256
                or support.get("source_legacy_model_content_sha256")
                    != "sha256:" + MODEL_MANIFEST_SHA256
                or support.get("source_legacy_artifact_size_bytes")
                    != LEGACY_MANIFEST_SIZE_BYTES
                or support.get("source_model_artifact_size_bytes")
                    != MODEL_ARTIFACT_SIZE_BYTES
                or support.get("model_artifact_identity_bridge_audit_sha256")
                    != "sha256:" + MODEL_ARTIFACT_BRIDGE_AUDIT_SHA256
                or support.get("source_model_identity_normalization")
                    != LEGACY_IDENTITY_NORMALIZATION
                or any(not isinstance(support.get(name), str)
                    or _HEX_DIGEST.fullmatch(support[name]) is None
                    for name in required_digests)
                or not isinstance(examples, list) or len(examples) < 3):
            raise ValueError("source record identity, digest, family, or support rows are invalid")
        if support.get("source_fact_id") is not None and (
                not isinstance(support["source_fact_id"], str)
                or not support["source_fact_id"]):
            raise ValueError("source fact identity is invalid")
        correct_examples = []
        source_family = support["task_family_id"]
        source_acquisition_range = FIXED_OBJECTIVE_TASK_FAMILY_PROBE_RANGES[
            source_family][0]
        source_inputs: set[int] = set()
        for row in examples:
            if (not isinstance(row, dict) or set(row) != {
                        "probe_input", "observed_answer", "evaluator_correct", "abstained"}
                    or type(row.get("probe_input")) is not int
                    or not source_acquisition_range[0] <= row["probe_input"]
                        <= source_acquisition_range[1]
                    or type(row.get("abstained")) is not bool
                    or (row["abstained"] is True
                        and (row.get("observed_answer") is not None
                            or row.get("evaluator_correct") is not None))
                    or (row["abstained"] is False
                        and (type(row.get("observed_answer")) is not int
                            or type(row.get("evaluator_correct")) is not bool))
                    or row["probe_input"] in source_inputs):
                raise ValueError("source examples have invalid scored outcome rows")
            source_inputs.add(row["probe_input"])
            if row["evaluator_correct"] is True and row["abstained"] is False:
                correct_examples.append(row)
        if len(correct_examples) < 3:
            raise ValueError("source record needs three distinct correct scored rows")
        candidate = derive_ordinary_chat_integer_affine_hypothesis_from_correct_rows(
            source_family, examples)
        sham = derive_ordinary_chat_integer_affine_negative_control(
            source_family, correct_examples)
        if candidate != {"multiplier": TASK_MAPPING[0], "offset": TASK_MAPPING[1],
                "support_input_range": [min(row["probe_input"] for row in correct_examples),
                    max(row["probe_input"] for row in correct_examples)]} or sham is None:
            raise ValueError("source examples do not support the registered v8 relation")
        record_ids.add(record_id)
        run_ids.add(run_id)
        cycle_ids.add(cycle_id)
        source_model_content_digests.add(support["source_model_content_sha256"])
        normalized.append({
            **{name: support[name] for name in (
                "record_id", "record_digest", "receipt_digest", "source_run_id",
                "source_run_digest", "source_score_digest", "task_family_id",
                "source_cycle_id", "source_cycle_preregistration_digest",
                "source_cycle_terminal_digest", "source_history_manifest_digest",
                "source_active_model_identity_digest", "source_model_content_sha256",
                "source_manifest_sha256", "source_semantic_artifact_identity",
                "source_legacy_model_content_sha256", "source_configuration_digest",
                "source_legacy_artifact_size_bytes", "source_model_artifact_size_bytes",
                "source_model_identity_normalization",
                "model_artifact_identity_bridge_audit_sha256")},
            **({"source_fact_id": support["source_fact_id"]}
                if support.get("source_fact_id") is not None else {}),
            "examples": [dict(row) for row in examples],
            "candidate_hypothesis": candidate,
            "sham_hypothesis": sham,
        })
    if len(source_model_content_digests) != 1:
        raise ValueError("source records must share one model content digest")
    return normalized


def build_plan(seed: int, *, source_supports: list[dict[str, Any]] | None = None,
        prior_exposure_inputs: list[int] | tuple[int, ...] | None = None,
        prior_exposure_source_manifest: dict[str, Any] | None = None
        ) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return a draft plan, excluding known prior exposures from held-out probes."""
    if type(seed) is not int or not 0 <= seed < 2**128:
        raise ValueError("seed must be an unsigned 128-bit integer")
    rng = random.Random(seed)
    if (prior_exposure_inputs is not None
            and (not isinstance(prior_exposure_inputs, (list, tuple))
                or any(type(value) is not int or value < 0 or value > 1_000_000
                    for value in prior_exposure_inputs)
                or len(set(prior_exposure_inputs)) != len(prior_exposure_inputs))):
        raise ValueError("prior exposure input inventory is invalid")
    prior_exposures = sorted(prior_exposure_inputs or ())
    if prior_exposure_source_manifest is not None and (
            prior_exposure_inputs is None
            or not isinstance(prior_exposure_source_manifest, dict)):
        raise ValueError("prior exposure source manifest is invalid")
    prior_exposure_source_manifest_digest = (
        _canonical_digest(prior_exposure_source_manifest)
        if prior_exposure_source_manifest is not None else None)
    prior_exposure_set = set(prior_exposures)
    normalized_source_claims = (_validate_source_supports(source_supports)
        if source_supports is not None else None)

    task_rows: list[dict[str, Any]] = []
    private_tasks: list[dict[str, Any]] = []
    used_support_inputs: set[int] = set()
    used_probe_inputs: set[int] = set()
    multiplier, offset = TASK_MAPPING
    for index in range(1, 4):
        task_id = f"task-{index:02d}"
        task_family_id = TASK_FAMILY_ID
        if normalized_source_claims is None:
            available_support = [value for value in range(
                SUPPORT_INPUT_RANGE[0], SUPPORT_INPUT_RANGE[1] + 1)
                if value not in used_support_inputs and value not in used_probe_inputs]
            support_inputs = tuple(sorted(rng.sample(available_support, 3)))
            used_support_inputs.update(support_inputs)
            support_examples = [{
                "probe_input": value,
                "observed_answer": multiplier * value + offset,
                "evaluator_correct": True,
                "abstained": False,
            } for value in support_inputs]
            candidate = derive_ordinary_chat_integer_affine_hypothesis(
                task_family_id, support_examples)
            sham_hypothesis = derive_ordinary_chat_integer_affine_negative_control(
                task_family_id, support_examples)
            source_binding = None
        else:
            source = normalized_source_claims[index - 1]
            support_examples = source["examples"]
            support_inputs = tuple(row["probe_input"] for row in support_examples)
            candidate = source["candidate_hypothesis"]
            sham_hypothesis = source["sham_hypothesis"]
            source_binding = {name: source[name] for name in (
                "record_id", "record_digest", "receipt_digest", "source_run_id",
                "source_run_digest", "source_score_digest", "task_family_id",
                "source_cycle_id", "source_cycle_preregistration_digest",
                "source_cycle_terminal_digest", "source_history_manifest_digest",
                "source_active_model_identity_digest", "source_model_content_sha256",
                "source_manifest_sha256", "source_semantic_artifact_identity",
                "source_legacy_model_content_sha256", "source_configuration_digest",
                "source_legacy_artifact_size_bytes", "source_model_artifact_size_bytes",
                "source_model_identity_normalization",
                "model_artifact_identity_bridge_audit_sha256")}
            if "source_fact_id" in source:
                source_binding["source_fact_id"] = source["source_fact_id"]
        derived = _fixed_rule(candidate["multiplier"], candidate["offset"])
        sham = _fixed_rule(sham_hypothesis["multiplier"], sham_hypothesis["offset"])
        sham_mapping = (sham_hypothesis["multiplier"], sham_hypothesis["offset"])
        if len(derived) != len(sham) or sham_mapping == (multiplier, offset):
            raise AssertionError("candidate and sham rule construction diverged")
        support_range = [min(support_inputs), max(support_inputs)]
        evidence_digest = _score_bound_evidence_digest(
            source_binding,
            source_binding["task_family_id"] if source_binding else task_family_id,
            support_examples)

        probe_sets: dict[str, dict[str, list[int]]] = {}
        reserved = set(support_inputs) | used_probe_inputs | prior_exposure_set
        expected: dict[str, dict[str, list[int]]] = {}
        for session in SESSIONS:
            probe_sets[session], expected[session] = {}, {}
            for tier, (minimum, maximum) in TIERS.items():
                candidates = [value for value in range(minimum, maximum + 1)
                    if value not in reserved]
                probes = sorted(rng.sample(candidates, 3))
                reserved.update(probes)
                used_probe_inputs.update(probes)
                outputs = [multiplier * value + offset for value in probes]
                probe_sets[session][tier] = probes
                expected[session][tier] = outputs

        answer_commitments = {
            session: {
                tier: _canonical_digest({"task_id": task_id,
                    "session": session, "tier": tier,
                    "probe_inputs": probe_sets[session][tier],
                    "expected_outputs": expected[session][tier]})
                for tier in TIERS}
            for session in SESSIONS}
        task_rows.append({
            "task_id": task_id,
            "task_family_id": task_family_id,
            "task_instance_commitment": _canonical_digest({
                "task_id": task_id, "task_family_id": task_family_id,
                "support_examples": support_examples,
                "support_record_binding": source_binding}),
            "support_examples": support_examples,
            "support_record_binding": source_binding,
            "score_bound_evidence_digest": evidence_digest,
            "candidate_rule": derived,
            "sham_rule": sham,
            "candidate_hypothesis": candidate,
            "sham_hypothesis": sham_hypothesis,
            "probe_inputs": probe_sets,
            "answer_key_commitments": answer_commitments,
            "same_history_record_across_sessions": True,
            "history_must_be_retrieved_for": ["raw_history", "derived_rule", "sham_rule"],
            "history_must_be_absent_for": ["empty_history"],
        })
        private_tasks.append({"task_id": task_id,
            "task_family_id": task_family_id,
            "mapping": {"multiplier": multiplier, "offset": offset},
            "expected_outputs": expected})

    trial_order = []
    blocks = [(task["task_id"], session) for session in SESSIONS
        for task in task_rows]
    arm_orders = _balanced_arm_orders(len(blocks), rng)
    for (task_id, session), arms in zip(blocks, arm_orders):
        trial_order.extend({"task_id": task_id, "session": session,
            "arm": arm} for arm in arms)
    private_key = {
        "schema": "sentientos.ordinary_chat_independent_transfer_scoring_key:v1",
        "seed": seed,
        "tasks": private_tasks,
    }
    plan = {
        "schema": "sentientos.ordinary_chat_independent_transfer_plan_draft:v2",
        "status": "cpu_design_only_not_frozen",
        "support_evidence_status": ("synthetic_fixture_only_not_score_bound"
            if normalized_source_claims is None else "source_claims_supplied_not_authenticated"),
        "inference_performed": False,
        "learning_established": False,
        "task_count": len(task_rows),
        "task_family_id": TASK_FAMILY_ID,
        "task_instances_share_registered_mapping": True,
        "sessions": list(SESSIONS),
        "arms": list(ARMS),
        "tiers": list(TIERS),
        "probe_count_per_call": 9,
        "prior_exposure_inputs": prior_exposures,
        "prior_exposure_inputs_digest": _canonical_digest(prior_exposures),
        "prior_exposure_source_manifest": prior_exposure_source_manifest,
        "prior_exposure_source_manifest_digest": (
            prior_exposure_source_manifest_digest),
        "prior_exposure_inventory_status": (
            "not_supplied" if prior_exposure_inputs is None else
            "caller_supplied_without_source_manifest"
            if prior_exposure_source_manifest_digest is None else
            "caller_supplied_with_source_manifest_not_independently_authenticated"),
        "output_constraint": OUTPUT_CONSTRAINT,
        "output_constraint_sha256": hashlib.sha256(
            OUTPUT_CONSTRAINT.encode("utf-8")).hexdigest(),
        "call_count": len(trial_order),
        "trial_order_seed_commitment": _canonical_digest({"seed": seed}),
        "private_scoring_key_digest": _canonical_digest(private_key),
        "tasks": task_rows,
        "trial_order": trial_order,
        "outcome_categories": ["correct", "wrong", "abstained", "invalid_output"],
    }
    validate_prior_exposure_inventory(plan, require_supplied=False)
    return plan, private_key


def build_precommitted_source_plan(seed: int, *,
        source_supports: list[dict[str, Any]],
        source_archive_path: "Path", source_precommit_path: "Path",
        repository_root: "Path",
        prior_exposure_inputs: list[int] | tuple[int, ...] | None = None,
        prior_exposure_source_manifest: dict[str, Any] | None = None
        ) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Verify and preserve implementation bytes before generating any targets.

    Source-bound production plans must use this coordinator. ``build_plan``
    remains available for synthetic fixtures and non-frozen design drafts.
    """
    from pathlib import Path

    from work.ordinary_chat_transfer_source_precommit import (
        create_source_precommit,
    )

    if not isinstance(source_supports, list) or not source_supports:
        raise ValueError("precommitted_source_plan_requires_source_supports")
    normalized_supports = _validate_source_supports(source_supports)
    if type(seed) is not int or not 0 <= seed < 2**128:
        raise ValueError("seed must be an unsigned 128-bit integer")
    if (prior_exposure_inputs is not None
            and (not isinstance(prior_exposure_inputs, (list, tuple))
                or any(type(value) is not int or value < 0 or value > 1_000_000
                    for value in prior_exposure_inputs)
                or len(set(prior_exposure_inputs)) != len(prior_exposure_inputs))):
        raise ValueError("prior exposure input inventory is invalid")
    if (prior_exposure_source_manifest is not None
            and (prior_exposure_inputs is None
                or not isinstance(prior_exposure_source_manifest, dict))):
        raise ValueError("prior exposure source manifest is invalid")
    normalized_exposures = sorted(prior_exposure_inputs or ())
    exposure_digest = _canonical_digest(normalized_exposures)
    exposure_manifest_digest = (
        _canonical_digest(prior_exposure_source_manifest)
        if prior_exposure_source_manifest is not None else None)
    exposure_validation_plan = {
        "prior_exposure_inputs": normalized_exposures,
        "prior_exposure_inputs_digest": exposure_digest,
        "prior_exposure_source_manifest": prior_exposure_source_manifest,
        "prior_exposure_source_manifest_digest": exposure_manifest_digest,
        "prior_exposure_inventory_status": (
            "not_supplied" if prior_exposure_inputs is None else
            "caller_supplied_without_source_manifest"
            if exposure_manifest_digest is None else
            "caller_supplied_with_source_manifest_not_independently_authenticated"),
        "tasks": [],
    }
    validate_prior_exposure_inventory(
        exposure_validation_plan, require_supplied=True)
    content_digests = {row.get("source_model_content_sha256")
        for row in normalized_supports}
    if len(content_digests) != 1:
        raise ValueError("precommitted_source_plan_model_identity_mismatch")
    support_digest = _canonical_digest(normalized_supports)
    precommit = create_source_precommit(
        repository_root=Path(repository_root),
        archive_path=Path(source_archive_path),
        receipt_path=Path(source_precommit_path), seed=seed,
        source_support_digest=support_digest,
        prior_exposure_inputs_digest=exposure_digest,
        source_model_content_sha256=next(iter(content_digests)))

    # This is intentionally the first target/key generation call in the path.
    plan, private_key = build_plan(seed,
        source_supports=source_supports,
        prior_exposure_inputs=prior_exposure_inputs,
        prior_exposure_source_manifest=prior_exposure_source_manifest)
    private_key = dict(private_key)
    private_key["schema"] = (
        "sentientos.ordinary_chat_independent_transfer_scoring_key:v2")
    private_key["source_precommit_digest"] = precommit["receipt_digest"]
    plan = dict(plan)
    plan["schema"] = (
        "sentientos.ordinary_chat_independent_transfer_plan_draft:v3")
    plan["source_precommit"] = precommit
    plan["source_precommit_verified_before_target_generation"] = True
    plan["private_scoring_key_digest"] = _canonical_digest(private_key)
    return plan, private_key, precommit
