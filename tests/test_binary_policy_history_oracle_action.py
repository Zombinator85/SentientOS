from __future__ import annotations

import hashlib
import json
from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from sentientos.experimental_binary_feedback_acquisition import (
    QUERY_POLICY_FIRST_SPLIT,
    QUERY_POLICY_MAX_ENTROPY,
    select_binary_output_match_query,
)
from tools.score_boolean_procedure_cycle_independent import (
    PROGRAM_RESPONSE_SCHEMA,
    boolean_procedure_task_digest,
)
from tools.score_boolean_procedure_cycle_packets import (
    CycleOraclePacketError,
    _ARM_SLUGS,
    _load_binary_history_bundle_for_freeze,
    _build_binary_history_selection,
    _process_binary_generation_close,
    _process_binary_history_feedback,
    _process_binary_history_policy_selection,
    _process_binary_source_close,
    _digest,
    verify_binary_generation_selector_replay_attestation,
)
from work.binary_policy_history_baseline_scorer import (
    ARMS,
    build_binary_policy_history_empty_history_selection,
    verify_baseline_generation_close,
    verify_binary_policy_history_source_close,
    verify_binary_policy_history_feedback_receipt,
)
from work.binary_policy_history_selection import (
    binary_policy_procedure_archive_digest)
from tools.binary_policy_history_lifecycle import (
    BinaryHistoryLifecycleError, run_binary_policy_history_lifecycle,
    run_binary_policy_history_task, binary_policy_history_protocol_plan,
    prepare_binary_policy_history_baseline,
    reduce_binary_policy_history_process_costs)
from tools.audit_binary_policy_history_roster_overlap import (
    audit_binary_policy_history_roster_overlap,
)
from tools import prepare_binary_policy_history_baseline as freezer


pytestmark = pytest.mark.no_legacy_skip


def test_roster_overlap_audit_uses_programs_without_reading_probe_rows():
    from tools.audit_binary_policy_history_roster_overlap import _digest

    class Unreadable:
        def __iter__(self):
            raise AssertionError("probe rows must not be read")

    audit = audit_binary_policy_history_roster_overlap(
        target_tasks=[{"input_type": "text", "program": [
            {"op": "text_length_modulo", "modulus": 3, "residue": 0}],
            "probe_rows": Unreadable()}],
        source_tasks=[{"input_type": "sequence_text", "program": [
            {"op": "sequence_length_parity", "parity": 0}],
            "probe_rows": Unreadable()}],
        preserved_programs=[
            {"input_type": "text", "program": [
                {"op": "text_contains_literal", "value": "old-token"}]},
            {"input_type": "sequence_text", "program": [
                {"op": "sequence_first_contains_literal",
                    "value": "old-token"}]},
        ],
        preserved_bundle_digests=["sha256:" + "a" * 64],
    )

    assert audit["answer_values_accessed"] is False
    assert audit["probe_rows_accessed"] is False
    assert audit["exact_program_match_count"] == 0
    assert audit["not_semantically_distinguished_count"] == 0
    assert audit["audit_digest"] == _digest({key: value
        for key, value in audit.items() if key != "audit_digest"})


def test_roster_overlap_audit_rejects_an_exact_preserved_program_match():
    with pytest.raises(ValueError,
            match="binary_history_overlap_audit_failed"):
        audit_binary_policy_history_roster_overlap(
            target_tasks=[{"input_type": "text", "program": [
                {"op": "text_length_modulo", "modulus": 3,
                    "residue": 0}]}],
            source_tasks=[{"input_type": "sequence_text", "program": [
                {"op": "sequence_length_parity", "parity": 0}]}],
            preserved_programs=[
                {"input_type": "text", "program": [
                    {"op": "text_length_modulo", "modulus": 3,
                        "residue": 0}]}],
            preserved_bundle_digests=["sha256:" + "b" * 64])


def test_binary_bundle_lookup_is_bound_to_one_freeze_digest(tmp_path,
        monkeypatch):
    from tools import score_boolean_procedure_cycle_packets as oracle

    freeze_digest = "sha256:" + "a" * 64
    bundle = {"freeze": {"freeze_digest": freeze_digest}}
    named_path = tmp_path / (
        "binary-history-baseline-bundle-0123456789abcdef.json")
    named_path.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(oracle, "PRIVATE", tmp_path)
    monkeypatch.setattr(oracle, "BASELINE_BUNDLE_PATH",
        tmp_path / "binary-history-baseline-bundle.json")
    duplicate_path = tmp_path / (
        "binary-history-baseline-bundle-fedcba9876543210.json")

    def read(*, path, **kwargs):
        if path in {named_path, duplicate_path}:
            return bundle
        raise FileNotFoundError

    monkeypatch.setattr(oracle, "_read_json", read)
    assert _load_binary_history_bundle_for_freeze(
        freeze_digest=freeze_digest) is bundle
    assert {arm: _ARM_SLUGS[arm] for arm in (
        "no-history", "static-relevant", "cumulative-relevant",
        "irrelevant-history")} == {
            "no-history": "baseline-none",
            "static-relevant": "baseline-static",
            "cumulative-relevant": "baseline-cumulative",
            "irrelevant-history": "baseline-irrelevant"}

    duplicate_path.write_text("{}", encoding="utf-8")
    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_binary_history_bundle_resolution_invalid"):
        _load_binary_history_bundle_for_freeze(freeze_digest=freeze_digest)


def _synthetic_cost_inventory() -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    freeze_digest = "sha256:" + "a" * 64
    run_id = freeze_digest[7:23]
    bundle_version = "b" * 16
    bundle_name = f"binary-history-baseline-bundle-{bundle_version}.json"
    entries: list[dict[str, Any]] = []
    audited: dict[str, dict[str, Any]] = {}
    source_close_result_digest = _digest({"scope": "source-close",
        "generation": None})
    generation_close_result_digests = [_digest({"scope": "generation-close",
        "generation": index}) for index in range(3)]

    def add(*, role: str, receipt_arm: str | None, name: str,
            scope: str, scope_arm: str, generation: int | None = None,
            policy: str | None = None, task: int | None = None) -> None:
        ordinal = len(entries)
        request_digest = "sha256:" + f"{ordinal + 1:064x}"
        record_digest = "sha256:" + f"{ordinal + 1001:064x}"
        payload_digest = "sha256:" + f"{ordinal + 2001:064x}"
        reference = {"request_digest": request_digest,
            "record_digest": record_digest}
        row = {"role": role, "receipt_arm_condition": receipt_arm,
            "request_name": name, "payload_digest": payload_digest,
            "receipt_ref": reference, "lifecycle_scope": scope,
            "scope_arm_condition": scope_arm, "wall_clock_ns": 11,
            "cpu_time_ns": 7, "peak_memory_bytes": 101}
        audited[request_digest] = {"receipt_ref": reference,
            "wall_clock_ns": 11, "cpu_time_ns": 7,
            "peak_memory_bytes": 101}
        if scope in {"source", "target-task"}:
            task_identity = {"scope": scope, "generation": generation,
                "policy": policy, "arm": scope_arm, "task": task}
            task_receipt_digest = _digest(task_identity)
            row.update({"task_feedback_label_count": 0,
                "task_acquisition_receipt_digest": task_receipt_digest})
            audited[request_digest].update({
                "response_acquisition_receipt_digest": task_receipt_digest,
                "response_feedback_label_count": 0})
        if scope == "source-close":
            audited[request_digest]["response_packet_digest"] = (
                source_close_result_digest)
        elif scope == "generation-close":
            audited[request_digest]["response_packet_digest"] = (
                generation_close_result_digests[generation])
        if generation is not None:
            row["generation_index"] = generation
        if policy is not None:
            row["source_policy_id"] = policy
        if task is not None:
            row["task_index"] = task
        entries.append(row)

    add(role="oracle-control", receipt_arm=None, name="ensure-key",
        scope="setup", scope_arm="setup")
    add(role="custodian", receipt_arm=None,
        name=f"binary-history-baseline-freeze-{bundle_version}.json", scope="setup",
        scope_arm="setup")
    policies = ("maximum_entropy:v1", "first_discriminating_split:v1")
    for policy, slug in zip(policies, ("max", "split")):
        for task in range(14):
            add(role="runner", receipt_arm="no-history",
                name=f"bhr-{run_id}-source-{slug}-t{task:02d}-begin.json",
                scope="source", scope_arm="no-history", policy=policy,
                task=task)
    add(role="oracle", receipt_arm=None,
        name=f"cycle-score-bhr-{run_id}-source-close.json",
        scope="source-close",
        scope_arm="source")
    arms = ("no-history", "static-relevant", "cumulative-relevant",
        "irrelevant-history")
    for generation in range(3):
        for arm in arms:
            for task in range(6):
                prefix = f"bhr-{run_id}-g{generation}-{arm[:4]}-t{task:02d}"
                add(role="runner", receipt_arm=arm,
                    name=f"{prefix}-begin.json", scope="target-task",
                    scope_arm=arm, generation=generation, task=task)
        for arm in arms[1:]:
            for task in range(6):
                add(role="oracle", receipt_arm=None,
                    name=f"cycle-score-bhr-{run_id}-g{generation}-{arm[:4]}-select-t{task:02d}.json",
                    scope="target-selection", scope_arm=arm,
                    generation=generation, task=task)
        add(role="oracle", receipt_arm=None,
            name=f"cycle-score-bhr-{run_id}-g{generation}-close.json",
            scope="generation-close", scope_arm="all-arms",
            generation=generation)
    return {"freeze_digest": freeze_digest, "bundle_name": bundle_name,
        "verified_close_result_packet_digests": {
            "source": source_close_result_digest,
            "generations": generation_close_result_digests},
        "process_costs": entries}, audited


def test_baseline_prepare_validates_custodian_envelope(monkeypatch):
    bundle = _fixture_bundle(monkeypatch)
    freeze = bundle["freeze"]
    protocol = binary_policy_history_protocol_plan()["protocol_digest"]
    key_id = freeze["signing_key_id"]

    def cost():
        return {"wall_clock_ns": 1, "cpu_time_ns": 1,
            "peak_memory_bytes": 1, "receipt_ref": {
                "request_digest": "sha256:" + "a" * 64,
                "record_digest": "sha256:" + "b" * 64}}

    class Runtime:
        bundle_name = None

        def run_os_boundary_preflight(self, *, target_tasks_per_generation):
            return {"status": "passed", "authority": False}

        def oracle_public_identity(self):
            return ({"signing_key_id": key_id,
                "oracle_public_key_hex": "c" * 64, "authority": False},
                cost())

        def custodian_action(self, *, request_name, payload):
            self.bundle_name = payload["bundle_name"]
            summary = {"protocol_digest": protocol,
                "signing_key_id": key_id, "freeze_digest": freeze[
                    "freeze_digest"], "answer_values_recorded": False,
                "authority": False, "bundle_name": payload["bundle_name"]}
            semantic = {"action": payload["action"],
                "result_summary": summary, "authority": False}
            return ({**semantic, "result_digest": _digest(semantic)}, cost())

        def load_binary_history_bundle(self, *, bundle_name):
            assert bundle_name == self.bundle_name
            return bundle

    prepared = prepare_binary_policy_history_baseline(runtime=Runtime())

    assert prepared["bundle"]["freeze"]["freeze_digest"] == freeze[
        "freeze_digest"]
    assert prepared["answer_values_revealed"] is False


def test_process_cost_reducer_reloads_and_covers_all_lifecycle_scopes():
    lifecycle, audited = _synthetic_cost_inventory()

    class Runtime:
        def audit_process_cost_receipt(self, *, role, arm_condition,
                request_name, payload_digest, receipt_ref):
            result = audited[receipt_ref["request_digest"]]
            assert result["receipt_ref"] == receipt_ref
            assert role in {"oracle-control", "custodian", "oracle", "runner"}
            assert isinstance(arm_condition, (str, type(None)))
            assert request_name.endswith(".json") or request_name == "ensure-key"
            assert payload_digest.startswith("sha256:")
            return result

    result = reduce_binary_policy_history_process_costs(runtime=Runtime(),
        lifecycle_result=lifecycle)

    assert result["receipt_count"] == 160
    assert result["all_child_process_receipts_reloaded_and_verified"] is True
    assert result["full_task_scope_coverage_verified"] is True
    assert result[
        "runner_terminal_acquisition_receipts_reloaded_and_verified"] is True
    assert result["feedback_label_receipt_coverage_verified"] is True
    assert result["all_signed_close_results_bound_to_cost_receipts"] is True
    assert result["source_by_policy"]["maximum_entropy:v1"]["process_count"] == 14
    assert result["source_by_policy"]["maximum_entropy:v1"]["task_count"] == 14
    assert result["source_by_policy"]["maximum_entropy:v1"][
        "feedback_label_count"] == 0
    assert result["source_by_policy"]["first_discriminating_split:v1"][
        "process_count"] == 14
    assert result["generation_by_arm"]["0"]["no-history"][
        "process_count"] == 6
    assert result["generation_by_arm"]["1"]["cumulative-relevant"][
        "process_count"] == 12
    assert result["generation_by_arm"]["1"]["cumulative-relevant"][
        "feedback_label_count"] == 0
    assert result["oracle_close_cost_validation_flag_unchanged"] is False


def test_process_cost_reducer_rejects_unbound_selection_scope():
    lifecycle, audited = _synthetic_cost_inventory()
    lifecycle["process_costs"][55].pop("task_index")

    class Runtime:
        def audit_process_cost_receipt(self, *, receipt_ref, **kwargs):
            return audited[receipt_ref["request_digest"]]

    with pytest.raises(BinaryHistoryLifecycleError,
            match="binary_history_cost_reducer_selection_scope_invalid"):
        reduce_binary_policy_history_process_costs(runtime=Runtime(),
            lifecycle_result=lifecycle)


def test_process_cost_reducer_rejects_missing_feedback_cost_pairs():
    lifecycle, audited = _synthetic_cost_inventory()
    for row in lifecycle["process_costs"]:
        if (row.get("lifecycle_scope") == "source"
                and row.get("source_policy_id") == QUERY_POLICY_MAX_ENTROPY
                and row.get("task_index") == 0):
            row["task_feedback_label_count"] = 1
            audited[row["receipt_ref"]["request_digest"]][
                "response_feedback_label_count"] = 1

    class Runtime:
        def audit_process_cost_receipt(self, *, receipt_ref, **kwargs):
            return audited[receipt_ref["request_digest"]]

    with pytest.raises(BinaryHistoryLifecycleError,
            match="binary_history_cost_reducer_feedback_pair_invalid"):
        reduce_binary_policy_history_process_costs(runtime=Runtime(),
            lifecycle_result=lifecycle)


def test_process_cost_reducer_checks_acquisition_receipt_feedback_count():
    lifecycle, audited = _synthetic_cost_inventory()
    row = next(item for item in lifecycle["process_costs"]
        if item.get("lifecycle_scope") == "source")
    row["task_feedback_label_count"] = 1

    class Runtime:
        def audit_process_cost_receipt(self, *, receipt_ref, **kwargs):
            return audited[receipt_ref["request_digest"]]

    with pytest.raises(BinaryHistoryLifecycleError,
            match="binary_history_cost_reducer_response_binding_invalid"):
        reduce_binary_policy_history_process_costs(runtime=Runtime(),
            lifecycle_result=lifecycle)


def test_process_cost_reducer_rejects_close_result_receipt_digest_mismatch():
    lifecycle, audited = _synthetic_cost_inventory()
    row = next(item for item in lifecycle["process_costs"]
        if item.get("lifecycle_scope") == "generation-close")
    audited[row["receipt_ref"]["request_digest"]][
        "response_packet_digest"] = "sha256:" + "f" * 64

    class Runtime:
        def audit_process_cost_receipt(self, *, receipt_ref, **kwargs):
            return audited[receipt_ref["request_digest"]]

    with pytest.raises(BinaryHistoryLifecycleError,
            match="binary_history_cost_reducer_close_binding_invalid"):
        reduce_binary_policy_history_process_costs(runtime=Runtime(),
            lifecycle_result=lifecycle)


def _fixture_bundle(monkeypatch) -> dict[str, Any]:
    payloads = {}
    monkeypatch.setattr(freezer, "_verify_private_directory",
        lambda: (1, 2))
    monkeypatch.setattr(freezer, "_publish_bundle",
        lambda *, payloads, owner, group: payloads_out.update(payloads))
    preserved = [
        {"input_type": "text", "program": [{
            "op": "text_contains_literal", "value": "prior-marker"}]},
        {"input_type": "text", "program": [{
            "op": "text_starts_with_literal", "value": "prior-prefix"}]},
        {"input_type": "text", "program": [{
            "op": "text_ends_with_literal", "value": "prior-suffix"}]},
        {"input_type": "text", "program": [{
            "op": "text_length_parity", "parity": 0}]},
        {"input_type": "sequence_text", "program": [{
            "op": "sequence_first_contains_literal", "value": "prior"}]},
        {"input_type": "sequence_text", "program": [{
            "op": "sequence_last_contains_literal", "value": "prior"}]},
    ]
    bundle_digests = ["sha256:" + f"{index + 1:064x}"
        for index in range(4)]
    monkeypatch.setattr(freezer, "load_preserved_programs",
        lambda *, private_directory: (preserved, bundle_digests))
    payloads_out = payloads
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(serialization.Encoding.Raw,
        serialization.PublicFormat.Raw)
    key_id = "cycle-oracle-" + hashlib.sha256(public).hexdigest()[:16]
    freezer.prepare_and_freeze_binary_history_baseline(
        protocol_digest=binary_policy_history_protocol_plan()[
            "protocol_digest"], signing_key_id=key_id)
    return json.loads(payloads[freezer.FREEZE_NAME][0])


def test_custodian_reuses_an_immutable_current_freeze_after_restart(
        tmp_path, monkeypatch):
    bundle = _fixture_bundle(monkeypatch)
    monkeypatch.setattr(freezer, "PRIVATE", tmp_path)
    path = freezer.PRIVATE / freezer.FREEZE_NAME
    path.write_bytes(freezer._canonical(bundle))
    path.chmod(0o444)
    monkeypatch.setattr(freezer.stat, "S_IMODE", lambda _mode: 0o440)
    monkeypatch.setattr(freezer, "_verify_private_directory",
        lambda: (path.stat().st_uid, path.stat().st_gid))
    monkeypatch.setattr(freezer, "_publish_bundle",
        lambda **kwargs: (_ for _ in ()).throw(
            AssertionError("current freeze must be reused")))
    monkeypatch.setattr(freezer, "load_preserved_programs",
        lambda **kwargs: (_ for _ in ()).throw(
            AssertionError("preserved roster must not be regenerated")))

    reused = freezer.prepare_and_freeze_binary_history_baseline(
        protocol_digest=bundle["freeze"]["protocol_digest"],
        signing_key_id=bundle["freeze"]["signing_key_id"])

    assert reused["freeze_digest"] == bundle["freeze"]["freeze_digest"]
    assert reused["preserved_bundle_overlap_audit_digest"] == bundle[
        "freeze"]["preserved_bundle_overlap_audit_digest"]
    assert reused["target_task_count"] == 18
    assert reused["source_task_count"] == 14


def _request_for_source_task(bundle: dict[str, Any]) -> dict[str, Any]:
    from tools.score_boolean_procedure_cycle_independent import (
        boolean_procedure_task_digest,
    )

    freeze = bundle["freeze"]
    task = bundle["source_roster"]["tasks"][0]
    candidates = [row for row in bundle["candidate_archive"]["candidates"]
        if row["task_family_id"] == task["task_family_id"]]
    probes = [{"probe_id": row["probe_id"], "input": row["input"]}
        for row in task["probe_rows"] if row["role"] == "acquisition"]
    policy_id = "maximum_entropy:v1"
    selection, _, _, _ = build_binary_policy_history_empty_history_selection(
        candidates=candidates, acquisition_probe_pool=probes, task=task,
        freeze_digest=freeze["freeze_digest"],
        default_strategy_id=policy_id)
    query = select_binary_output_match_query(candidates=candidates,
        probe_pool=probes, query_policy_id=policy_id)
    return {"schema_version":
            "sentientos.binary_policy_history_baseline_oracle_request:v1",
        "action": "binary_history_feedback",
        "freeze_digest": freeze["freeze_digest"],
        "task_digest": boolean_procedure_task_digest(task=task),
        "task_family_id": task["task_family_id"],
        "selected_query_policy_id": policy_id,
        "policy_selection_receipt_digest": selection[
            "selection_receipt_digest"],
        "sequence_index": 0, "query": query}


def test_lifecycle_task_driver_runs_signed_feedback_loop_and_requires_costs(
        tmp_path, monkeypatch):
    from tools.run_binary_policy_history_acquisition import (
        run_binary_policy_history_step,
    )

    monkeypatch.setattr(freezer, "PRIVATE", tmp_path)
    bundle = _fixture_bundle(monkeypatch)
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(serialization.Encoding.Raw,
        serialization.PublicFormat.Raw)
    key_id = "cycle-oracle-" + hashlib.sha256(public).hexdigest()[:16]
    bundle["freeze"]["signing_key_id"] = key_id
    bundle["freeze"]["freeze_digest"] = _digest({
        field: value for field, value in bundle["freeze"].items()
        if field != "freeze_digest"})
    freeze = bundle["freeze"]
    task = bundle["source_roster"]["tasks"][0]
    from tools.score_boolean_procedure_cycle_independent import (
        boolean_procedure_task_digest,
    )
    task_digest = boolean_procedure_task_digest(task=task)
    candidates = [row for row in bundle["candidate_archive"]["candidates"]
        if row["task_family_id"] == task["task_family_id"]]
    probes = [{"probe_id": row["probe_id"], "input": row["input"]}
        for row in task["probe_rows"] if row["role"] == "acquisition"]
    policy_id = "maximum_entropy:v1"
    selection, _, _, _ = build_binary_policy_history_empty_history_selection(
        candidates=candidates, acquisition_probe_pool=probes, task=task,
        freeze_digest=freeze["freeze_digest"], default_strategy_id=policy_id)

    class FakeRuntime:
        missing_cost = False

        def _cost(self, role, arm, name, payload):
            semantic = {"role": role, "arm": arm, "name": name,
                "payload": _digest(payload)}
            return {"wall_clock_ns": 1, "cpu_time_ns": 1,
                "peak_memory_bytes": 1, "receipt_ref": {
                    "request_digest": _digest({"request": semantic}),
                    "record_digest": _digest({"record": semantic})}}

        def runner_request(self, *, arm_condition, request_name, payload):
            packet = run_binary_policy_history_step(request=payload,
                arm_condition=arm_condition)
            cost = None if self.missing_cost else self._cost("runner",
                arm_condition, request_name, payload)
            return packet, cost

        def oracle_request(self, *, request_name, payload):
            packet = _process_binary_history_feedback(request=payload,
                bundle=bundle, key=key, signing_key_id=key_id)
            cost = None if self.missing_cost else self._cost("oracle", None,
                request_name, payload)
            return packet, cost

    runtime = FakeRuntime()
    result = run_binary_policy_history_task(runtime=runtime,
        request_prefix="cycle-source-me-task0",
        arm_condition="no-history", task_digest=task_digest,
        task_family_id=task["task_family_id"], candidates=candidates,
        acquisition_probe_pool=probes, selected_query_policy_id=policy_id,
        policy_selection_receipt_digest=selection[
            "selection_receipt_digest"], freeze_digest=freeze["freeze_digest"],
        protocol_digest=freeze["protocol_digest"],
        scorer_software_digest=freeze["scorer_software_digest"],
        signing_key_id=key_id, oracle_public_key_hex=public.hex())

    assert result["response_name"].endswith(".response.json")
    assert result["response_packet"]["status"] in {"candidate", "abstained"}
    assert result["feedback_label_count"] == len(
        result["response_packet"]["session"]["feedback_records"])
    assert result["feedback_label_count"] == len(result["feedback_packets"])
    assert all(packet["feedback_packet"]["receipt"]["attestation"][
        "authority"] is False for packet in result["feedback_packets"])
    assert result["process_costs"]
    assert all(row["receipt_ref"]["record_digest"].startswith("sha256:")
        for row in result["process_costs"])

    runtime.missing_cost = True
    with pytest.raises(BinaryHistoryLifecycleError,
            match="binary_history_lifecycle_cost_receipt_missing"):
        run_binary_policy_history_task(runtime=runtime,
            request_prefix="cycle-source-me-task1",
            arm_condition="no-history", task_digest=task_digest,
            task_family_id=task["task_family_id"], candidates=candidates,
            acquisition_probe_pool=probes,
            selected_query_policy_id=policy_id,
            policy_selection_receipt_digest=selection[
                "selection_receipt_digest"],
            freeze_digest=freeze["freeze_digest"],
            protocol_digest=freeze["protocol_digest"],
            scorer_software_digest=freeze["scorer_software_digest"],
            signing_key_id=key_id, oracle_public_key_hex=public.hex())


def test_lifecycle_coordinator_drives_all_matched_arms_and_generation_prefixes(
        monkeypatch):
    from tools import score_boolean_procedure_cycle_packets as oracle

    bundle = _fixture_bundle(monkeypatch)
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(serialization.Encoding.Raw,
        serialization.PublicFormat.Raw)
    key_id = "cycle-oracle-" + hashlib.sha256(public).hexdigest()[:16]
    bundle["freeze"]["signing_key_id"] = key_id
    bundle["freeze"]["freeze_digest"] = _digest({
        field: value for field, value in bundle["freeze"].items()
        if field != "freeze_digest"})
    assert "tools/binary_policy_history_lifecycle.py" in bundle["freeze"][
        "implementation_file_digests"]
    monkeypatch.setattr(
        "work.binary_policy_history_baseline_scorer.verify_binary_policy_history_source_close",
        lambda **kwargs: {"verified": True})
    monkeypatch.setattr(
        "work.binary_policy_history_baseline_scorer.verify_baseline_generation_close",
        lambda **kwargs: {"verified": True})
    monkeypatch.setattr(oracle,
        "verify_binary_generation_selector_replay_attestation",
        lambda **kwargs: {"verified": True})

    class FakeRuntime:
        def __init__(self):
            self.runner_requests = []
            self.selection_requests = []

        @staticmethod
        def _cost(role, arm, name, payload):
            semantic = {"role": role, "arm": arm, "name": name,
                "payload_digest": _digest(payload)}
            return {"wall_clock_ns": 1, "cpu_time_ns": 1,
                "peak_memory_bytes": 1, "receipt_ref": {
                    "request_digest": _digest({"request": semantic}),
                    "record_digest": _digest({"record": semantic})}}

        def runner_request(self, *, arm_condition, request_name, payload):
            self.runner_requests.append((arm_condition, request_name, payload))
            candidate = payload["candidates"][0]["program"]
            response = {"schema_version": "sentientos.boolean_procedure_program_response:v1",
                "task_digest": payload["task_digest"],
                "status": "candidate", "candidate_program": candidate}
            receipt = {"task_digest": payload["task_digest"],
                "task_family_id": payload["task_family_id"],
                "selected_query_policy_id": payload[
                    "selected_query_policy_id"],
                "policy_selection_receipt_digest": payload[
                    "policy_selection_receipt_digest"],
                "feedback_label_count": 0, "feedback_records": []}
            receipt["acquisition_digest"] = _digest(receipt)
            packet = {"status": "candidate", "response": response,
                "acquisition_receipt": receipt,
                "task_digest": payload["task_digest"],
                "arm_condition": arm_condition,
                "policy_selection_receipt_digest": payload[
                    "policy_selection_receipt_digest"],
                "target_output_value_accessed": False, "authority": False}
            return packet, self._cost("runner", arm_condition,
                request_name, payload)

        def oracle_request(self, *, request_name, payload):
            action = payload["action"]
            if action == "binary_source_close":
                result = {"action": action, "close_packet": {"fixture": True}}
            elif action == "binary_history_policy_selection":
                self.selection_requests.append(dict(payload))
                selection = {"selected_strategy_id":
                    "first_discriminating_split:v1",
                    "selection_receipt_digest": "sha256:" + "b" * 64}
                result = {"action": action,
                    "freeze_digest": payload["freeze_digest"],
                    "task_digest": payload["task_digest"],
                    "history_condition": payload["history_condition"],
                    "selection_receipt": selection}
            elif action == "binary_generation_close":
                task_digests_by_arm = {arm: sorted(rows)
                    for arm, rows in payload[
                        "response_names_by_arm"].items()}
                score_packets_by_arm = {arm: {task_digest: {
                    "candidate_qualified": True,
                    "score": {"outcomes_by_role": {"heldout": {
                        "correct": 3, "wrong": 0, "abstained": 0,
                        "invalid": 0}}}}
                    for task_digest in task_digests_by_arm[arm]}
                    for arm in task_digests_by_arm}
                result = {"action": action,
                    "freeze_digest": payload["freeze_digest"],
                    "generation_index": payload["generation_index"],
                    "selector_history_validated": True,
                    "close_packet": {
                        "close_receipt": {
                            "generation_index": payload["generation_index"],
                            "task_digests_by_arm": task_digests_by_arm,
                            "qualified_task_count_by_arm": {
                                arm: len(rows) for arm, rows in
                                    task_digests_by_arm.items()}},
                        "score_packets_by_arm": score_packets_by_arm},
                    "selector_replay_attestation": {},
                    "selector_replay_by_arm": {},
                    "target_outcome_records_by_arm": {}}
            else:
                raise AssertionError(action)
            result["packet_digest"] = _digest(result)
            return result, self._cost("oracle", None, request_name, payload)

    runtime = FakeRuntime()
    result = run_binary_policy_history_lifecycle(runtime=runtime,
        bundle=bundle, signing_key_id=key_id,
        oracle_public_key_hex=public.hex(),
        preflight_receipt={"status": "passed", "authority": False})

    assert result["generation_count"] == 3
    assert len(runtime.runner_requests) == 14 * 2 + 6 * 4 * 3
    assert len(runtime.selection_requests) == 3 * 6 * 3
    cumulative = [row for row in runtime.selection_requests
        if row["history_condition"] == "cumulative-relevant"]
    assert [len(row["prior_generation_result_names"]) for row in cumulative] == (
        [0] * 6 + [1] * 6 + [2] * 6)
    assert [row["generation_index"] for row in
        result["generation_score_summaries"]] == [0, 1, 2]
    assert all(row["by_arm"]["cumulative-relevant"][
        "heldout_accuracy"] == 1.0
        for row in result["generation_score_summaries"])
    assert len(result["process_costs"]) == (
        len(runtime.runner_requests) + len(runtime.selection_requests) + 4)
    assert result["complete_process_costs_validated"] is False


def test_current_lifecycle_passes_frozen_bundle_name_to_cost_reducer(
        monkeypatch):
    from tools import binary_policy_history_lifecycle as lifecycle

    runtime = object()
    setup = {"bundle": {"freeze": {}}, "bundle_name":
        "binary-history-baseline-bundle-0123456789abcdef.json",
        "signing_key_id": "oracle-key", "oracle_public_key_hex": "a" * 64,
        "preflight_receipt": {"status": "passed", "authority": False},
        "protocol_plan": {"protocol_digest": "sha256:" + "b" * 64},
        "process_costs": [{"scope": "setup"}]}
    run_result = {"freeze_digest": "sha256:" + "c" * 64,
        "process_costs": [{"scope": "lifecycle"}]}
    captured: dict[str, Any] = {}
    monkeypatch.setattr(lifecycle, "prepare_binary_policy_history_baseline",
        lambda *, runtime: setup)
    monkeypatch.setattr(lifecycle, "_coordinator_peak_memory_bytes",
        lambda: 4096)
    monkeypatch.setattr(lifecycle, "run_binary_policy_history_lifecycle",
        lambda **kwargs: run_result)

    def reduce(*, runtime, lifecycle_result):
        captured.update(lifecycle_result)
        return {"audit_digest": "sha256:" + "d" * 64,
            "all_child_process_receipts_reloaded_and_verified": True,
            "full_task_scope_coverage_verified": True,
            "all_signed_close_results_bound_to_cost_receipts": True}

    monkeypatch.setattr(lifecycle, "reduce_binary_policy_history_process_costs",
        reduce)
    result = lifecycle.run_current_binary_policy_history_lifecycle(
        runtime=runtime)

    assert captured["bundle_name"] == setup["bundle_name"]
    assert captured["process_costs"] == [
        {"scope": "setup"}, {"scope": "lifecycle"}]
    assert result["child_process_cost_audit"]["audit_digest"] == (
        "sha256:" + "d" * 64)
    assert result["complete_child_process_costs_validated"] is True
    assert result["coordinator_costs"][
        "coordinator_memory_measurement_available"] is True
    assert result["coordinator_costs"][
        "coordinator_peak_resident_memory_bytes"] == 4096
    assert result["complete_process_costs_validated"] is True
    monkeypatch.setattr(lifecycle,
        "reduce_binary_policy_history_process_costs",
        lambda **kwargs: {"audit_digest": "sha256:" + "d" * 64,
            "all_child_process_receipts_reloaded_and_verified": False,
            "full_task_scope_coverage_verified": True,
            "all_signed_close_results_bound_to_cost_receipts": True})
    incomplete = lifecycle.run_current_binary_policy_history_lifecycle(
        runtime=runtime)
    assert incomplete["complete_child_process_costs_validated"] is False
    assert incomplete["complete_process_costs_validated"] is False


def test_oracle_replays_sealed_empty_history_query_and_signs_one_bit(
        monkeypatch):
    bundle = _fixture_bundle(monkeypatch)
    request = _request_for_source_task(bundle)
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(serialization.Encoding.Raw,
        serialization.PublicFormat.Raw)
    key_id = "cycle-oracle-" + hashlib.sha256(public).hexdigest()[:16]
    bundle["freeze"]["signing_key_id"] = key_id
    freeze_semantic = {key: value for key, value in bundle["freeze"].items()
        if key != "freeze_digest"}
    bundle["freeze"]["freeze_digest"] = hashlib.sha256(json.dumps(
        freeze_semantic, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")).hexdigest()
    bundle["freeze"]["freeze_digest"] = "sha256:" + bundle["freeze"][
        "freeze_digest"]
    request["freeze_digest"] = bundle["freeze"]["freeze_digest"]
    request = _request_for_source_task(bundle)

    packet = _process_binary_history_feedback(request=request, bundle=bundle,
        key=key, signing_key_id=key_id)

    assert packet["action"] == "binary_history_feedback"
    assert packet["feedback_packet"]["raw_target_output_released"] is False
    assert '"target_output":' not in json.dumps(packet)
    receipt = packet["feedback_packet"]["receipt"]
    evidence_ref = packet["feedback_packet"]["feedback"]["evidence_ref"]
    verified = verify_binary_policy_history_feedback_receipt(
        evidence_ref=evidence_ref, expected_bindings=receipt["bindings"],
        receipt=receipt, protocol_digest=bundle["freeze"]["protocol_digest"],
        scorer_software_digest=bundle["freeze"]["scorer_software_digest"],
        signing_key_id=key_id, public_key=public)
    assert verified["verified"] is True


def test_oracle_rejects_selection_digest_changed_after_runner_selection(
        monkeypatch):
    bundle = _fixture_bundle(monkeypatch)
    request = _request_for_source_task(bundle)
    request["policy_selection_receipt_digest"] = "sha256:" + "f" * 64
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(serialization.Encoding.Raw,
        serialization.PublicFormat.Raw)
    key_id = "cycle-oracle-" + hashlib.sha256(public).hexdigest()[:16]
    bundle["freeze"]["signing_key_id"] = key_id
    semantic = {key: value for key, value in bundle["freeze"].items()
        if key != "freeze_digest"}
    digest = hashlib.sha256(json.dumps(semantic, sort_keys=True,
        separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode(
            "utf-8")).hexdigest()
    bundle["freeze"]["freeze_digest"] = "sha256:" + digest
    request["freeze_digest"] = "sha256:" + digest

    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_binary_history_feedback_invalid"):
        _process_binary_history_feedback(request=request, bundle=bundle,
            key=key, signing_key_id=key_id)


def _generation_close_fixture(bundle: dict[str, Any], monkeypatch, *,
        generation_index: int = 0, prior_generation_result=None, key=None):
    key = key or Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(serialization.Encoding.Raw,
        serialization.PublicFormat.Raw)
    key_id = "cycle-oracle-" + hashlib.sha256(public).hexdigest()[:16]
    bundle["freeze"]["signing_key_id"] = key_id
    semantic = {name: value for name, value in bundle["freeze"].items()
        if name != "freeze_digest"}
    bundle["freeze"]["freeze_digest"] = _digest(semantic)
    source_bundle, source_key, _, source_key_id, source_request, source_packets = (
        _source_close_fixture(monkeypatch, bundle=bundle, key=key))
    assert source_bundle is bundle and source_key is key
    source_result = _process_binary_source_close(request=source_request,
        bundle=bundle, key=key, signing_key_id=source_key_id,
        read_response=lambda *, arm_condition, response_name:
            source_packets[response_name])
    source_result_name = "cycle-score-source.result.json"
    prior_result_name = "cycle-score-generation-0.result.json"
    selection_contexts = {
        "no-history": {"history_condition": "no-history"},
        "static-relevant": {"history_condition": "static-relevant",
            "source_close_result_name": source_result_name},
        "cumulative-relevant": {"history_condition": "cumulative-relevant",
            "source_close_result_name": source_result_name,
            "prior_generation_result_names": ([prior_result_name]
                if generation_index else [])},
        "irrelevant-history": {"history_condition": "irrelevant-history",
            "source_close_result_name": source_result_name},
    }
    start = generation_index * 6
    tasks = bundle["target_cohort"]["tasks"][start:start + 6]
    from tools.score_boolean_procedure_cycle_independent import (
        boolean_procedure_task_digest, PROGRAM_RESPONSE_SCHEMA)
    response_names = {arm: {} for arm in ARMS}
    packets = {}
    for arm in ARMS:
        for index, task in enumerate(tasks):
            task_digest = boolean_procedure_task_digest(task=task)
            response_names[arm][task_digest] = (
                f"g{generation_index}-t{index}.response.json")
            candidates = [candidate for candidate in
                bundle["candidate_archive"]["candidates"]
                if candidate["task_family_id"] == task["task_family_id"]]
            probes = [{"probe_id": row["probe_id"], "input": row["input"]}
                for row in task["probe_rows"]
                if row.get("role") == "acquisition"]
            condition = selection_contexts[arm]["history_condition"]
            if condition == "no-history":
                selection = build_binary_policy_history_empty_history_selection(
                    candidates=candidates, acquisition_probe_pool=probes,
                    task=task, freeze_digest=bundle["freeze"]["freeze_digest"],
                    default_strategy_id="maximum_entropy:v1")[0]
            else:
                replay_condition = condition
                prior_results = ([prior_generation_result]
                    if condition == "cumulative-relevant"
                        and prior_generation_result is not None else [])
                selection, _, _, _, _, _ = _build_binary_history_selection(
                    history_condition=replay_condition, task=task,
                    candidates=candidates, acquisition_probe_pool=probes,
                    source_close_result=source_result, bundle=bundle,
                    signing_key_id=key_id, public_key=public,
                    prior_generation_results=prior_results,
                    generation_index=generation_index)
            response = {"schema_version": PROGRAM_RESPONSE_SCHEMA,
                "task_digest": task_digest, "status": "candidate",
                "candidate_program": task["program"]}
            retained_candidate = next(candidate for candidate in candidates
                if candidate["program"] == task["program"])
            archive_digest = binary_policy_procedure_archive_digest(candidates)
            policy_digest = selection["selection_receipt_digest"]
            session_semantic = {"schema_version":
                    "sentientos.binary_policy_history_task_acquisition_session:v1",
                "task_digest": task_digest,
                "task_family_id": task["task_family_id"],
                "procedure_archive_digest": archive_digest,
                "policy_selection_receipt_digest": policy_digest,
                "selected_query_policy_id": selection["selected_strategy_id"],
                "initial_candidate_count": len(candidates),
                "status": "candidate", "current_candidates": [retained_candidate],
                "feedback_records": [], "remaining_probe_pool": [],
                "query_selection_program_probe_evaluations": 0,
                "feedback_filter_program_evaluations": 0,
                "response": response}
            session = {**session_semantic,
                "session_digest": _digest(session_semantic)}
            receipt_semantic = {"schema_version":
                    "sentientos.binary_policy_history_task_acquisition:v1",
                "task_digest": task_digest,
                "task_family_id": task["task_family_id"],
                "procedure_archive_digest": archive_digest,
                "policy_selection_receipt_digest": policy_digest,
                "selected_query_policy_id": selection["selected_strategy_id"],
                "initial_candidate_count": len(candidates),
                "final_candidate_count": 1, "feedback_label_count": 0,
                "query_selection_program_probe_evaluations": 0,
                "feedback_filter_program_evaluations": 0,
                "remaining_probe_count": 0, "feedback_records": [],
                "response_digest": _digest(response),
                "candidate_program_digest": _digest(task["program"]),
                "qualification_performed": False,
                "heldout_answers_accessed": False,
                "target_output_values_accessed": False,
                "persistent_write_performed": False, "authority": False}
            receipt = {**receipt_semantic,
                "acquisition_digest": _digest(receipt_semantic)}
            semantic_packet = {"schema_version":
                    "sentientos.binary_policy_history_runner_output:v1",
                "action": "advance", "arm_condition": arm,
                "task_digest": task_digest,
                "protocol_digest": bundle["freeze"]["protocol_digest"],
                "scorer_software_digest": bundle["freeze"][
                    "scorer_software_digest"],
                "signing_key_id": key_id,
                "policy_selection_receipt_digest": policy_digest,
                "status": "candidate", "session": session,
                "feedback_request": None, "response": response,
                "acquisition_receipt": receipt,
                "target_output_value_accessed": False, "authority": False}
            packets[(arm, response_names[arm][task_digest])] = {
                **semantic_packet, "packet_digest": _digest(semantic_packet)}
    request = {"schema_version":
            "sentientos.binary_policy_history_baseline_generation_close_request:v3",
        "action": "binary_generation_close",
        "freeze_digest": bundle["freeze"]["freeze_digest"],
        "generation_index": generation_index,
        "response_names_by_arm": response_names,
        "selection_contexts_by_arm": selection_contexts}
    return key, public, key_id, request, packets, source_result


def test_oracle_closes_complete_generation_from_pinned_runner_packets(
        monkeypatch):
    bundle = _fixture_bundle(monkeypatch)
    key, public, key_id, request, packets, source_result = (
        _generation_close_fixture(bundle, monkeypatch))
    result = _process_binary_generation_close(request=request, bundle=bundle,
        key=key, signing_key_id=key_id,
        read_response=lambda *, arm_condition, response_name:
            packets[(arm_condition, response_name)],
        read_source_close_result=lambda *, result_name: source_result)

    assert result["action"] == "binary_generation_close"
    assert result["selector_history_validated"] is True
    assert result["complete_process_costs_validated"] is False
    replay_verification = verify_binary_generation_selector_replay_attestation(
        attestation=result["selector_replay_attestation"],
        selector_replay_by_arm=result["selector_replay_by_arm"],
        target_outcome_records_by_arm=result[
            "target_outcome_records_by_arm"],
        close_packet=result["close_packet"],
        freeze_digest=request["freeze_digest"], generation_index=0,
        signing_key_id=key_id, public_key=public)
    assert replay_verification["selector_history_validated"] is True
    assert set(result["selector_replay_by_arm"]) == set(ARMS)
    assert all(len(rows) == 6 for rows in
        result["selector_replay_by_arm"].values())
    assert all(len(rows) == 6 for rows in
        result["target_outcome_records_by_arm"].values())
    assert replay_verification["outcome_record_count"] == 24
    close = result["close_packet"]
    for arm, task_names in request["response_names_by_arm"].items():
        for task_digest, response_name in task_names.items():
            runner_packet = packets[(arm, response_name)]
            assert close["close_receipt"][
                "policy_selection_receipt_digests_by_arm"][arm][task_digest] == (
                    runner_packet["policy_selection_receipt_digest"])
            assert close["close_receipt"][
                "selected_query_policy_ids_by_arm"][arm][task_digest] == (
                    runner_packet["session"]["selected_query_policy_id"])
            assert close["close_receipt"][
                "acquisition_receipt_digests_by_arm"][arm][task_digest] == (
                    runner_packet["acquisition_receipt"]["acquisition_digest"])
    verified = verify_baseline_generation_close(close_packet=close,
        cohort_digest=close["close_receipt"]["cohort_digest"],
        protocol_digest=bundle["freeze"]["protocol_digest"],
        scorer_software_digest=bundle["freeze"]["scorer_software_digest"],
        signing_key_id=key_id, public_key=public)
    assert verified["generation_close_attestation_verified"] is True
    assert all(close["close_receipt"]["qualified_task_count_by_arm"][arm]
        == 6 for arm in ARMS)


def test_generation_one_replays_only_attested_cumulative_outcomes(
        monkeypatch):
    bundle = _fixture_bundle(monkeypatch)
    key, public, key_id, request0, packets0, source_result = (
        _generation_close_fixture(bundle, monkeypatch))
    result0 = _process_binary_generation_close(request=request0, bundle=bundle,
        key=key, signing_key_id=key_id,
        read_response=lambda *, arm_condition, response_name:
            packets0[(arm_condition, response_name)],
        read_source_close_result=lambda *, result_name: source_result)

    key1, _, key_id1, request1, packets1, _ = _generation_close_fixture(
        bundle, monkeypatch, generation_index=1,
        prior_generation_result=result0, key=key)
    assert key1 is key and key_id1 == key_id
    result1 = _process_binary_generation_close(request=request1, bundle=bundle,
        key=key, signing_key_id=key_id,
        read_response=lambda *, arm_condition, response_name:
            packets1[(arm_condition, response_name)],
        read_source_close_result=lambda *, result_name: source_result,
        read_generation_result=lambda *, result_name: result0)

    assert result1["generation_index"] == 1
    cumulative = result1["selector_replay_by_arm"]["cumulative-relevant"]
    static = result1["selector_replay_by_arm"]["static-relevant"]
    irrelevant = result1["selector_replay_by_arm"]["irrelevant-history"]
    assert len(cumulative) == len(static) == len(irrelevant) == 6
    assert {row["history_records_scanned"] for row in cumulative.values()} == {34}
    assert {row["matching_history_record_count"]
        for row in cumulative.values()} == {34}
    assert {row["history_records_scanned"] for row in static.values()} == {28}
    assert {row["matching_history_record_count"]
        for row in static.values()} == {28}
    assert {row["matching_history_record_count"]
        for row in irrelevant.values()} == {0}
    expected_prior = [result0["close_packet"]["close_receipt"]["close_digest"]]
    assert all(row["prior_generation_close_digests"] == expected_prior
        for row in cumulative.values())
    verified = verify_binary_generation_selector_replay_attestation(
        attestation=result1["selector_replay_attestation"],
        selector_replay_by_arm=result1["selector_replay_by_arm"],
        target_outcome_records_by_arm=result1[
            "target_outcome_records_by_arm"],
        close_packet=result1["close_packet"],
        freeze_digest=request1["freeze_digest"], generation_index=1,
        signing_key_id=key_id, public_key=public)
    assert verified["selector_history_validated"] is True

    task = bundle["target_cohort"]["tasks"][6]
    task_digest = boolean_procedure_task_digest(task=task)
    selection_request = {"schema_version":
            "sentientos.binary_policy_history_baseline_oracle_request:v1",
        "action": "binary_history_policy_selection",
        "freeze_digest": request1["freeze_digest"],
        "task_digest": task_digest,
        "history_condition": "cumulative-relevant",
        "source_close_result_name": "cycle-score-source.result.json",
        "generation_index": 1,
        "prior_generation_result_names": [
            "cycle-score-generation-0.result.json"]}
    selected = _process_binary_history_policy_selection(
        request=selection_request, bundle=bundle, key=key,
        signing_key_id=key_id,
        read_source_close_result=lambda *, result_name: source_result,
        read_generation_result=lambda *, result_name: result0)
    assert selected["selection_receipt"]["selection_receipt_digest"] == (
        cumulative[task_digest]["selection_receipt_digest"])

    candidates = [row for row in bundle["candidate_archive"]["candidates"]
        if row["task_family_id"] == task["task_family_id"]]
    probes = [{"probe_id": row["probe_id"], "input": row["input"]}
        for row in task["probe_rows"] if row.get("role") == "acquisition"]
    policy_id = selected["selection_receipt"]["selected_strategy_id"]
    query = select_binary_output_match_query(candidates=candidates,
        probe_pool=probes, query_policy_id=policy_id)
    feedback = _process_binary_history_feedback(request={
        "schema_version":
            "sentientos.binary_policy_history_baseline_oracle_request:v1",
        "action": "binary_history_feedback",
        "freeze_digest": request1["freeze_digest"],
        "task_digest": task_digest,
        "task_family_id": task["task_family_id"],
        "selected_query_policy_id": policy_id,
        "policy_selection_receipt_digest": selected["selection_receipt"][
            "selection_receipt_digest"],
        "sequence_index": 0, "query": query,
        "history_condition": "cumulative-relevant",
        "source_close_result_name": "cycle-score-source.result.json",
        "generation_index": 1,
        "prior_generation_result_names": [
            "cycle-score-generation-0.result.json"]},
        bundle=bundle, key=key, signing_key_id=key_id,
        read_source_close_result=lambda *, result_name: source_result,
        read_generation_result=lambda *, result_name: result0)
    assert feedback["prior_generation_close_digests"] == expected_prior


def test_generation_one_rejects_tampered_prior_result(monkeypatch):
    bundle = _fixture_bundle(monkeypatch)
    key, _, key_id, request0, packets0, source_result = (
        _generation_close_fixture(bundle, monkeypatch))
    result0 = _process_binary_generation_close(request=request0, bundle=bundle,
        key=key, signing_key_id=key_id,
        read_response=lambda *, arm_condition, response_name:
            packets0[(arm_condition, response_name)],
        read_source_close_result=lambda *, result_name: source_result)
    _, _, _, request1, packets1, _ = _generation_close_fixture(bundle,
        monkeypatch, generation_index=1, prior_generation_result=result0,
        key=key)
    result0["packet_digest"] = "sha256:" + "0" * 64
    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_binary_generation_history_result_invalid"):
        _process_binary_generation_close(request=request1, bundle=bundle,
            key=key, signing_key_id=key_id,
            read_response=lambda *, arm_condition, response_name:
                packets1[(arm_condition, response_name)],
            read_source_close_result=lambda *, result_name: source_result,
            read_generation_result=lambda *, result_name: result0)


def test_generation_selector_attestation_rejects_changed_replay_map(
        monkeypatch):
    bundle = _fixture_bundle(monkeypatch)
    key, public, key_id, request, packets, source_result = (
        _generation_close_fixture(bundle, monkeypatch))
    result = _process_binary_generation_close(request=request, bundle=bundle,
        key=key, signing_key_id=key_id,
        read_response=lambda *, arm_condition, response_name:
            packets[(arm_condition, response_name)],
        read_source_close_result=lambda *, result_name: source_result)
    replay = json.loads(json.dumps(result["selector_replay_by_arm"]))
    task_digest = next(iter(replay["static-relevant"]))
    replay["static-relevant"][task_digest]["selection_work_units"] += 1
    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_binary_generation_selector_attestation_invalid"):
        verify_binary_generation_selector_replay_attestation(
            attestation=result["selector_replay_attestation"],
            selector_replay_by_arm=replay,
            target_outcome_records_by_arm=result[
                "target_outcome_records_by_arm"],
            close_packet=result["close_packet"],
            freeze_digest=request["freeze_digest"], generation_index=0,
            signing_key_id=key_id, public_key=public)
    outcomes = json.loads(json.dumps(result[
        "target_outcome_records_by_arm"]))
    record = next(iter(outcomes["static-relevant"].values()))
    record["feedback_label_count"] += 1
    record["record_digest"] = _digest({name: value
        for name, value in record.items() if name != "record_digest"})
    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_binary_generation_selector_attestation_invalid"):
        verify_binary_generation_selector_replay_attestation(
            attestation=result["selector_replay_attestation"],
            selector_replay_by_arm=result["selector_replay_by_arm"],
            target_outcome_records_by_arm=outcomes,
            close_packet=result["close_packet"],
            freeze_digest=request["freeze_digest"], generation_index=0,
            signing_key_id=key_id, public_key=public)


def test_generation_close_rejects_arm_history_context_mismatch(
        monkeypatch):
    bundle = _fixture_bundle(monkeypatch)
    key, _, key_id, request, packets, source_result = (
        _generation_close_fixture(bundle, monkeypatch))
    request["selection_contexts_by_arm"]["static-relevant"][
        "history_condition"] = "irrelevant-history"
    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_binary_generation_selection_context_invalid"):
        _process_binary_generation_close(request=request, bundle=bundle,
            key=key, signing_key_id=key_id,
            read_response=lambda *, arm_condition, response_name:
                packets[(arm_condition, response_name)],
            read_source_close_result=lambda *, result_name: source_result)


def test_generation_close_rejects_missing_prior_cumulative_result(
        monkeypatch):
    bundle = _fixture_bundle(monkeypatch)
    key, _, key_id, request, packets, _ = (
        _generation_close_fixture(bundle, monkeypatch))
    request["generation_index"] = 1
    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_binary_generation_history_prefix_invalid"):
        _process_binary_generation_close(request=request, bundle=bundle,
            key=key, signing_key_id=key_id,
            read_response=lambda *, arm_condition, response_name:
                packets[(arm_condition, response_name)])


def test_oracle_rejects_generation_roster_with_missing_task(monkeypatch):
    bundle = _fixture_bundle(monkeypatch)
    key, _, key_id, request, packets, source_result = (
        _generation_close_fixture(bundle, monkeypatch))
    request["response_names_by_arm"][ARMS[0]].pop(next(iter(
        request["response_names_by_arm"][ARMS[0]])))
    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_binary_generation_roster_invalid"):
        _process_binary_generation_close(request=request, bundle=bundle,
            key=key, signing_key_id=key_id,
            read_response=lambda *, arm_condition, response_name:
                packets[(arm_condition, response_name)],
            read_source_close_result=lambda *, result_name: source_result)


def test_oracle_rejects_tampered_runner_packet(monkeypatch):
    bundle = _fixture_bundle(monkeypatch)
    key, _, key_id, request, packets, source_result = (
        _generation_close_fixture(bundle, monkeypatch))
    arm = ARMS[0]
    response_name = next(iter(request["response_names_by_arm"][arm].values()))
    packets[(arm, response_name)]["status"] = "abstained"
    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_binary_generation_runner_packet_invalid"):
        _process_binary_generation_close(request=request, bundle=bundle,
            key=key, signing_key_id=key_id,
            read_response=lambda *, arm_condition, response_name:
                packets[(arm_condition, response_name)],
            read_source_close_result=lambda *, result_name: source_result)


def test_oracle_rejects_rehashed_receipt_with_wrong_task_family(monkeypatch):
    bundle = _fixture_bundle(monkeypatch)
    key, _, key_id, request, packets, source_result = (
        _generation_close_fixture(bundle, monkeypatch))
    arm = ARMS[0]
    response_name = next(iter(request["response_names_by_arm"][arm].values()))
    packet = packets[(arm, response_name)]
    packet["acquisition_receipt"]["task_family_id"] = "unrelated-family"
    receipt_semantic = {name: value for name, value in
        packet["acquisition_receipt"].items() if name != "acquisition_digest"}
    packet["acquisition_receipt"]["acquisition_digest"] = _digest(
        receipt_semantic)
    packet_semantic = {name: value for name, value in packet.items()
        if name != "packet_digest"}
    packet["packet_digest"] = _digest(packet_semantic)

    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_binary_generation_runner_packet_invalid"):
        _process_binary_generation_close(request=request, bundle=bundle,
            key=key, signing_key_id=key_id,
            read_response=lambda *, arm_condition, response_name:
                packets[(arm_condition, response_name)],
            read_source_close_result=lambda *, result_name: source_result)


def _source_close_fixture(monkeypatch, bundle=None, key=None):
    bundle = bundle or _fixture_bundle(monkeypatch)
    key = key or Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(serialization.Encoding.Raw,
        serialization.PublicFormat.Raw)
    key_id = "cycle-oracle-" + hashlib.sha256(public).hexdigest()[:16]
    bundle["freeze"]["signing_key_id"] = key_id
    freeze_semantic = {name: value for name, value in bundle["freeze"].items()
        if name != "freeze_digest"}
    bundle["freeze"]["freeze_digest"] = _digest(freeze_semantic)
    freeze_digest = bundle["freeze"]["freeze_digest"]
    policies = (QUERY_POLICY_MAX_ENTROPY, QUERY_POLICY_FIRST_SPLIT)
    response_names = {policy: {} for policy in policies}
    packets = {}
    for task_index, task in enumerate(bundle["source_roster"]["tasks"]):
        task_digest = boolean_procedure_task_digest(task=task)
        candidates = [candidate for candidate in
            bundle["candidate_archive"]["candidates"]
            if candidate["task_family_id"] == task["task_family_id"]]
        retained = next(candidate for candidate in candidates
            if candidate["program"] == task["program"])
        probes = [{"probe_id": row["probe_id"], "input": row["input"]}
            for row in task["probe_rows"] if row["role"] == "acquisition"]
        for policy_index, policy in enumerate(policies):
            selection, _, _, _ = build_binary_policy_history_empty_history_selection(
                candidates=candidates, acquisition_probe_pool=probes,
                task=task, freeze_digest=freeze_digest,
                default_strategy_id=policy)
            response_names[policy][task_digest] = (
                f"source-p{policy_index}-t{task_index}.response.json")
            response = {"schema_version": PROGRAM_RESPONSE_SCHEMA,
                "task_digest": task_digest, "status": "candidate",
                "candidate_program": task["program"]}
            archive_digest = binary_policy_procedure_archive_digest(candidates)
            session_semantic = {"schema_version":
                    "sentientos.binary_policy_history_task_acquisition_session:v1",
                "task_digest": task_digest,
                "task_family_id": task["task_family_id"],
                "procedure_archive_digest": archive_digest,
                "policy_selection_receipt_digest": selection[
                    "selection_receipt_digest"],
                "selected_query_policy_id": policy,
                "initial_candidate_count": len(candidates),
                "current_candidates": [retained],
                "remaining_probe_pool": [], "feedback_records": [],
                "seen_evidence_ids": [],
                "query_selection_program_probe_evaluations": 0,
                "feedback_filter_program_evaluations": 0,
                "feedback_label_limit": 8, "status": "candidate",
                "pending_query": None, "response": response}
            session = {**session_semantic,
                "session_digest": _digest(session_semantic)}
            receipt_semantic = {"schema_version":
                    "sentientos.binary_policy_history_task_acquisition:v1",
                "task_digest": task_digest,
                "task_family_id": task["task_family_id"],
                "procedure_archive_digest": archive_digest,
                "policy_selection_receipt_digest": selection[
                    "selection_receipt_digest"],
                "selected_query_policy_id": policy,
                "initial_candidate_count": len(candidates),
                "final_candidate_count": 1, "feedback_label_count": 0,
                "query_selection_program_probe_evaluations": 0,
                "feedback_filter_program_evaluations": 0,
                "remaining_probe_count": 0, "feedback_records": [],
                "response_digest": _digest(response),
                "candidate_program_digest": _digest(task["program"]),
                "qualification_performed": False,
                "heldout_answers_accessed": False,
                "target_output_values_accessed": False,
                "persistent_write_performed": False, "authority": False}
            receipt = {**receipt_semantic,
                "acquisition_digest": _digest(receipt_semantic)}
            semantic_packet = {"schema_version":
                    "sentientos.binary_policy_history_runner_output:v1",
                "action": "advance", "arm_condition": "no-history",
                "task_digest": task_digest,
                "protocol_digest": bundle["freeze"]["protocol_digest"],
                "scorer_software_digest": bundle["freeze"][
                    "scorer_software_digest"],
                "signing_key_id": key_id,
                "policy_selection_receipt_digest": selection[
                    "selection_receipt_digest"],
                "status": "candidate", "session": session,
                "feedback_request": None, "response": response,
                "acquisition_receipt": receipt,
                "target_output_value_accessed": False, "authority": False}
            name = response_names[policy][task_digest]
            packets[name] = {**semantic_packet,
                "packet_digest": _digest(semantic_packet)}
    request = {"schema_version":
            "sentientos.binary_policy_history_baseline_oracle_request:v1",
        "action": "binary_source_close", "freeze_digest": freeze_digest,
        "response_names_by_policy": response_names}
    return bundle, key, public, key_id, request, packets


def test_oracle_closes_paired_source_roster_and_signs_score(monkeypatch):
    bundle, key, public, key_id, request, packets = (
        _source_close_fixture(monkeypatch))
    result = _process_binary_source_close(request=request, bundle=bundle,
        key=key, signing_key_id=key_id,
        read_response=lambda *, arm_condition, response_name: packets[
            response_name])

    assert result["action"] == "binary_source_close"
    assert result["selector_history_validated"] is True
    assert result["complete_process_costs_validated"] is False
    close_packet = result["close_packet"]
    verified = verify_binary_policy_history_source_close(
        close_packet=close_packet, source_roster=bundle["source_roster"],
        freeze_digest=request["freeze_digest"],
        protocol_digest=bundle["freeze"]["protocol_digest"],
        scorer_software_digest=bundle["freeze"]["scorer_software_digest"],
        signing_key_id=key_id, public_key=public)
    assert verified["paired_policy_outcomes_verified"] is True
    assert verified["qualified_score_attestations_verified"] is True


def test_oracle_rejects_source_close_with_changed_runner_selection(monkeypatch):
    bundle, key, _, key_id, request, packets = (
        _source_close_fixture(monkeypatch))
    policy = QUERY_POLICY_FIRST_SPLIT
    task_digest = next(iter(request["response_names_by_policy"][policy]))
    name = request["response_names_by_policy"][policy][task_digest]
    packet = packets[name]
    packet["policy_selection_receipt_digest"] = "sha256:" + "f" * 64
    packet_semantic = {field: value for field, value in packet.items()
        if field != "packet_digest"}
    packet["packet_digest"] = _digest(packet_semantic)

    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_binary_source_runner_packet_invalid"):
        _process_binary_source_close(request=request, bundle=bundle,
            key=key, signing_key_id=key_id,
            read_response=lambda *, arm_condition, response_name: packets[
                response_name])


def _closed_source_fixture(monkeypatch):
    bundle, key, public, key_id, request, packets = _source_close_fixture(
        monkeypatch)
    result = _process_binary_source_close(request=request, bundle=bundle,
        key=key, signing_key_id=key_id,
        read_response=lambda *, arm_condition, response_name: packets[
            response_name])
    return bundle, key, public, key_id, result


def _history_selection_request(bundle, condition,
        result_name="cycle-score-source.result.json"):
    task = bundle["target_cohort"]["tasks"][0]
    return {"schema_version":
            "sentientos.binary_policy_history_baseline_oracle_request:v1",
        "action": "binary_history_policy_selection",
        "freeze_digest": bundle["freeze"]["freeze_digest"],
        "task_digest": boolean_procedure_task_digest(task=task),
        "history_condition": condition,
        "source_close_result_name": result_name}


@pytest.mark.parametrize(("condition", "expected_matches"), [
    ("static-relevant", 28), ("irrelevant-history", 0)])
def test_oracle_replays_source_history_under_frozen_archive_scope(
        monkeypatch, condition, expected_matches):
    bundle, key, _, key_id, result = _closed_source_fixture(monkeypatch)
    request = _history_selection_request(bundle, condition)
    packet = _process_binary_history_policy_selection(request=request,
        bundle=bundle, key=key, signing_key_id=key_id,
        read_source_close_result=lambda *, result_name: result)

    assert packet["action"] == "binary_history_policy_selection"
    assert packet["source_close_digest"] == result["close_packet"][
        "close_receipt"]["source_close_digest"]
    assert packet["selection_receipt"]["history_records_scanned"] == 28
    assert packet["selection_receipt"]["history_selection_record"][
        "matching_history_record_count"] == expected_matches
    assert packet["answer_values_revealed"] is False
    assert packet["authority"] is False
    assert '"target_output":' not in json.dumps(packet)


def test_oracle_rejects_tampered_source_close_before_history_selection(
        monkeypatch):
    bundle, key, _, key_id, result = _closed_source_fixture(monkeypatch)
    result["packet_digest"] = "sha256:" + "f" * 64
    request = _history_selection_request(bundle, "static-relevant")

    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_binary_history_source_result_invalid"):
        _process_binary_history_policy_selection(request=request,
            bundle=bundle, key=key, signing_key_id=key_id,
            read_source_close_result=lambda *, result_name: result)


def test_history_feedback_replays_the_same_source_selection(monkeypatch):
    bundle, key, _, key_id, result = _closed_source_fixture(monkeypatch)
    selection_request = _history_selection_request(bundle, "static-relevant")
    selected = _process_binary_history_policy_selection(
        request=selection_request, bundle=bundle, key=key,
        signing_key_id=key_id,
        read_source_close_result=lambda *, result_name: result)
    task = bundle["target_cohort"]["tasks"][0]
    candidates = [row for row in bundle["candidate_archive"]["candidates"]
        if row["task_family_id"] == task["task_family_id"]]
    probes = [{"probe_id": row["probe_id"], "input": row["input"]}
        for row in task["probe_rows"] if row["role"] == "acquisition"]
    policy_id = selected["selection_receipt"]["selected_strategy_id"]
    query = select_binary_output_match_query(candidates=candidates,
        probe_pool=probes, query_policy_id=policy_id)
    request = {"schema_version":
            "sentientos.binary_policy_history_baseline_oracle_request:v1",
        "action": "binary_history_feedback",
        "freeze_digest": bundle["freeze"]["freeze_digest"],
        "task_digest": selection_request["task_digest"],
        "task_family_id": task["task_family_id"],
        "selected_query_policy_id": policy_id,
        "policy_selection_receipt_digest": selected["selection_receipt"][
            "selection_receipt_digest"],
        "sequence_index": 0, "query": query,
        "history_condition": "static-relevant",
        "source_close_result_name": "cycle-score-source.result.json"}

    feedback = _process_binary_history_feedback(request=request, bundle=bundle,
        key=key, signing_key_id=key_id,
        read_source_close_result=lambda *, result_name: result)

    assert feedback["history_condition"] == "static-relevant"
    assert feedback["source_close_digest"] == selected["source_close_digest"]
    assert feedback["feedback_packet"]["raw_target_output_released"] is False


def test_cumulative_selection_stays_fail_closed_until_generation_history(
        monkeypatch):
    bundle, key, _, key_id, result = _closed_source_fixture(monkeypatch)
    request = _history_selection_request(bundle, "cumulative-history")

    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_binary_history_selection_request_invalid"):
        _process_binary_history_policy_selection(request=request, bundle=bundle,
            key=key, signing_key_id=key_id,
            read_source_close_result=lambda *, result_name: result)
