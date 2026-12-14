from __future__ import annotations

import json
import copy
import os
import random
from pathlib import Path
import sys
import pytest

from work import build_ordinary_chat_independent_transfer_plan as plan_builder
from work.build_ordinary_chat_independent_transfer_plan import (
    ARMS, SESSIONS, TIERS, _balanced_arm_orders, _canonical_digest, build_plan,
    validate_prior_exposure_inventory,
)
from work.score_ordinary_chat_independent_transfer import score_run
from work.bind_ordinary_chat_independent_transfer_preflight import bind_preflight
from work import collect_ordinary_chat_transfer_support_claims as claim_collector
from work import capture_ordinary_chat_independent_transfer_preflight as prompt_capture
from work.run_ordinary_chat_independent_transfer import validate_frozen_artifacts
from work.ordinary_chat_transfer_source_precommit import (
    verify_plan_source_precommit,
)
from sentientos.cognition_retrieval import (
    derive_ordinary_chat_integer_affine_hypothesis,
    derive_ordinary_chat_integer_affine_negative_control,
)
from sentientos.local_model_authority import digest_payload
from work.ordinary_chat_transfer_model_identity import (
    LEGACY_IDENTITY_NORMALIZATION, MODEL_ARTIFACT_BRIDGE_AUDIT_SHA256,
    LEGACY_MANIFEST_SIZE_BYTES, MODEL_ARTIFACT_SIZE_BYTES,
    MODEL_CONTENT_SHA256, MODEL_MANIFEST_SHA256,
)


def test_independent_transfer_plan_is_deterministic_and_keeps_probe_sets_disjoint():
    plan, key = build_plan(20261130)
    repeated_plan, repeated_key = build_plan(20261130)
    assert plan == repeated_plan
    assert key == repeated_key
    assert plan["status"] == "cpu_design_only_not_frozen"
    assert plan["support_evidence_status"] == (
        "synthetic_fixture_only_not_score_bound")
    assert plan["inference_performed"] is False
    assert plan["learning_established"] is False
    assert plan["task_count"] == 3
    assert plan["call_count"] == 3 * len(SESSIONS) * len(ARMS) == 24
    assert len(plan["trial_order"]) == plan["call_count"]
    assert len({(row["task_id"], row["session"], row["arm"])
        for row in plan["trial_order"]}) == plan["call_count"]
    immediate_count = plan["task_count"] * len(ARMS)
    assert {row["session"] for row in plan["trial_order"][:immediate_count]} == {
        "immediate"}
    assert {row["session"] for row in plan["trial_order"][immediate_count:]} == {
        "later"}
    position_counts = {arm: [0] * len(ARMS) for arm in ARMS}
    for session in SESSIONS:
        for task in plan["tasks"]:
            block = [row["arm"] for row in plan["trial_order"]
                if row["task_id"] == task["task_id"]
                and row["session"] == session]
            assert len(block) == len(ARMS)
            assert set(block) == set(ARMS)
            for position, arm in enumerate(block):
                position_counts[arm][position] += 1
    assert all(count in {1, 2} for counts in position_counts.values()
        for count in counts)
    assert _balanced_arm_orders(6, random.Random(173)) == _balanced_arm_orders(
        6, random.Random(173))

    assert plan["private_scoring_key_digest"] == _canonical_digest(key)
    task_ids = {row["task_id"] for row in plan["tasks"]}
    assert task_ids == {row["task_id"] for row in key["tasks"]}
    mappings = {row["task_id"]: row["mapping"] for row in key["tasks"]}
    assert {(row["multiplier"], row["offset"])
        for row in mappings.values()} == {(2, 1)}
    assert {row["task_family_id"] for row in plan["tasks"]} == {
        "rootless_integer_affine_transfer_novel_range_v8"}
    assert len({row["task_instance_commitment"] for row in plan["tasks"]}) == 3

    seen_support: set[int] = set()
    seen_probes: set[int] = set()
    for task in plan["tasks"]:
        support_inputs = {row["probe_input"] for row in task["support_examples"]}
        assert len(support_inputs) == len(task["support_examples"]) == 3
        assert not seen_support.intersection(support_inputs)
        assert min(support_inputs) >= 1001 and max(support_inputs) <= 10000
        seen_support.update(support_inputs)
        mapping = mappings[task["task_id"]]
        assert task["candidate_rule"] == (
            f"output = {mapping['multiplier']:+04d} * input {mapping['offset']:+05d}")
        assert len(task["candidate_rule"]) == len(task["sham_rule"])
        assert task["candidate_rule"] != task["sham_rule"]
        assert task["candidate_hypothesis"] == derive_ordinary_chat_integer_affine_hypothesis(
            task["task_family_id"], task["support_examples"])
        assert task["sham_hypothesis"] == derive_ordinary_chat_integer_affine_negative_control(
            task["task_family_id"], task["support_examples"])
        assert all(row["observed_answer"] == mapping["multiplier"] * row["probe_input"]
            + mapping["offset"] for row in task["support_examples"])

        all_task_inputs = set(support_inputs)
        private_task = next(row for row in key["tasks"]
            if row["task_id"] == task["task_id"])
        for session in SESSIONS:
            for tier in TIERS:
                probes = task["probe_inputs"][session][tier]
                expected = private_task["expected_outputs"][session][tier]
                assert len(probes) == len(expected) == 3
                assert not all_task_inputs.intersection(probes)
                assert not seen_probes.intersection(probes)
                assert not seen_support.intersection(probes)
                seen_probes.update(probes)
                all_task_inputs.update(probes)
                assert expected == [mapping["multiplier"] * value
                    + mapping["offset"] for value in probes]
                assert task["answer_key_commitments"][session][tier] == (
                    _canonical_digest({"task_id": task["task_id"],
                        "session": session, "tier": tier,
                        "probe_inputs": probes, "expected_outputs": expected}))


def test_independent_transfer_plan_rejects_invalid_seeds():
    for seed in (-1, 2**128, True, 1.25):
        try:
            build_plan(seed)  # type: ignore[arg-type]
        except ValueError:
            continue
        raise AssertionError(f"invalid seed accepted: {seed!r}")
    with pytest.raises(ValueError, match="reviewable prior exposure inventory"):
        validate_prior_exposure_inventory(build_plan(20261130)[0],
            require_supplied=True)


def test_prior_exposure_inventory_excludes_published_probes_from_heldout_plan():
    exposed = [200_000, 10_001, 50_000]
    plan, _ = build_plan(20261130, prior_exposure_inputs=exposed)
    assert plan["prior_exposure_inputs"] == sorted(exposed)
    assert plan["prior_exposure_inventory_status"] == (
        "caller_supplied_without_source_manifest")
    assert validate_prior_exposure_inventory(plan, require_supplied=False) == sorted(exposed)
    planned = {probe for task in plan["tasks"]
        for session in task["probe_inputs"].values()
        for tier in session.values() for probe in tier}
    assert not planned.intersection(exposed)

    tampered = copy.deepcopy(plan)
    tampered["tasks"][0]["probe_inputs"]["immediate"]["near"][0] = 10_001
    with pytest.raises(ValueError, match="overlap a prior exposure"):
        validate_prior_exposure_inventory(tampered, require_supplied=False)


def _source_supports():
    rows = []
    for index in range(3):
        examples = [{
            "probe_input": 1001 + index * 3 + offset,
            "observed_answer": 2 * (1001 + index * 3 + offset) + 1,
            "evaluator_correct": True,
            "abstained": False,
        } for offset in range(3)]
        rows.append({
            "record_id": f"record-source-{index}",
            "record_digest": _canonical_digest({"record": index}),
            "receipt_digest": _canonical_digest({"receipt": index}),
            "source_run_id": f"run-source-{index}",
            "source_run_digest": _canonical_digest({"run": index}),
            "source_score_digest": _canonical_digest({"score": index}),
            "source_cycle_id": f"cycle-source-{index}",
            "source_cycle_preregistration_digest": _canonical_digest({"prereg": index}),
            "source_cycle_terminal_digest": _canonical_digest({"terminal": index}),
            "source_history_manifest_digest": _canonical_digest({"history": index}),
            "source_active_model_identity_digest": _canonical_digest(
                {"identity": index}),
            "source_model_content_sha256": "sha256:" + MODEL_CONTENT_SHA256,
            "source_manifest_sha256": "sha256:" + MODEL_MANIFEST_SHA256,
            "source_semantic_artifact_identity": "sha256:" + MODEL_MANIFEST_SHA256,
            "source_legacy_model_content_sha256": "sha256:" + MODEL_MANIFEST_SHA256,
            "source_configuration_digest": format(index + 1, "064x"),
            "source_legacy_artifact_size_bytes": LEGACY_MANIFEST_SIZE_BYTES,
            "source_model_artifact_size_bytes": MODEL_ARTIFACT_SIZE_BYTES,
            "source_model_identity_normalization": LEGACY_IDENTITY_NORMALIZATION,
            "model_artifact_identity_bridge_audit_sha256":
                "sha256:" + MODEL_ARTIFACT_BRIDGE_AUDIT_SHA256,
            "source_fact_id": f"fact-source-{index}",
            "task_family_id": "rootless_integer_affine_transfer_novel_range_v8",
            "examples": examples,
        })
    return rows


def _prior_exposure_manifest(exposed_inputs):
    return {
        "schema": "sentientos.ordinary_chat_prior_probe_exposure_source_manifest:v1",
        "task_family_id": "rootless_integer_affine_transfer_novel_range_v8",
        "repository_revision": "a" * 40,
        "artifact_root": "artifacts/experiments",
        "collector_script_sha256": "sha256:" + "b" * 64,
        "tracked_json_artifact_count": 1,
        "family_literal_artifact_count": 1,
        "unscoped_literal_artifact_count": 0,
        "recognized_probe_input_value_count_with_repeats": len(exposed_inputs),
        "unique_prior_probe_input_count": len(exposed_inputs),
        "unique_prior_probe_inputs_digest": _canonical_digest(sorted(exposed_inputs)),
        "source_artifacts": [{
            "artifact": "artifacts/experiments/fixture.json",
            "artifact_sha256": "sha256:" + "c" * 64,
            "scoped_object_count": 1,
            "distinct_probe_input_count": len(exposed_inputs),
            "probe_input_values_digest": _canonical_digest(sorted(exposed_inputs)),
        }],
    }


def test_source_bound_plan_accepts_three_disjoint_claims_but_does_not_authenticate_them():
    supports = _source_supports()
    supports[0]["examples"].append({
        "probe_input": 1010, "observed_answer": 2021,
        "evaluator_correct": True, "abstained": False,
    })
    plan, key = build_plan(20261130, source_supports=supports)
    assert plan["support_evidence_status"] == (
        "source_claims_supplied_not_authenticated")
    assert [row["support_record_binding"]["record_id"] for row in plan["tasks"]] == [
        "record-source-0", "record-source-1", "record-source-2"]
    assert len(plan["tasks"][0]["support_examples"]) == 4
    assert all(row["mapping"] == {"multiplier": 2, "offset": 1}
        for row in key["tasks"])
    assert bind_preflight(plan, _prompt_captures(plan))[
        "support_evidence_eligibility"] == "source_claims_bound_but_not_authenticated"
    outputs = {row["task_id"]: row["expected_outputs"] for row in key["tasks"]}
    trial_rows = []
    for trial in plan["trial_order"]:
        answers = ([answer for tier in TIERS for answer in outputs[trial["task_id"]][
            trial["session"]][tier]] if trial["arm"] == "derived_rule"
            else [None] * plan["probe_count_per_call"])
        trial_rows.append({**trial, "raw_output": json.dumps({"answers": answers},
            separators=(",", ":"))})
    run = {"schema": "sentientos.ordinary_chat_independent_transfer_run_fixture:v1",
        "plan_digest": _canonical_digest(plan), "trials": trial_rows}
    scored = score_run(plan, key, run)
    assert scored["completed_call_count"] == 24
    assert scored["outcome_counts"]["correct"] == 54
    assert scored["outcome_counts"]["abstained"] == 162
    assert scored["replication_assessment"][
        "two_of_three_tasks_in_both_sessions_criterion_met"] is True
    execution_trials = [{**trial, "receipt_id": f"receipt-{index}",
        "receipt_digest": f"{index + 1:064x}",
        "receipt_output_digest": digest_payload({"output": trial["raw_output"]})}
        for index, trial in enumerate(trial_rows)]
    receipt_bindings = [{"receipt_id": trial["receipt_id"],
        "receipt_digest": trial["receipt_digest"],
        "receipt_output_digest": trial["receipt_output_digest"]}
        for trial in execution_trials]
    execution_run = {**run,
        "schema": "sentientos.ordinary_chat_independent_transfer_run:v1",
        "inference_performed": True,
        "owner_preflight_digest": "f" * 64,
        "invocation_receipt_validation_digest": _canonical_digest(receipt_bindings),
        "trials": execution_trials}
    execution_score = score_run(plan, key, execution_run)
    assert execution_score["execution_evidence_posture"] == (
        "trial_receipt_and_output_digests_bound_to_validation_digest_but_receipts_not_authenticated_by_scorer")
    detached_receipt = {**execution_run,
        "invocation_receipt_validation_digest": "e" * 64}
    with pytest.raises(ValueError, match="does not bind scored trial receipts and outputs"):
        score_run(plan, key, detached_receipt)
    reused_receipt_trials = [dict(trial) for trial in execution_trials]
    reused_receipt_trials[1]["receipt_id"] = reused_receipt_trials[0]["receipt_id"]
    reused_bindings = [{"receipt_id": trial["receipt_id"],
        "receipt_digest": trial["receipt_digest"],
        "receipt_output_digest": trial["receipt_output_digest"]}
        for trial in reused_receipt_trials]
    reused_receipt = {**execution_run,
        "trials": reused_receipt_trials,
        "invocation_receipt_validation_digest": _canonical_digest(reused_bindings)}
    with pytest.raises(ValueError, match="reuses a trial receipt ID"):
        score_run(plan, key, reused_receipt)
    modified_scored_output = [dict(trial) for trial in execution_trials]
    modified_scored_output[0]["raw_output"] += " "
    modified_receipt_bindings = [{"receipt_id": trial["receipt_id"],
        "receipt_digest": trial["receipt_digest"],
        "receipt_output_digest": trial["receipt_output_digest"]}
        for trial in modified_scored_output]
    modified_output_run = {**execution_run,
        "trials": modified_scored_output,
        "invocation_receipt_validation_digest": _canonical_digest(
            modified_receipt_bindings)}
    with pytest.raises(ValueError, match="trial receipt bindings are invalid"):
        score_run(plan, key, modified_output_run)
    missing_trial_receipt = {**execution_run,
        "trials": [{**execution_trials[0], "receipt_digest": "invalid"},
            *execution_trials[1:]]}
    with pytest.raises(ValueError, match="trial receipt bindings are invalid"):
        score_run(plan, key, missing_trial_receipt)
    malformed_execution_run = {**execution_run,
        "invocation_receipt_validation_digest": "missing"}
    with pytest.raises(ValueError, match="preflight and receipt-validation bindings"):
        score_run(plan, key, malformed_execution_run)

    malformed = _source_supports()
    malformed[1]["source_run_id"] = malformed[0]["source_run_id"]
    with pytest.raises(ValueError, match="source record identity"):
        build_plan(20261130, source_supports=malformed)


@pytest.mark.skipif(os.name != "posix", reason="private nofollow custody is POSIX-only")
@pytest.mark.no_legacy_skip
def test_source_precommit_is_persisted_and_verified_before_target_generation(
        tmp_path, monkeypatch):
    supports = _source_supports()
    exposure_inputs = [10_001, 50_000, 200_000]
    custody = tmp_path / "custody"
    custody.mkdir(mode=0o700)
    custody.chmod(0o700)
    archive_path = custody / "implementation.zip"
    receipt_path = custody / "source-precommit.json"
    repository_root = Path(__file__).resolve().parents[1]
    with pytest.raises(ValueError, match="reviewable prior exposure inventory"):
        plan_builder.build_precommitted_source_plan(
            20261130, source_supports=supports,
            source_archive_path=archive_path,
            source_precommit_path=receipt_path,
            repository_root=repository_root,
            prior_exposure_inputs=exposure_inputs)
    assert not archive_path.exists()
    assert not receipt_path.exists()
    exposure_manifest = _prior_exposure_manifest(exposure_inputs)
    original_build_plan = plan_builder.build_plan
    call_order = []

    def observe_target_generation(seed, **kwargs):
        assert receipt_path.is_file()
        assert archive_path.is_file()
        call_order.append("targets_and_key")
        return original_build_plan(seed, **kwargs)

    monkeypatch.setattr(plan_builder, "build_plan", observe_target_generation)
    plan, key, precommit = plan_builder.build_precommitted_source_plan(
        20261130, source_supports=supports,
        source_archive_path=archive_path,
        source_precommit_path=receipt_path,
        repository_root=repository_root,
        prior_exposure_inputs=exposure_inputs,
        prior_exposure_source_manifest=exposure_manifest)

    assert call_order == ["targets_and_key"]
    assert plan["schema"] == (
        "sentientos.ordinary_chat_independent_transfer_plan_draft:v3")
    assert key["schema"] == (
        "sentientos.ordinary_chat_independent_transfer_scoring_key:v2")
    assert key["source_precommit_digest"] == precommit["receipt_digest"]
    assert plan["private_scoring_key_digest"] == _canonical_digest(key)
    assert verify_plan_source_precommit(plan=plan,
        repository_root=repository_root)["precommit_digest"] == (
            precommit["receipt_digest"])
    legacy_plan = dict(plan)
    legacy_plan["schema"] = (
        "sentientos.ordinary_chat_independent_transfer_plan_draft:v2")
    legacy_plan.pop("source_precommit")
    legacy_plan.pop("source_precommit_verified_before_target_generation")
    legacy_bytes = json.dumps(legacy_plan, sort_keys=True).encode("utf-8")
    empty_preflight = b"{}"
    with pytest.raises(ValueError, match="pretarget source precommit"):
        validate_frozen_artifacts(legacy_plan, {}, legacy_bytes, empty_preflight,
            expected_plan_sha256=__import__("hashlib").sha256(legacy_bytes).hexdigest(),
            expected_preflight_sha256=__import__("hashlib").sha256(empty_preflight).hexdigest(),
            repository_root=repository_root)

    private_tasks = {row["task_id"]: row for row in key["tasks"]}
    trials = []
    for identity in plan["trial_order"]:
        task = private_tasks[identity["task_id"]]
        answers = [value for tier in TIERS for value in task[
            "expected_outputs"][identity["session"]][tier]]
        trials.append({**identity, "raw_output": json.dumps(
            {"answers": answers}, separators=(",", ":"))})
    score = score_run(plan, key, {
        "schema": "sentientos.ordinary_chat_independent_transfer_run_fixture:v1",
        "plan_digest": _canonical_digest(plan),
        "source_precommit_digest": precommit["receipt_digest"],
        "trials": trials,
    })
    assert score["outcome_counts"]["correct"] == 216
    assert score["outcome_counts"]["wrong"] == 0

    with archive_path.open("ab") as stream:
        stream.write(b"tamper")
    with pytest.raises(ValueError, match="source_bundle|source_precommit"):
        verify_plan_source_precommit(plan=plan, repository_root=repository_root)


def test_source_claim_collector_fixture_wires_three_cycle_bindings(tmp_path, monkeypatch):
    cycles = []
    for index in range(3):
        cycle = tmp_path / f"cycle-{index}"
        cycle.mkdir()
        (cycle / "cycle-result.json").write_text("fixture", encoding="utf-8")
        cycles.append(cycle)
    scratch = tmp_path / "scratch"

    class Record:
        def __init__(self, index):
            self.correlation_id = (
                f"run-{index}:objective-family-acquisition-writeback:"
                "resident-developmental-writeback")
            self.candidate = {}

    class Writeback:
        def __init__(self, index):
            self.index = index

        def inspect_completed_records(self):
            record = Record(self.index)
            return [(record, object())]

    class Owner:
        def __init__(self, index):
            self.writeback = Writeback(index)

    def fake_archive(cycle, resident_root):
        index = int(cycle.name.rsplit("-", 1)[1])
        record = Record(index)
        reg = {"run_id": f"run-{index}", "preregistration_digest": "a" * 64}
        return reg, {"status": "completed"}, {}, {}, {"history": index}

    monkeypatch.setattr(claim_collector, "_read_receipt",
        lambda cycle: (None, {"request": {"request_id": "bound"}}))
    monkeypatch.setattr(claim_collector, "archive", fake_archive)
    monkeypatch.setattr(claim_collector, "_source_kinds_from_history", lambda _: ())
    monkeypatch.setattr(claim_collector, "_owner", lambda root, *args:
        Owner(int(root.parent.name.rsplit("-", 1)[1]) - 1))
    monkeypatch.setattr(claim_collector, "_ordinary_chat_integer_experiences",
        lambda candidate: [{"source_fact_id": "source-fact",
            "source_active_model_identity": {"engine": "ollama",
                "configuration_digest": "a" * 64,
                "semantic_artifact_identity": "sha256:" + MODEL_MANIFEST_SHA256,
                "model_content_sha256": MODEL_MANIFEST_SHA256,
                "artifact_size_bytes": LEGACY_MANIFEST_SIZE_BYTES,
                "candidate_index": 0, "fallback": False,
                "posture": "development_only",
                "sidecar_metadata_digest": MODEL_MANIFEST_SHA256},
            "source_active_model_identity_digest": "sha256:" + digest_payload(
                {"engine": "ollama", "configuration_digest": "a" * 64,
                 "semantic_artifact_identity": "sha256:" + MODEL_MANIFEST_SHA256,
                 "model_content_sha256": MODEL_MANIFEST_SHA256,
                 "artifact_size_bytes": LEGACY_MANIFEST_SIZE_BYTES,
                 "candidate_index": 0, "fallback": False,
                 "posture": "development_only",
                 "sidecar_metadata_digest": MODEL_MANIFEST_SHA256})}])
    monkeypatch.setattr(claim_collector, "added_experience", lambda owner, record, receipt, reg: {
        "record_id": reg["run_id"], "record_digest": "b" * 64,
        "receipt_digest": "c" * 64, "source_run_digest": "d" * 64,
        "source_run_id": reg["run_id"], "source_score_digest": "e" * 64,
        "task_family_id": "rootless_integer_affine_transfer_novel_range_v8",
        "examples": [{"probe_input": 1001 + int(reg["run_id"][-1]) * 3 + j,
            "observed_answer": 2 * (1001 + int(reg["run_id"][-1]) * 3 + j) + 1,
            "evaluator_correct": True, "abstained": False} for j in range(3)],
    })
    monkeypatch.setattr(claim_collector,
        "verify_model_artifact_identity_bridge_audit",
        lambda _: "sha256:" + MODEL_ARTIFACT_BRIDGE_AUDIT_SHA256)
    claims = claim_collector.collect_source_claims(cycles, scratch,
        tmp_path / "model-identity-bridge-audit.json")
    assert len(claims) == 3
    assert len({claim["source_cycle_id"] for claim in claims}) == 3
    assert all(claim["source_history_manifest_digest"] for claim in claims)
    plan, _ = build_plan(20261130, source_supports=claims)
    assert plan["support_evidence_status"] == "source_claims_supplied_not_authenticated"


def test_owner_capture_preflight_binds_all_trials_without_inference(tmp_path, monkeypatch):
    claims = _source_supports()
    exposed_inputs = [10_001, 50_000, 200_000]
    inventory_manifest = _prior_exposure_manifest(exposed_inputs)
    inventory_manifest_digest = _canonical_digest(inventory_manifest)
    custody = tmp_path / "source-custody"
    custody.mkdir(mode=0o700)
    custody.chmod(0o700)
    repository_root = Path(__file__).resolve().parents[1]
    plan, _key, source_precommit = plan_builder.build_precommitted_source_plan(
        20261130, source_supports=claims,
        source_archive_path=custody / "implementation.zip",
        source_precommit_path=custody / "source-precommit.json",
        repository_root=repository_root,
        prior_exposure_inputs=exposed_inputs,
        prior_exposure_source_manifest=inventory_manifest)
    cycles = []
    for index in range(3):
        cycle = tmp_path / f"cycle-{index}"
        cycle.mkdir()
        cycles.append(cycle)
    scratch = tmp_path / "capture-scratch"

    def fake_collect(cycle_paths, scratch_root, model_identity_bridge_audit_path):
        for index in range(1, 4):
            source = scratch_root / f"task-{index:02d}" / "resident-cognition"
            (source / "history").mkdir(parents=True)
            receipts = source.parent / "inference-custody" / "receipts"
            receipts.mkdir(parents=True)
        return claims

    class Owner:
        include_affine_rule_guidance = False
        blind_affine_rule_provenance = False
        include_affine_rule_hypothesis = False
        include_affine_rule_negative_control = False

    monkeypatch.setattr(prompt_capture, "collect_source_claims", fake_collect)
    monkeypatch.setattr(prompt_capture, "_read_receipt",
        lambda cycle: (None, {"request": {"active_model_identity": "source"}}))
    monkeypatch.setattr(prompt_capture, "_source_kinds_from_history", lambda _: ())
    monkeypatch.setattr(prompt_capture, "_owner", lambda *args: Owner())

    def copy_tree(source, target):
        target.mkdir(parents=True, exist_ok=False)
        for child in source.iterdir():
            if child.is_dir():
                (target / child.name).mkdir()
    monkeypatch.setattr(prompt_capture, "_copy_without_symlinks", copy_tree)

    def fake_service_request(owner, root, identity, question, **kwargs):
        task_id = next(task_id for task_id in ("task-01", "task-02", "task-03")
            if task_id in str(root))
        task = next(task for task in plan["tasks"] if task["task_id"] == task_id)
        arm = next(arm for arm in ARMS if f"/{arm}" in root.as_posix()
            or f"\\{arm}" in str(root))
        history = arm != "empty_history"
        binding = task["support_record_binding"]
        evidence = [{"record_id": binding["record_id"],
            "source_run_id": binding["source_run_id"],
            "source_score_digest": binding["source_score_digest"],
            "task_family_id": binding["task_family_id"],
            "examples": task["support_examples"],
            "source_fact_id": binding["source_fact_id"],
            "source_condition": "history_present",
            "model_identity_relation": "same_model_artifact_identity"}] if history else []
        hypothesis = (task["candidate_hypothesis"] if arm == "derived_rule"
            else task["sham_hypothesis"] if arm == "sham_rule" else None)
        captured = {
            "prompt_chars": 100,
            "prompt_sha256": _canonical_digest({"root": str(root)}).removeprefix("sha256:"),
            "invocation_prompt_digest": _canonical_digest({"invocation": str(root)}),
            "ordinary_history_selection": ({"selected_record_ids": [binding["record_id"]]}
                if history else None),
            "prompt_score_evidence": evidence,
            "history_block_digest": _canonical_digest({"history": True}) if history else None,
            "derived_rule_hypotheses": ([{"record_id": binding["record_id"],
                "hypothesis_kind": "candidate", "hypothesis": hypothesis}]
                if hypothesis is not None else []),
        }
        return "matched prompt base", captured

    monkeypatch.setattr(prompt_capture, "_service_request", fake_service_request)
    result = prompt_capture.capture_preflight(plan, cycles, scratch,
        model_identity={"engine": "ollama",
            "configuration_digest": "7fe973256902d031057a46b91c063c9076f3a55b74bbf2c4c9974773545d91ed",
            "semantic_artifact_identity": "sha256:" + MODEL_MANIFEST_SHA256,
            "model_content_sha256": MODEL_CONTENT_SHA256,
            "artifact_size_bytes": MODEL_ARTIFACT_SIZE_BYTES,
            "candidate_index": 0, "fallback": False,
            "posture": "development_only",
            "sidecar_metadata_digest": MODEL_MANIFEST_SHA256},
        model_identity_bridge_audit_path=tmp_path / "model-identity-bridge-audit.json",
        generation_config={"max_new_tokens": 160, "temperature": 0,
            "top_p": 1.0, "top_k": None, "repetition_penalty": None,
            "seed": 20261130},
        context_window_tokens=4096, prompt_char_limit=4096)
    assert result["status"] == "owner_prompts_captured_no_inference"
    assert result["schema"] == (
        "sentientos.ordinary_chat_independent_transfer_owner_preflight:v3")
    assert result["source_precommit_digest"] == (
        source_precommit["receipt_digest"])
    assert result["prior_exposure_inputs_digest"] == (
        plan["prior_exposure_inputs_digest"])
    assert result["prior_exposure_source_manifest_digest"] == (
        inventory_manifest_digest)
    assert result["capture_binding"]["capture_count"] == 24
    assert result["inference_performed"] is False
    plan_bytes = json.dumps(plan, sort_keys=True).encode("utf-8")
    preflight_bytes = json.dumps(result, sort_keys=True).encode("utf-8")
    validated = validate_frozen_artifacts(plan, result, plan_bytes, preflight_bytes,
        expected_plan_sha256=__import__("hashlib").sha256(plan_bytes).hexdigest(),
        expected_preflight_sha256=__import__("hashlib").sha256(preflight_bytes).hexdigest(),
        repository_root=repository_root)
    assert validated["capture_count"] == 24


@pytest.mark.no_legacy_skip
def test_capture_cli_publishes_immutably_and_refuses_existing_report(
        tmp_path, monkeypatch):
    plan = tmp_path / "plan.json"
    identity = tmp_path / "identity.json"
    generation = tmp_path / "generation.json"
    plan.write_text("{}", encoding="utf-8")
    identity.write_text("{}", encoding="utf-8")
    generation.write_text("{}", encoding="utf-8")
    output = tmp_path / "preflight.json"
    cycles = [tmp_path / f"cycle-{index}" for index in range(3)]
    argv = ["capture", str(plan), "--scratch", str(tmp_path / "scratch"),
        "--model-identity", str(identity), "--model-identity-bridge-audit",
        str(tmp_path / "bridge.json"), "--generation", str(generation),
        "--context-window-tokens", "4096", "--prompt-char-limit", "4096",
        "--output", str(output), *(str(path) for path in cycles)]
    monkeypatch.setattr(sys, "argv", argv)
    calls = []
    marker = output.with_name("." + output.name + ".capture-reservation")

    def capture_while_reserved(*args, **kwargs):
        assert marker.exists()
        calls.append((args, kwargs))
        return {
            "status": "owner_prompts_captured_no_inference",
            "inference_performed": False}

    monkeypatch.setattr(prompt_capture, "capture_preflight",
        capture_while_reserved)
    prompt_capture.main()
    first_bytes = output.read_bytes()
    assert not marker.exists()
    assert json.loads(first_bytes)["inference_performed"] is False
    with pytest.raises(ValueError, match="preflight_output_path_already_exists"):
        prompt_capture.main()
    assert output.read_bytes() == first_bytes
    assert len(calls) == 1


@pytest.mark.no_legacy_skip
def test_capture_cli_immutable_publication_preserves_concurrent_collision(
        tmp_path, monkeypatch):
    plan = tmp_path / "plan.json"
    identity = tmp_path / "identity.json"
    generation = tmp_path / "generation.json"
    plan.write_text("{}", encoding="utf-8")
    identity.write_text("{}", encoding="utf-8")
    generation.write_text("{}", encoding="utf-8")
    output = tmp_path / "preflight.json"
    cycles = [tmp_path / f"cycle-{index}" for index in range(3)]
    monkeypatch.setattr(sys, "argv", ["capture", str(plan), "--scratch",
        str(tmp_path / "scratch"), "--model-identity", str(identity),
        "--model-identity-bridge-audit", str(tmp_path / "bridge.json"),
        "--generation", str(generation), "--context-window-tokens", "4096",
        "--prompt-char-limit", "4096", "--output", str(output),
        *(str(path) for path in cycles)])

    def race_writer(*args, **kwargs):
        assert output.with_name(
            "." + output.name + ".capture-reservation").exists()
        output.write_bytes(b"concurrent artifact")
        return {"status": "replacement must not publish"}

    monkeypatch.setattr(prompt_capture, "capture_preflight", race_writer)
    with pytest.raises(ValueError, match="preflight_output_path_already_exists"):
        prompt_capture.main()
    assert output.read_bytes() == b"concurrent artifact"
    assert not output.with_name(
        "." + output.name + ".capture-reservation").exists()


def test_independent_transfer_scorer_separates_wrong_abstained_invalid_and_missing():
    plan, key = build_plan(20261130)
    private_tasks = {row["task_id"]: row for row in key["tasks"]}
    trial_order = plan["trial_order"]
    trials = []
    raw_trial_key = ("task-01", "immediate", "raw_history")
    invalid_trial_key = ("task-01", "immediate", "derived_rule")
    missing_trial_key = ("task-01", "immediate", "sham_rule")
    for identity in trial_order:
        trial_key = (identity["task_id"], identity["session"], identity["arm"])
        if trial_key == missing_trial_key:
            continue
        if trial_key == invalid_trial_key:
            raw = "not json"
        else:
            expected = [value for tier in TIERS
                for value in private_tasks[identity["task_id"]][
                    "expected_outputs"][identity["session"]][tier]]
            if trial_key == raw_trial_key:
                answers = [expected[0], expected[1] + 1, None, *expected[3:]]
            else:
                answers = expected
            raw = json.dumps({"answers": answers}, separators=(",", ":"))
        trials.append({**identity, "raw_output": raw})

    score = score_run(plan, key, {
        "schema": "sentientos.ordinary_chat_independent_transfer_run_fixture:v1",
        "plan_digest": _canonical_digest(plan),
        "trials": trials,
    })
    assert score["planned_call_count"] == 24
    assert score["completed_call_count"] == 23
    assert score["missing_call_count"] == 1
    assert score["outcome_counts"] == {
        "correct": 196, "wrong": 1, "abstained": 1,
        "invalid_output": 9, "missing": 9,
    }
    trial_summaries = {(row["task_id"], row["session"], row["arm"]): row
        for row in score["trial_summaries"]}
    assert trial_summaries[raw_trial_key]["correct"] == 7
    assert trial_summaries[raw_trial_key]["wrong"] == 1
    assert trial_summaries[raw_trial_key]["abstained"] == 1
    assert trial_summaries[invalid_trial_key]["strict_json_valid"] is False
    assert trial_summaries[missing_trial_key]["status"] == "missing"
    [first_contrast] = [row for row in score["task_session_contrasts"]
        if (row["task_id"], row["session"]) == ("task-01", "immediate")]
    assert first_contrast["derived_minus_sham_correct"] is None
    assert first_contrast["derived_minus_raw_correct"] is None
    assert first_contrast["all_arms_present"] is False
    assert first_contrast["all_arms_scoreable"] is False
    assert score["execution_evidence_posture"] == (
        "synthetic_cpu_scoring_fixture_only")
    assert score["replication_assessment"]["status"] == "incomplete"


def _prompt_captures(plan):
    tasks = {row["task_id"]: row for row in plan["tasks"]}
    identity = {"provider": "fixture", "model": "offline-test-model",
        "model_content_sha256": MODEL_CONTENT_SHA256}
    generation = {"temperature": 0, "max_new_tokens": 160}
    captures = []
    for trial in plan["trial_order"]:
        task = tasks[trial["task_id"]]
        arm = trial["arm"]
        history = arm != "empty_history"
        skeleton = _canonical_digest({"task_id": trial["task_id"],
            "session": trial["session"], "request_template": "same"})
        captures.append({
            **trial,
            "probe_inputs": [value for tier in TIERS
                for value in task["probe_inputs"][trial["session"]][tier]],
            "active_model_identity": identity,
            "generation_config": generation,
            "context_window_tokens": 4096,
            "output_constraint_sha256": plan["output_constraint_sha256"],
            "prompt_char_limit": 4096,
            "prompt_char_count": 100,
            "prompt_sha256": _canonical_digest({"trial": trial}),
            "invocation_prompt_digest": _canonical_digest({"invocation": trial}),
            "matched_prompt_skeleton_sha256": skeleton,
            "history_block_digest": (_canonical_digest({"trial": trial, "history": True})
                if history else None),
            "selected_record_ids": ([task["support_record_binding"]["record_id"]
                if task["support_record_binding"] else "record-" + trial["task_id"]]
                if history else []),
            "score_bound_evidence_digest": (task["score_bound_evidence_digest"]
                if history else None),
            "affine_hypothesis": (task["candidate_hypothesis"]
                if arm == "derived_rule" else task["sham_hypothesis"]
                if arm == "sham_rule" else None),
            "affine_hypothesis_label": ("candidate"
                if arm in {"derived_rule", "sham_rule"} else None),
        })
    return captures


def test_independent_transfer_preflight_binds_matched_owner_prompt_captures():
    plan, _ = build_plan(20261130)
    captures = _prompt_captures(plan)
    binding = bind_preflight(plan, captures)
    assert binding["status"] == "matched_capture_fixture_no_inference"
    assert binding["capture_attestation"] == (
        "caller_supplied_not_owner_authenticated")
    assert binding["support_evidence_eligibility"] == "synthetic_fixture_only"
    assert binding["capture_count"] == 24
    assert binding["all_calls_share_model_and_generation"] is True
    assert binding["all_treatments_share_matched_prompt_skeletons"] is True
    assert binding["history_arms_share_score_bound_evidence"] is True
    assert binding["later_session_retrieval_reproduced"] is True
    assert binding["inference_performed"] is False

    mutated = copy.deepcopy(captures)
    empty = next(row for row in mutated if row["task_id"] == "task-01"
        and row["session"] == "immediate" and row["arm"] == "empty_history")
    empty["selected_record_ids"] = ["record-task-01"]
    with pytest.raises(ValueError, match="empty-history prompt exposed"):
        bind_preflight(plan, mutated)

    mutated = copy.deepcopy(captures)
    derived = next(row for row in mutated if row["task_id"] == "task-01"
        and row["session"] == "immediate" and row["arm"] == "derived_rule")
    derived["affine_hypothesis"] = {"multiplier": 999}
    with pytest.raises(ValueError, match="affine-hypothesis prompt differs"):
        bind_preflight(plan, mutated)

    mutated = copy.deepcopy(captures)
    raw = next(row for row in mutated if row["task_id"] == "task-01"
        and row["session"] == "immediate" and row["arm"] == "raw_history")
    raw["score_bound_evidence_digest"] = _canonical_digest({"wrong": "support"})
    with pytest.raises(ValueError, match="exact selected score-bound evidence"):
        bind_preflight(plan, mutated)
