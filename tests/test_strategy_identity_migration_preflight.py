from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from scripts import verify_resident_strategy_inclusion_preflight as verifier
from scripts import run_rootless_ollama_embodied_cognition_cycle as runner
from sentientos.local_model import (
    ActiveModelIdentity,
    GenerationConfig,
    ModelCandidate,
    ModelConfig,
    candidate_artifact_identity,
    candidate_configuration_digest,
    candidate_configuration_payload,
    legacy_candidate_artifact_identity,
)
from work.ollama_identity_migration import (
    RUNTIME_CONFIGURATION_MIGRATION_SCHEMA,
    build_migration,
)


@pytest.mark.no_legacy_skip
def test_strategy_preflight_reverifies_v7_identity_migration(tmp_path,
        monkeypatch):
    cycle_id = "rootless-cognition-cycle-00000000000000000001"
    cycle_root = (tmp_path / "sentientos-data" / "rootless-experimental" /
        "developmental-cognition-cycles" / cycle_id)
    receipts_root = cycle_root / "inference-custody" / "receipts"
    receipts_root.mkdir(parents=True)
    history_root = cycle_root / "resident-cognition" / "history"
    history_root.mkdir(parents=True)

    manifest_payload = {
        "schemaVersion": 2,
        "layers": [{
            "mediaType": "application/vnd.ollama.image.model",
            "digest": "sha256:" + "7" * 64,
            "size": 9001,
        }],
    }
    source_manifest = tmp_path / "source-manifest.json"
    target_manifest = tmp_path / "target-manifest.json"
    manifest_raw = json.dumps(manifest_payload, separators=(",", ":"))
    source_manifest.write_text(manifest_raw, encoding="utf-8")
    target_manifest.write_text(manifest_raw, encoding="utf-8")

    options = {"model": "test:identity", "seed": 42}
    source_candidate = ModelCandidate(source_manifest, "ollama",
        "test:identity", options)
    target_candidate = ModelCandidate(target_manifest, "ollama",
        "test:identity", options)
    source_config = ModelConfig([source_candidate], default_engine="ollama",
        max_context_tokens=4096, generation=GenerationConfig())
    target_config = ModelConfig([target_candidate], default_engine="ollama",
        max_context_tokens=4096, generation=GenerationConfig())

    def identity(candidate, config, artifact_identity):
        return ActiveModelIdentity(engine="ollama",
            resolved_artifact_path=artifact_identity[0],
            semantic_artifact_identity=artifact_identity[1],
            model_content_sha256=artifact_identity[2],
            artifact_size_bytes=artifact_identity[3],
            sidecar_metadata_digest=artifact_identity[4],
            configuration_digest=candidate_configuration_digest(candidate,
                config, "ollama"),
            candidate_index=0, posture="development_only", fallback=False).to_dict()

    source_identity = identity(source_candidate, source_config,
        legacy_candidate_artifact_identity(source_candidate, {}))
    target_identity = identity(target_candidate, target_config,
        candidate_artifact_identity(target_candidate, {}, "ollama"))
    source_configuration = candidate_configuration_payload(source_candidate,
        source_config, "ollama")
    target_configuration = candidate_configuration_payload(target_candidate,
        target_config, "ollama")
    source_receipt_id = "lmrec-0123456789abcdef01234567"
    source_receipt_digest = "a" * 64
    migration = build_migration(source_identity=source_identity,
        target_identity=target_identity, manifest_path=target_manifest,
        source_manifest_path=source_manifest,
        configuration_payload=source_configuration,
        target_configuration_payload=target_configuration,
        source_receipt_id=source_receipt_id,
        source_receipt_digest=source_receipt_digest,
        schema_version=RUNTIME_CONFIGURATION_MIGRATION_SCHEMA)

    task_digest = "sha256:" + "1" * 64
    expected_task_digest = task_digest
    private_plan_digest = "sha256:" + "2" * 64
    probes = [2, 5]
    multiplier, offset = 3, -1
    answer_key = {
        verifier._digest({
            "schema_version": "sentientos.objective_probe_binding:v1",
            "task_digest": task_digest,
            "probe_index": index,
            "probe_input": probe,
        }): multiplier * probe + offset
        for index, probe in enumerate(probes)
    }
    answer_key_digest = verifier._digest(answer_key)
    summary = {"relation_withheld": True,
        "supporting_answer_values_withheld": True}
    protocol = {
        "schema_version": "sentientos.strategy_inclusion_intervention_protocol:v7",
        "protocol_digest": "sha256:" + "3" * 64,
        "task_digest": task_digest,
        "private_task_plan_digest": private_plan_digest,
        "answer_key_digest": answer_key_digest,
        "probe_binding_digests": list(answer_key),
        "history_record_ids": ["history-record-1"],
        "history_record_digests": ["d" * 64],
        "history_set_digest": "sha256:" + "4" * 64,
        "strategy_digest": "sha256:" + "5" * 64,
        "strategy_evidence_summary": summary,
        "source_identity_migration_digest": migration["migration_digest"],
        "source_model_identity_digest": migration["source_identity_digest"],
        "target_model_identity_digest": migration["target_identity_digest"],
    }
    report = {
        "schema_version": "sentientos.resident_strategy_inclusion_cpu_preflight:v3",
        "cycle_root_id": cycle_root.name,
        "model_loaded": False,
        "model_invoked": False,
        "learning_established": False,
        "authority": False,
        "private_task_plan_persisted": True,
        "strategy_protocol_persisted": True,
        "strategy_pair_protocol": protocol,
        "protocol_digest": protocol["protocol_digest"],
        "task_digest": task_digest,
        "private_task_plan_digest": private_plan_digest,
        "answer_key_digest": answer_key_digest,
        "task_family_id": "test-family",
        "source_receipt_id": source_receipt_id,
        "source_receipt_digest": source_receipt_digest,
        "source_model_identity_digest": migration["source_identity_digest"],
        "target_model_identity_digest": migration["target_identity_digest"],
        "source_identity_migration": migration,
        "target_model_configuration_payload": target_configuration,
        "strategy_evidence_summary": summary,
    }
    report_path = tmp_path / "preflight.json"
    report_path.write_text(json.dumps(report), encoding="utf-8")
    (cycle_root / "cycle-result.json").write_text(json.dumps({
        "model_configuration_observation": {"payload": source_configuration},
    }), encoding="utf-8")
    (receipts_root / (source_receipt_id + ".json")).write_text(json.dumps({
        "receipt_id": source_receipt_id,
        "receipt_digest": source_receipt_digest,
        "request": {"active_model_identity": source_identity},
        "generation_config": {"timeout_seconds": 30,
            "max_input_chars": 8192},
    }), encoding="utf-8")

    task = SimpleNamespace(
        public_descriptor=lambda: {
            "task_digest": task_digest,
            "task_family_id": "test-family",
            "probe_inputs": probes,
        },
        specification=lambda: {
            "multiplier": multiplier,
            "offset": offset,
        },
    )

    class Store:
        def __init__(self, _root):
            pass

        def load_strategy_inclusion_protocol(self, _digest):
            return protocol

    class TaskJournal:
        def __init__(self, *, store):
            assert isinstance(store, Store)

        def load_private_task_plan(self, *, task_digest, task_plan_digest):
            assert task_digest == expected_task_digest
            assert task_plan_digest == private_plan_digest
            return task

    class History:
        def __init__(self, _root):
            pass

        def records(self):
            return [SimpleNamespace(record_id="history-record-1",
                record_digest="d" * 64)]

        def receipts(self):
            return [SimpleNamespace(record_id="history-record-1",
                record_digest="d" * 64)]

    monkeypatch.setattr(verifier, "DevelopmentalExperimentStore", Store)
    monkeypatch.setattr(verifier, "HistoricalExamplesPairJournal", TaskJournal)
    monkeypatch.setattr(verifier, "DevelopmentalHistoryStore", History)
    monkeypatch.setattr(verifier, "validate_receipt", lambda _receipt: (True, []))
    monkeypatch.setattr(verifier, "validate_strategy_inclusion_protocol",
        lambda **_kwargs: None)
    monkeypatch.setattr(runner, "workspace", tmp_path)
    monkeypatch.setattr(runner, "PREREGISTRATION_DIGEST",
        protocol["protocol_digest"].removeprefix("sha256:"))
    monkeypatch.setattr(runner, "DevelopmentalExperimentStore", Store)
    monkeypatch.setattr(runner, "HistoricalExamplesPairJournal", TaskJournal)
    monkeypatch.setattr(runner, "validate_receipt", lambda _receipt: (True, []))
    monkeypatch.setattr(runner, "validate_strategy_inclusion_protocol",
        lambda **_kwargs: None)
    monkeypatch.setenv(runner.STRATEGY_INCLUSION_PREVIEW_ENV,
        str(report_path))
    journal_root = tmp_path / "journal"
    journal_root.mkdir()
    monkeypatch.setenv(runner.STRATEGY_INCLUSION_JOURNAL_ENV,
        str(journal_root))
    monkeypatch.setenv("SENTIENTOS_ROOTLESS_PRIOR_HISTORY_ROOT",
        str(history_root))

    verified = verifier._verify_preflight(report_path=report_path,
        journal_root=journal_root, cycle_root=cycle_root)
    assert verified["source_identity_migration_verified"] is True
    assert verified["protocol_digest"] == protocol["protocol_digest"]
    execution = runner._load_strategy_inclusion_execution_context()
    assert execution["source_model_identity"]["resolved_artifact_path"] == str(
        source_manifest.resolve())
    assert execution["plan"]["target_model_identity_digest"] == migration[
        "target_identity_digest"]

    report["source_identity_migration"]["source_receipt_digest"] = "b" * 64
    report_path.write_text(json.dumps(report), encoding="utf-8")
    with pytest.raises(ValueError, match="ollama_identity_migration_digest_mismatch"):
        verifier._verify_preflight(report_path=report_path,
            journal_root=journal_root, cycle_root=cycle_root)
    with pytest.raises(runner.RootlessExperimentalError,
            match="strategy_inclusion_persisted_preflight_verification_failed"):
        runner._load_strategy_inclusion_execution_context()

    monkeypatch.setattr(verifier, "_verify_preflight", lambda **_kwargs: {
        "private_task_plan_reloaded": True,
        "strategy_protocol_reloaded": True,
        "answer_key_commitment_verified": True,
        "source_receipt_verified": True,
        "selected_history_records_verified": True,
    })
    with pytest.raises(runner.RootlessExperimentalError,
            match="strategy_inclusion_identity_migration_invalid"):
        runner._load_strategy_inclusion_execution_context()
