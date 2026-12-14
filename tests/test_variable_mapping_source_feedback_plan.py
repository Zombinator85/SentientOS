from __future__ import annotations

from pathlib import Path

import pytest

import scripts.prepare_variable_mapping_source_task as planner
import scripts.preflight_resident_historical_examples_pair as preflight
from sentientos.config import GenerationConfig, ModelCandidate, ModelConfig
from sentientos.local_model import (
    candidate_configuration_digest_from_payload,
    candidate_configuration_payload,
)
from sentientos.local_model_authority import stream_sha256
from sentientos.rootless_experimental_ollama_epistemic_session import (
    ROOTLESS_DEVELOPMENTAL_MAX_NEW_TOKENS,
    _rootless_ollama_model_options,
)

pytestmark = pytest.mark.no_legacy_skip


def test_source_plan_configuration_matches_resident_developmental_session(
        tmp_path: Path) -> None:
    manifest = tmp_path / "model.manifest"
    manifest.write_bytes(b"pinned model manifest")
    model_name = "hf.co/bartowski/NousResearch_Hermes-4-14B-GGUF:Q4_K_M"
    manifest_digest, _manifest_size = stream_sha256(manifest)
    planned_digest = planner.active_model_configuration_digest(
        model_name=model_name, manifest_path=manifest,
        manifest_digest=manifest_digest, gpu_layers=32,
        backend_seed=planner.ROOTLESS_EXPERIMENTAL_OLLAMA_BACKEND_SEED)

    options = _rootless_ollama_model_options(model_name=model_name,
        manifest_digest=manifest_digest, gpu_layers=32)
    candidate = ModelCandidate(manifest, "ollama", model_name, options)
    runtime_config = ModelConfig([candidate], default_engine="ollama",
        max_context_tokens=8192,
        generation=GenerationConfig(
            max_new_tokens=ROOTLESS_DEVELOPMENTAL_MAX_NEW_TOKENS,
            temperature=0, top_p=1))
    runtime_digest = candidate_configuration_digest_from_payload(
        candidate_configuration_payload(candidate, runtime_config, "ollama"))

    assert planned_digest == runtime_digest


def _fixture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    private = tmp_path / "private"
    private.mkdir(mode=0o700)
    private.chmod(0o700)
    key_path = private / "roster.key"
    key_path.write_text("a" * 64, encoding="ascii")
    key_path.chmod(0o600)
    roster_path = private / "roster.json"
    roster_path.write_text("{}", encoding="utf-8")
    roster_path.chmod(0o600)
    key = "a" * 64
    nonces = [f"{index:064x}" for index in range(1, 5)]
    roster = {
        "schema_version": "sentientos.variable_mapping_application_roster:v3",
        "roster_seed": 17,
        "roster_digest": "sha256:" + "b" * 64,
        "pairs": [{
            "pair_id": "variable-mapping-01",
            "multiplier": 2,
            "offset": 1,
            "support_inputs_by_run": [list(range(1, 15)),
                list(range(15, 29)), list(range(29, 43))],
            "probe_inputs": list(range(100, 112)),
            "task_commitment_nonces": nonces,
        }],
    }
    monkeypatch.setattr(planner, "_read_private_variable_mapping_key",
        lambda _path: (key, "c" * 64))
    monkeypatch.setattr(planner, "_read_private_variable_mapping_roster",
        lambda _path: roster)
    monkeypatch.setattr(planner, "verify_variable_mapping_application_roster",
        lambda *_args, **_kwargs: {"roster_digest": roster["roster_digest"]})
    monkeypatch.setattr(planner, "active_model_configuration_digest",
        lambda **_kwargs: "d" * 64)
    manifest = private / "model.manifest"
    manifest.write_bytes(b"manifest")
    manifest.chmod(0o600)
    return private, roster_path, key_path, manifest


def test_feedback_source_plan_round_trips_with_feedback_only_on_source_task(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    private, roster, key, manifest = _fixture(tmp_path, monkeypatch)
    plan_path = private / "source-plan.json"
    receipt = planner.prepare_source_task_plan(
        roster_path=roster, key_path=key, roster_seed=17,
        pair_id="variable-mapping-01", source_run_index=1,
        output_path=plan_path, model_name="pinned-hermes",
        model_manifest_path=manifest,
        backend_seed=planner.ROOTLESS_EXPERIMENTAL_OLLAMA_BACKEND_SEED,
        gpu_layers=32, bind_recurrence_context=True,
        source_evaluator_feedback=True)

    plan, source_task = planner.load_verified_source_task_plan(
        plan_path=plan_path, roster_path=roster, key_path=key)
    all_tasks = planner.variable_mapping_application_task_set(
        multiplier=2, offset=1,
        support_inputs_by_run=(tuple(range(1, 15)), tuple(range(15, 29)),
            tuple(range(29, 43))),
        probe_inputs=tuple(range(100, 112)),
        commitment_nonces=tuple(f"{index:064x}" for index in range(1, 5)),
        protocol_version=3, family_contract_version=7,
        recurrence_context_id=planner._source_recurrence_context_id(
            key="a" * 64, roster_seed=17,
            pair_id="variable-mapping-01"),
        recurrence_context_status="stable", source_evaluator_feedback=True)
    assert receipt["schema_version"] == (
        "sentientos.variable_mapping_source_task_plan_receipt:v4")
    assert plan["schema_version"] == planner.PLAN_SCHEMA_V5
    assert receipt["plan_digest"] == plan["plan_digest"]
    assert source_task == all_tasks[0]
    assert source_task.specification()["source_evaluator_feedback_policy"] == (
        "deterministic_source_evaluator_feedback_after_attempt:v1")
    assert "source_evaluator_feedback_policy" not in all_tasks[-1].specification()


def test_feedback_plan_option_requires_context_bound_source_tasks(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    private, roster, key, manifest = _fixture(tmp_path, monkeypatch)
    with pytest.raises(ValueError,
            match="variable_mapping_source_feedback_profile_invalid"):
        planner.prepare_source_task_plan(
            roster_path=roster, key_path=key, roster_seed=17,
            pair_id="variable-mapping-01", source_run_index=1,
            output_path=private / "invalid-plan.json",
            model_name="pinned-hermes", model_manifest_path=manifest,
            backend_seed=planner.ROOTLESS_EXPERIMENTAL_OLLAMA_BACKEND_SEED,
            gpu_layers=32, source_evaluator_feedback=True)


def test_preflight_rebuilds_feedback_sources_under_stable_context(
        monkeypatch: pytest.MonkeyPatch):
    key = "a" * 64
    input_runs = [list(range(1, 15)), list(range(15, 29)),
        list(range(29, 43))]
    output_runs = [[2 * value + 1 for value in run]
        for run in input_runs]
    roster = {
        "schema_version": "sentientos.variable_mapping_application_roster:v3",
        "pairs": [{
            "pair_id": "variable-mapping-01",
            "multiplier": 2,
            "offset": 1,
            "support_inputs_by_run": input_runs,
            "support_outputs_by_run": output_runs,
            "probe_inputs": list(range(100, 112)),
            "task_commitment_nonces": [f"{index:064x}"
                for index in range(1, 5)],
        }],
    }
    monkeypatch.setattr(preflight, "verify_variable_mapping_application_roster",
        lambda *_args, **_kwargs: {"roster_digest": "sha256:" + "b" * 64})
    task, feedback, _nonces, _roster_digest, source_digests, _run_indices = (
        preflight._variable_mapping_task_bindings(master_key=key,
            roster=roster, roster_seed=17,
            pair_id="variable-mapping-01", response_contract_version=1,
            source_evaluator_feedback=True))
    assert task.family_contract_version == 7
    assert task.recurrence_context_status == "stable"
    assert len(feedback) == len(source_digests) == 3
    assert all(len(run) == 14 for run in feedback)
    assert task.specification().get("source_evaluator_feedback_policy") is None
    assert feedback[0][0] == (1, 3)


def test_feedback_preflight_uses_raw_history_pair_not_rule_instruction_ablation(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    key = "a" * 64
    input_runs = [list(range(1, 15)), list(range(15, 29)),
        list(range(29, 43))]
    roster = {
        "schema_version": "sentientos.variable_mapping_application_roster:v3",
        "pairs": [{
            "pair_id": "variable-mapping-01",
            "multiplier": 2,
            "offset": 1,
            "support_inputs_by_run": input_runs,
            "support_outputs_by_run": [[2 * value + 1 for value in run]
                for run in input_runs],
            "probe_inputs": list(range(100, 112)),
            "task_commitment_nonces": [f"{index:064x}"
                for index in range(1, 5)],
        }],
    }
    monkeypatch.setattr(preflight, "_read_private_variable_mapping_key",
        lambda _path: (key, "c" * 64))
    monkeypatch.setattr(preflight, "_read_private_variable_mapping_roster",
        lambda _path: roster)
    monkeypatch.setattr(preflight, "verify_variable_mapping_application_roster",
        lambda *_args, **_kwargs: {"roster_digest": "sha256:" + "b" * 64})
    captured = []
    monkeypatch.setattr(preflight, "build_preflight",
        lambda **kwargs: captured.append(kwargs) or kwargs)
    common = {
        "cycle_root": tmp_path,
        "seed": 42,
        "journal_root": tmp_path / "journal",
        "roster_file": tmp_path / "roster.json",
        "task_commitment_key_file": tmp_path / "roster.key",
        "roster_seed": 17,
        "pair_id": "variable-mapping-01",
        "history_record_allowlist_file": tmp_path / "history.json",
    }

    result = preflight.build_variable_mapping_application_preflight(
        **common, source_evaluator_feedback=True)
    assert result == captured[-1]
    assert result["ablation_target"] == "raw_examples"
    assert result["prompt_preview_only"] is False
    assert result["expected_correct_support_examples_by_run"] is None
    assert len(result["expected_source_feedback_examples_by_run"]) == 3
    assert result["expected_support_source_task_digests"] is not None

    preflight.build_variable_mapping_application_preflight(**common)
    assert captured[-1]["ablation_target"] == \
        "correct_subset_application_instruction"
    assert captured[-1]["prompt_preview_only"] is True
