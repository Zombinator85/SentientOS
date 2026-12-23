#!/usr/bin/env python3
"""Build and verify a resident strategy-inclusion pair without model inference.

The owner runs against a private copy of one cycle's resident-cognition state.
An invocation adapter reconstructs request metadata from an existing local
receipt and fails closed if inference is attempted. The output contains only
protocol bindings and digests, never prompts or model outputs. Optional
actionability mode accepts two already-frozen v4 task plans, requires distinct
stable recurrence contexts with candidates available in the same copied
history. Contexts may use prior-score selection (manifest v1) or a prospective
fresh-pair selection bound to both private task-plan digests (manifest v2).
The preflight does not invoke a model or change the source task journal.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Mapping, NoReturn

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.codex_task_authority_admission import (
    RESIDENT_DEVELOPMENTAL_WRITEBACK,
    RESIDENT_DEVELOPMENTAL_WRITEBACK_DEFINITION,
)
from sentientos.developmental_model_replacement_experiment import (
    ROOTLESS_INTEGER_AFFINE_WIDE_TRANSFER_TASK_FAMILY,
    TASK_RESPONSE_CONTRACT_ACTIONABILITY_V4,
    rootless_integer_affine_transfer_task_pair,
)
from sentientos.developmental_history_intervention_experiment import (
    DevelopmentalExperimentStore,
)
from sentientos.governed_local_model_invocation import (
    GovernedLocalModelInvoker,
    LocalModelInvocationBudget,
    LocalModelInvocationRequest,
    validate_receipt,
)
from sentientos.local_model import ActiveModelIdentity
from sentientos.local_model import (
    GenerationConfig, ModelCandidate, ModelConfig,
    candidate_artifact_identity, candidate_configuration_digest,
    candidate_configuration_payload,
    legacy_candidate_artifact_identity,
)
from sentientos.rootless_experimental_ollama_epistemic_session import (
    ROOTLESS_DEVELOPMENTAL_MAX_NEW_TOKENS,
)
from sentientos.local_model_authority import (
    build_rootless_experimental_developmental_authority_map,
    digest_payload,
)
from sentientos.resident_developmental_cognition import (
    ResidentDevelopmentalCognitionConfig,
    ResidentDevelopmentalCognitionOwner,
)
from sentientos.resident_developmental_writeback import (
    ResidentDevelopmentalWritebackController,
)
from sentientos.runtime_admission import (
    AdmissionLedger,
    RuntimeAdmissionAuthority,
    RuntimeAdmissionVerifier,
)
from sentientos.world_state_board import WorldStateBoardBuilder, validate_snapshot
from work.strategy_preflight_publication import (
    StrategyPreflightPairError, publish_fresh_private_bytes,
    reserve_fresh_private_destination,
)
from work.strategy_inclusion_intervention import (
    _digest,
    prepare_strategy_inclusion_pair,
    validate_strategy_inclusion_protocol,
)
from work.historical_examples_intervention import HistoricalExamplesPairJournal
from work.ollama_identity_migration import build_migration
from work.ollama_identity_migration import (
    RUNTIME_CONFIGURATION_MIGRATION_SCHEMA,
)


class _NoInferenceInvoker:
    """Build governed request values from a receipt; never execute a request."""

    def __init__(self, request: Mapping[str, Any], *,
            identity_override: Mapping[str, Any] | None = None,
            request_builder: Any | None = None,
            authority_policy_digest: str | None = None,
            authority_map_digest: str | None = None) -> None:
        identity = (identity_override if identity_override is not None
            else request.get("active_model_identity"))
        if not isinstance(identity, Mapping) or not identity:
            raise ValueError("source_receipt_model_identity_missing")
        self._identity = dict(identity)
        self.model = SimpleNamespace(active_identity=ActiveModelIdentity(**identity))
        self.authority_map = SimpleNamespace(
            map_digest=(authority_map_digest
                or request.get("authority_map_digest")),
            policy_digest=(authority_policy_digest
                or request.get("authority_map_policy_digest")))
        self._model_id = request.get("model_id")
        self._model_artifact_digest = request.get("model_artifact_digest")
        self._request_builder = request_builder
        self.requests: list[LocalModelInvocationRequest] = []

    def observed_current_model_identity(self) -> Mapping[str, Any]:
        return dict(self._identity)

    def build_request(self, **kwargs: Any) -> LocalModelInvocationRequest:
        if self._request_builder is not None:
            request = self._request_builder.build_request(**kwargs)
            self.requests.append(request)
            return request
        purpose = kwargs["purpose"]
        prompt = kwargs["prompt"]
        caller = kwargs["caller"]
        correlation_id = kwargs["correlation_id"]
        lifecycle_phase = kwargs.get("lifecycle_phase", "runtime")
        expected_output_format = kwargs.get("expected_output_format", "text")
        budget = kwargs.get("budget")
        upstream_evidence = kwargs.get("upstream_evidence")
        linkage = kwargs.get("linkage")
        structured_output_schema = kwargs.get("structured_output_schema")
        if (not isinstance(self._model_id, str) or not self._model_id
                or not isinstance(self.authority_map.map_digest, str)
                or not self.authority_map.map_digest):
            raise ValueError("source_receipt_request_identity_invalid")
        request = LocalModelInvocationRequest(
            purpose=purpose, prompt=prompt, model_id=self._model_id,
            authority_map_digest=self.authority_map.map_digest,
            model_artifact_digest=self._model_artifact_digest,
            caller=caller, lifecycle_phase=lifecycle_phase,
            correlation_id=correlation_id,
            expected_output_format=expected_output_format,
            budget=budget or LocalModelInvocationBudget(),
            upstream_evidence=dict(upstream_evidence or {}),
            linkage=dict(linkage or {}),
            active_model_identity=dict(self._identity),
            authority_map_policy_digest=self.authority_map.policy_digest,
            structured_output_schema=(dict(structured_output_schema)
                if structured_output_schema is not None else None))
        self.requests.append(request)
        return request

    def invoke(self, *args: Any, **kwargs: Any) -> NoReturn:
        raise RuntimeError("cpu_strategy_preflight_forbids_model_inference")


class _LocalReceiptVerifier:
    """Read-only integrity verifier for receipts inside this rootless cycle."""

    def __init__(self, cycle_root: Path) -> None:
        self._root = cycle_root / "inference-custody" / "receipts"

    def verify_persisted_invocation_receipt(self, receipt_id: str,
            receipt_digest: str, *, expected_request_id: str,
            expected_request_digest: str,
            expected_active_model_identity: Mapping[str, Any]
            ) -> Mapping[str, Any]:
        if (not isinstance(receipt_id, str) or not receipt_id.startswith("lmrec-")
                or any(ch not in "abcdefghijklmnopqrstuvwxyz0123456789-"
                    for ch in receipt_id)):
            raise ValueError("historical_receipt_identity_invalid")
        path = self._root / f"{receipt_id}.json"
        if path.is_symlink() or not path.is_file():
            raise ValueError("historical_receipt_missing")
        value = json.loads(path.read_text(encoding="utf-8"))
        request = value.get("request") if isinstance(value, Mapping) else None
        valid, reasons = validate_receipt(value)
        if (not valid or value.get("receipt_id") != receipt_id
                or value.get("receipt_digest") != receipt_digest
                or not isinstance(request, Mapping)
                or request.get("request_id") != expected_request_id
                or request.get("request_digest") != expected_request_digest
                or request.get("active_model_identity") !=
                    dict(expected_active_model_identity)):
            raise ValueError("historical_receipt_binding_invalid:" + ",".join(reasons))
        return dict(value)


def _read_interrupted_pair_receipt(cycle_root: Path,
        receipt_root: Path) -> tuple[Path, dict[str, Any]]:
    """Use verified arm receipts from the known post-inference scorer failure."""
    failure_path = cycle_root / "cycle-failure.json"
    preregistration_path = cycle_root / "preregistration.json"
    if any(path.is_symlink() or not path.is_file()
            for path in (failure_path, preregistration_path)):
        raise ValueError("incomplete_cycle_identity_artifact_unavailable")
    failure = json.loads(failure_path.read_text(encoding="utf-8"))
    preregistration = json.loads(
        preregistration_path.read_text(encoding="utf-8"))
    run_id = preregistration.get("run_id")
    prereg_digest = preregistration.get("preregistration_digest")
    if (failure.get("schema_version") !=
            "sentientos.rootless_ollama_embodied_cognition_failure:v9"
            or failure.get("status") != "incomplete"
            or failure.get("failure_code") !=
                "historical_examples_receipt_projection_mismatch"
            or failure.get("stage") != "historical_examples_pair_execution"
            or failure.get("source_provenance_stable_for_run") is not True
            or failure.get("source_provenance_fingerprint_complete") is not True
            or not isinstance(run_id, str) or not run_id
            or failure.get("run_id") != run_id
            or failure.get("run_preregistration_digest") != prereg_digest
            or failure.get("external_preregistration_digest") !=
                preregistration.get("external_protocol_digest")
            or not isinstance(preregistration.get("model_identity"), Mapping)
            or not isinstance(failure.get("inference_receipts"), list)):
        raise ValueError("incomplete_cycle_identity_binding_invalid")
    candidates = [entry for entry in failure["inference_receipts"]
        if isinstance(entry, Mapping)
        and entry.get("purpose") ==
            "resident_developmental_history_intervention_experiment"
        and entry.get("reason_codes") == ["completed"]
        and entry.get("run_preregistration_digest") == prereg_digest]
    if len(candidates) != 2:
        raise ValueError("incomplete_cycle_pair_receipt_inventory_invalid")
    verified: list[tuple[Path, dict[str, Any]]] = []
    expected_identity = preregistration["model_identity"]
    for entry in candidates:
        receipt_id = entry.get("receipt_id")
        if not isinstance(receipt_id, str) or not receipt_id.startswith("lmrec-"):
            raise ValueError("incomplete_cycle_pair_receipt_id_invalid")
        path = receipt_root / (receipt_id + ".json")
        if path.is_symlink() or not path.is_file():
            raise ValueError("incomplete_cycle_pair_receipt_missing")
        receipt = json.loads(path.read_text(encoding="utf-8"))
        valid, reasons = validate_receipt(receipt)
        request = receipt.get("request") if isinstance(receipt, Mapping) else None
        linkage = request.get("linkage") if isinstance(request, Mapping) else None
        session = (linkage.get("rootless_experimental_session")
            if isinstance(linkage, Mapping) else None)
        if (not valid or receipt.get("receipt_id") != receipt_id
                or receipt.get("receipt_digest") != entry.get("receipt_digest")
                or not isinstance(request, Mapping)
                or request.get("active_model_identity") != expected_identity
                or not isinstance(session, Mapping)
                or session.get("run_id") != run_id):
            raise ValueError("incomplete_cycle_pair_receipt_invalid:" +
                ",".join(reasons))
        verified.append((path, dict(receipt)))
    # Both arms must come from one exact frozen task and differ by the named
    # intervention. Return the first only as a model-identity anchor.
    requests = [receipt["request"] for _, receipt in verified]
    plans = [request.get("upstream_evidence", {}).get(
        "objective_task_plan_digest") for request in requests]
    if (len(set(plans)) != 1 or plans[0] is None
            or len({request.get("prompt_digest") for request in requests}) != 2):
        raise ValueError("incomplete_cycle_pair_semantics_invalid")
    return verified[0]


def _read_receipt(cycle_root: Path) -> tuple[Path, dict[str, Any]]:
    receipt_root = cycle_root / "inference-custody" / "receipts"
    if receipt_root.is_symlink() or not receipt_root.is_dir():
        raise ValueError("cycle_receipt_root_unavailable")
    terminal_path = cycle_root / "cycle-result.json"
    if terminal_path.is_symlink():
        raise ValueError("cycle_terminal_invalid")
    if not terminal_path.is_file():
        try:
            return _read_completed_source_task_receipt(cycle_root, receipt_root)
        except (OSError, TypeError, ValueError, KeyError):
            return _read_interrupted_pair_receipt(cycle_root, receipt_root)
    terminal = json.loads(terminal_path.read_text(encoding="utf-8"))
    target_identity = (terminal.get("active_model_identity")
        if isinstance(terminal, Mapping) else None)
    cycle_id = terminal.get("run_id") if isinstance(terminal, Mapping) else None
    if (not isinstance(target_identity, Mapping) or not target_identity
            or not isinstance(cycle_id, str) or not cycle_id):
        raise ValueError("cycle_terminal_model_identity_invalid")
    target_identity_key = json.dumps(dict(target_identity), sort_keys=True,
        separators=(",", ":"))
    receipts: list[tuple[Path, dict[str, Any]]] = []
    for path in sorted(receipt_root.glob("*.json")):
        if path.is_symlink() or not path.is_file():
            continue
        value = json.loads(path.read_text(encoding="utf-8"))
        request = value.get("request") if isinstance(value, Mapping) else None
        linkage = request.get("linkage") if isinstance(request, Mapping) else None
        session = (linkage.get("rootless_experimental_session")
            if isinstance(linkage, Mapping) else None)
        if (isinstance(request, Mapping)
                and isinstance(request.get("active_model_identity"), Mapping)
                and json.dumps(dict(request["active_model_identity"]),
                    sort_keys=True, separators=(",", ":")) == target_identity_key
                and request.get("purpose") ==
                    "resident_developmental_history_intervention_experiment"
                and isinstance(session, Mapping)
                and session.get("run_id") == cycle_id):
            receipts.append((path, dict(value)))
    if receipts:
        return receipts[-1]
    raise ValueError("matching_source_receipt_unavailable")


def _read_completed_source_task_receipt(cycle_root: Path,
        receipt_root: Path) -> tuple[Path, dict[str, Any]]:
    """Use a completed source-task run as a model identity anchor.

    The focused variable-mapping source runner writes its own run summary and
    score, rather than the general cycle-result file. Accept that shape only
    when both canonical digests, the source preregistration, and a scored
    condition receipt all agree on the same run and model identity.
    """
    run_path = cycle_root / "variable-mapping-source-task-run.json"
    score_path = cycle_root / "variable-mapping-source-task-score.json"
    preregistration_path = cycle_root / "preregistration.json"
    for path in (run_path, score_path, preregistration_path):
        if path.is_symlink() or not path.is_file():
            raise ValueError("source_task_identity_anchor_artifact_missing")
    try:
        run = json.loads(run_path.read_text(encoding="utf-8"))
        evaluation = json.loads(score_path.read_text(encoding="utf-8"))
        preregistration = json.loads(
            preregistration_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("source_task_identity_anchor_artifact_invalid") from exc
    run_semantic = {key: value for key, value in run.items()
        if key != "run_report_digest"} if isinstance(run, Mapping) else {}
    score_semantic = {key: value for key, value in evaluation.items()
        if key != "score_digest"} if isinstance(evaluation, Mapping) else {}
    identity = (preregistration.get("model_identity")
        if isinstance(preregistration, Mapping) else None)
    receipt_bindings = evaluation.get("source_receipts") if isinstance(
        evaluation, Mapping) else None
    reported_score_path = (Path(run.get("score_path", ""))
        if isinstance(run, Mapping)
        and isinstance(run.get("score_path"), str) else None)
    local_score_bytes = score_path.read_bytes()
    reported_score_path_matches = False
    if (reported_score_path is not None and not reported_score_path.is_symlink()
            and reported_score_path.is_file()):
        reported_score_path_matches = (
            reported_score_path.read_bytes() == local_score_bytes)
    if (not isinstance(run, Mapping)
            or not isinstance(preregistration, Mapping)
            or run.get("schema_version") !=
                "sentientos.variable_mapping_source_task_run:v1"
            or run.get("status") != "completed_scored_source_task"
            or run.get("run_id") != cycle_root.name
            or run.get("run_id") != preregistration.get("run_id")
            or not reported_score_path_matches
            or run.get("score_digest") != evaluation.get("score_digest")
            or run.get("run_report_digest") !=
                "sha256:" + digest_payload(run_semantic)
            or not isinstance(evaluation, Mapping)
            or evaluation.get("schema_version") !=
                "sentientos.variable_mapping_source_task_score:v1"
            or evaluation.get("score_digest") !=
                "sha256:" + digest_payload(score_semantic)
            or evaluation.get("plan_digest") != run.get("plan_digest")
            or evaluation.get("cohort_plan_digest") !=
                run.get("cohort_plan_digest")
            or evaluation.get("pair_id") != run.get("pair_id")
            or evaluation.get("source_run_index") != run.get("source_run_index")
            or not isinstance(identity, Mapping) or not identity
            or not isinstance(receipt_bindings, list)
            or len(receipt_bindings) != 3):
        raise ValueError("source_task_identity_anchor_binding_invalid")
    candidates: list[tuple[Path, dict[str, Any]]] = []
    for binding in receipt_bindings:
        if (not isinstance(binding, Mapping)
                or binding.get("condition_id") not in {
                    "history_present", "history_withheld", "history_restored"}
                or not isinstance(binding.get("inference_receipt_id"), str)
                or not isinstance(binding.get("inference_receipt_digest"), str)):
            raise ValueError("source_task_identity_anchor_receipt_binding_invalid")
        receipt_id = binding["inference_receipt_id"]
        path = receipt_root / f"{receipt_id}.json"
        if path.is_symlink() or not path.is_file():
            raise ValueError("source_task_identity_anchor_receipt_missing")
        try:
            receipt = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ValueError("source_task_identity_anchor_receipt_invalid") from exc
        request = receipt.get("request") if isinstance(receipt, Mapping) else None
        linkage = request.get("linkage") if isinstance(request, Mapping) else None
        session = (linkage.get("rootless_experimental_session")
            if isinstance(linkage, Mapping) else None)
        valid, reasons = validate_receipt(receipt)
        if (not valid or receipt.get("receipt_id") != receipt_id
                or receipt.get("receipt_digest") !=
                    binding["inference_receipt_digest"]
                or not isinstance(request, Mapping)
                or request.get("purpose") !=
                    "resident_developmental_history_intervention_experiment"
                or request.get("active_model_identity") != dict(identity)
                or not isinstance(session, Mapping)
                or session.get("run_id") != run.get("run_id")):
            raise ValueError("source_task_identity_anchor_receipt_invalid:"+
                ",".join(reasons))
        if binding["condition_id"] == "history_present":
            candidates.append((path, dict(receipt)))
    if len(candidates) != 1:
        raise ValueError("source_task_identity_anchor_receipt_not_unique")
    return candidates[0]


def _reconstruct_source_authority_policy_digest(cycle_root: Path,
        identity_payload: Mapping[str, Any],
        source_request: Mapping[str, Any] | None = None) -> str:
    """Rebuild the stable authority policy from the pinned source config."""
    terminal_path = cycle_root / "cycle-result.json"
    source_task_preregistration = cycle_root / "preregistration.json"
    source_context_path = (terminal_path if terminal_path.is_file()
        else source_task_preregistration)
    terminal = json.loads(source_context_path.read_text(encoding="utf-8"))
    observation = (terminal.get("model_configuration_observation")
        if isinstance(terminal, Mapping) else None)
    payload = observation.get("payload") if isinstance(observation, Mapping) else None
    if (not isinstance(payload, Mapping)
            or payload.get("engine") != "ollama"
            or not isinstance(payload.get("options"), Mapping)
            or not isinstance(payload.get("generation"), Mapping)
            or type(payload.get("max_context_tokens")) is not int):
        raise ValueError("source_model_configuration_observation_unavailable")
    artifact_path = Path(str(identity_payload.get("resolved_artifact_path", "")))
    options = dict(payload["options"])
    model_name = options.get("model")
    if not isinstance(model_name, str) or not model_name:
        raise ValueError("source_model_configuration_model_name_invalid")
    candidate = ModelCandidate(artifact_path, "ollama", model_name, options)
    config = ModelConfig([candidate], default_engine="ollama",
        max_context_tokens=payload["max_context_tokens"],
        generation=GenerationConfig(**dict(payload["generation"])))
    configuration_digest = candidate_configuration_digest(
        candidate, config, "ollama")
    identity_candidates = [candidate_artifact_identity(candidate, {}, "ollama")]
    # Historical source receipts may carry the pre-v2 Ollama identity, which
    # hashes the local manifest file itself. Accept that identity only when
    # its complete reconstruction exactly matches the frozen receipt.
    identity_candidates.append(legacy_candidate_artifact_identity(candidate, {}))
    reconstructed_identities = [ActiveModelIdentity(engine="ollama",
        resolved_artifact_path=resolved,
        semantic_artifact_identity=semantic,
        model_content_sha256=content_digest,
        artifact_size_bytes=artifact_size,
        sidecar_metadata_digest=sidecar_digest,
        configuration_digest=configuration_digest,
        candidate_index=0, posture="development_only", fallback=False)
        for resolved, semantic, content_digest, artifact_size, sidecar_digest
        in identity_candidates]
    matched_identity_index = next((index for index, value in
        enumerate(reconstructed_identities)
        if value.to_dict() == dict(identity_payload)), None)
    reconstructed_identity = (reconstructed_identities[matched_identity_index]
        if matched_identity_index is not None else None)
    if reconstructed_identity is None:
        raise ValueError("source_model_configuration_identity_mismatch")
    if matched_identity_index == 1:
        # The receipt is frozen under the pre-v2 identity scheme. Its verified
        # request binds the authority-map digests from that scheme; rebuilding
        # a v2 map would describe a different identity and falsely reject the
        # valid historical receipt.
        policy_digest = (source_request.get("authority_map_policy_digest")
            if isinstance(source_request, Mapping) else None)
        map_digest = (source_request.get("authority_map_digest")
            if isinstance(source_request, Mapping) else None)
        if (not isinstance(policy_digest, str) or len(policy_digest) != 64
                or any(char not in "0123456789abcdef" for char in policy_digest)
                or not isinstance(map_digest, str) or len(map_digest) != 64
                or any(char not in "0123456789abcdef" for char in map_digest)):
            raise ValueError("historical_source_authority_binding_unavailable")
        return policy_digest
    authority_map = build_rootless_experimental_developmental_authority_map(
        config, allowed_roots=(artifact_path.parent,),
        observed_at="2026-11-23T00:00:00+00:00")
    record = authority_map.record_for_active_identity(reconstructed_identity,
        "resident_developmental_history_intervention_experiment")
    if record is None:
        raise ValueError("source_model_authority_policy_unavailable")
    source_map_digest = (source_request.get("authority_map_digest")
        if isinstance(source_request, Mapping) else None)
    # The source receipt binds its exact map digest. The map includes an
    # observation timestamp that is not part of the preregistration, so it
    # cannot be reconstructed here. Rebuild and compare the stable policy;
    # separately require the receipt-bound map digest to be well formed.
    if (not isinstance(source_request, Mapping)
            or not isinstance(source_map_digest, str)
            or len(source_map_digest) != 64
            or any(char not in "0123456789abcdef" for char in source_map_digest)
            or source_request.get("authority_map_policy_digest")
                != authority_map.policy_digest):
        raise ValueError("source_model_authority_binding_mismatch")
    return authority_map.policy_digest


def _copy_without_symlinks(source: Path, destination: Path) -> None:
    if source.is_symlink() or not source.is_dir():
        raise ValueError("cycle_resident_cognition_root_invalid")
    for path in source.rglob("*"):
        if path.is_symlink():
            raise ValueError("cycle_resident_cognition_contains_symlink")
    shutil.copytree(source, destination)


def _source_kinds_from_history(history_root: Path) -> tuple[str, ...]:
    kinds: set[str] = set()
    records = history_root / "records"
    if records.is_symlink() or not records.is_dir():
        raise ValueError("copied_history_records_unavailable")
    for path in records.glob("*.json"):
        if path.is_symlink() or not path.is_file():
            raise ValueError("copied_history_record_not_regular")
        value = json.loads(path.read_text(encoding="utf-8"))
        candidate = value.get("candidate") if isinstance(value, Mapping) else None
        facts = candidate.get("selected_facts") if isinstance(candidate, Mapping) else None
        for fact in facts if isinstance(facts, list) else ():
            source = fact.get("source") if isinstance(fact, Mapping) else None
            kind = source.get("kind") if isinstance(source, Mapping) else None
            if isinstance(kind, str) and kind:
                kinds.add(kind)
    if not kinds:
        raise ValueError("copied_history_source_kinds_unavailable")
    return tuple(sorted(kinds))


def _plan_bound_identity(plan_path: Path, cycle_index: int, *,
        backend_seed: int | None = None,
        allow_recomputed_campaign_source_pin_mismatch: bool = False,
        authority_map_observed_at: str | None = None
        ) -> tuple[dict[str, Any], GovernedLocalModelInvoker, dict[str, Any]]:
    from work.rootless_history_boundary_campaign import (
        _load_plan, verify_model_identity_recipe,
    )
    from sentientos.rootless_experimental_ollama_epistemic_session import (
        _rootless_ollama_model_options,
    )
    plan = _load_plan(plan_path)
    identity_recipe_evidence = verify_model_identity_recipe(plan,
        allow_recomputed_campaign_source_pin_mismatch=
            allow_recomputed_campaign_source_pin_mismatch)
    cycle_count = len(plan["ordered_cycle_ids"])
    if type(cycle_index) is not int or not 0 <= cycle_index < cycle_count:
        raise ValueError("plan_cycle_index_out_of_bounds")
    recipe = plan["model_identity_recipe"]
    manifest_path = Path(recipe["resolved_manifest_path"])
    options = _rootless_ollama_model_options(
        model_name=recipe["model_name"],
        manifest_digest=recipe["manifest_sha256"],
        gpu_layers=recipe["gpu_layers"])
    if (backend_seed is not None and (type(backend_seed) is not int
            or not 0 <= backend_seed <= 2**31 - 1)):
        raise ValueError("plan_identity_backend_seed_invalid")
    effective_backend_seed = (plan["ordered_backend_seeds"][cycle_index]
        if backend_seed is None else backend_seed)
    options["seed"] = effective_backend_seed
    candidate = ModelCandidate(manifest_path, "ollama",
        recipe["model_name"], options)
    model_config = ModelConfig([candidate], default_engine="ollama",
        max_context_tokens=recipe["max_context_tokens"],
        generation=GenerationConfig(**dict(recipe["generation_config"])))
    resolved, semantic, content_digest, size, sidecar_digest = (
        candidate_artifact_identity(candidate, {}))
    identity_object = ActiveModelIdentity(engine="ollama",
        resolved_artifact_path=resolved,
        semantic_artifact_identity=semantic,
        model_content_sha256=content_digest, artifact_size_bytes=size,
        sidecar_metadata_digest=sidecar_digest,
        configuration_digest=candidate_configuration_digest(
            candidate, model_config, "ollama"),
        candidate_index=0, posture="development_only", fallback=False)
    identity = identity_object.to_dict()
    target_digest = digest_payload({"identity": identity})
    if (backend_seed is None and target_digest !=
            plan["ordered_model_identity_digests"][cycle_index]):
        raise ValueError("plan_model_identity_reconstruction_mismatch")
    authority_map_observed_at = (authority_map_observed_at
        or "2026-11-23T00:00:00+00:00")
    try:
        observed_time = datetime.fromisoformat(
            authority_map_observed_at.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValueError("plan_authority_map_observation_time_invalid") from exc
    if (observed_time.tzinfo is None or observed_time.utcoffset() is None
            or authority_map_observed_at.endswith("-00:00")):
        raise ValueError("plan_authority_map_observation_time_invalid")
    authority_map = build_rootless_experimental_developmental_authority_map(
        model_config, allowed_roots=(manifest_path.parent,),
        observed_at=authority_map_observed_at)
    purpose = "resident_developmental_history_intervention_experiment"
    record = authority_map.record_for_active_identity(identity_object, purpose)
    if record is None:
        raise ValueError("plan_model_identity_authority_record_unavailable")
    request_builder = GovernedLocalModelInvoker.__new__(
        GovernedLocalModelInvoker)
    request_builder.model = SimpleNamespace(active_identity=identity_object)
    request_builder.authority_map = authority_map
    return identity, request_builder, {
        "campaign_id": plan["campaign_id"],
        "plan_digest": plan["plan_digest"],
        "cycle_id": plan["ordered_cycle_ids"][cycle_index],
        "cycle_index": cycle_index,
        "authority_map_observed_at": authority_map_observed_at,
        "planned_model_identity_digest": target_digest,
        "authority_map_digest": authority_map.map_digest,
        "model_id": record.model_id,
        "model_artifact_digest": record.model_content_sha256,
        "identity_recipe_evidence": identity_recipe_evidence,
        **({"effective_backend_seed": effective_backend_seed,
            "backend_seed_overrode_campaign_cycle_seed": True}
            if backend_seed is not None else {}),
    }


def build_preflight(*, cycle_root: Path, seed: int,
        task_family_id: str, plan_path: Path | None = None,
        cycle_index: int = 0,
        journal_root: Path | None = None,
        source_task_journal_root: Path | None = None,
        source_task_digest: str | None = None,
        source_task_plan_digest: str | None = None,
        actionability_out_of_context_cycle_root: Path | None = None,
        actionability_out_of_context_task_journal_root: Path | None = None,
        actionability_out_of_context_task_digest: str | None = None,
        actionability_out_of_context_task_plan_digest: str | None = None,
        actionability_context_selection_manifest: Mapping[str, Any] | None = None,
        transfer_probe_count: int = 3) -> dict[str, Any]:
    actionability_mode = (actionability_out_of_context_task_digest is not None
        or actionability_out_of_context_task_plan_digest is not None
        or actionability_context_selection_manifest is not None
        or actionability_out_of_context_cycle_root is not None
        or actionability_out_of_context_task_journal_root is not None)
    implementation_source_bundle = None
    if actionability_mode:
        from work.actionability_diagnostic_scoring import (
            capture_actionability_implementation_source,
        )
        implementation_source_bundle = (
            capture_actionability_implementation_source())
    cycle_root = cycle_root.resolve(strict=True)
    receipt_path, receipt = _read_receipt(cycle_root)
    request = receipt["request"]
    split_history_mode = (actionability_out_of_context_cycle_root is not None
        or actionability_out_of_context_task_journal_root is not None)
    out_of_context_cycle_root = None
    out_of_context_receipt: Mapping[str, Any] = {}
    out_of_context_request = None
    if split_history_mode:
        if (actionability_out_of_context_cycle_root is None
                or actionability_out_of_context_task_journal_root is None
                or actionability_out_of_context_cycle_root.resolve(strict=True)
                    == cycle_root):
            raise ValueError("actionability_split_history_sources_incomplete")
        out_of_context_cycle_root = (
            actionability_out_of_context_cycle_root.resolve(strict=True))
        _, loaded_out_of_context_receipt = _read_receipt(
            out_of_context_cycle_root)
        if not isinstance(loaded_out_of_context_receipt, Mapping):
            raise ValueError("actionability_split_history_receipt_invalid")
        out_of_context_receipt = loaded_out_of_context_receipt
        out_of_context_request = out_of_context_receipt.get("request")
    plan_binding: dict[str, Any] | None = None
    request_builder = None
    identity_override = None
    if plan_path is not None:
        identity_override, request_builder, plan_binding = (
            _plan_bound_identity(plan_path, cycle_index))
    source_identity = (identity_override if identity_override is not None
        else request["active_model_identity"])
    migration = None
    identity = dict(source_identity)
    if plan_path is None:
        terminal_path = cycle_root / "cycle-result.json"
        if terminal_path.is_symlink():
            raise ValueError("source_identity_terminal_invalid")
        if terminal_path.is_file():
            terminal = json.loads(terminal_path.read_text(encoding="utf-8"))
            observation = terminal.get("model_configuration_observation", {})
        else:
            # Focused source-task runs have no generic cycle-result terminal.
            # Their preregistration binds the observed configuration used by
            # the same completed-run receipt path accepted above.
            preregistration_path = cycle_root / "preregistration.json"
            if (preregistration_path.is_symlink()
                    or not preregistration_path.is_file()):
                raise ValueError("source_identity_configuration_unavailable")
            preregistration = json.loads(
                preregistration_path.read_text(encoding="utf-8"))
            observation = preregistration.get(
                "model_configuration_observation", {})
        config_payload = observation.get("payload", {})
        options = dict(config_payload.get("options", {}))
        model_name = options.get("model")
        source_manifest_path = Path(str(source_identity.get(
            "resolved_artifact_path", "")))
        target_manifest_path = os.environ.get(
            "SENTIENTOS_HERMES_MODEL_MANIFEST_PATH")
        manifest_path = (Path(target_manifest_path)
            if isinstance(target_manifest_path, str)
                and target_manifest_path.strip()
            else source_manifest_path)
        if (config_payload.get("engine") != "ollama"
                or not isinstance(model_name, str) or not model_name
                or not source_manifest_path.is_file()
                or not manifest_path.is_file()):
            raise ValueError("source_identity_migration_configuration_unavailable")
        candidate = ModelCandidate(manifest_path, "ollama", model_name, options)
        model_config = ModelConfig([candidate], default_engine="ollama",
            max_context_tokens=int(config_payload["max_context_tokens"]),
            generation=GenerationConfig(
                max_new_tokens=ROOTLESS_DEVELOPMENTAL_MAX_NEW_TOKENS,
                temperature=0, top_p=1))
        resolved, semantic, content, size, sidecar = candidate_artifact_identity(
            candidate, {}, "ollama")
        identity = ActiveModelIdentity(engine="ollama",
            resolved_artifact_path=resolved,
            semantic_artifact_identity=semantic,
            model_content_sha256=content, artifact_size_bytes=size,
            sidecar_metadata_digest=sidecar,
            configuration_digest=candidate_configuration_digest(
                candidate, model_config, "ollama"),
            candidate_index=0, posture="development_only", fallback=False
        ).to_dict()
        source_identity_digest = "sha256:" + digest_payload(dict(source_identity))
        target_identity_digest = "sha256:" + digest_payload(identity)
        if source_identity_digest != target_identity_digest:
            migration = build_migration(source_identity=source_identity,
                target_identity=identity, manifest_path=manifest_path,
                configuration_payload=config_payload,
                target_configuration_payload=candidate_configuration_payload(
                    candidate, model_config, "ollama"),
                source_receipt_id=str(receipt.get("receipt_id")),
                source_receipt_digest=str(receipt.get("receipt_digest")),
                source_manifest_path=source_manifest_path,
                schema_version=RUNTIME_CONFIGURATION_MIGRATION_SCHEMA)
    if split_history_mode:
        if (plan_path is not None or migration is not None
                or not isinstance(out_of_context_request, Mapping)
                or out_of_context_request.get("active_model_identity") != identity
                or request.get("active_model_identity") != identity
                or out_of_context_receipt.get("generation_config")
                    != receipt.get("generation_config")):
            raise ValueError(
                "actionability_split_history_model_binding_mismatch")
    generation_config = receipt.get("generation_config")
    if not isinstance(generation_config, Mapping):
        raise ValueError("source_receipt_generation_config_missing")
    max_input_chars = generation_config.get("max_input_chars")
    timeout_seconds = generation_config.get("timeout_seconds")
    if (type(max_input_chars) is not int or not 1024 <= max_input_chars <= 48_000
            or type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 300):
        raise ValueError("source_receipt_generation_bounds_invalid")
    resident_root = cycle_root / "resident-cognition"
    with tempfile.TemporaryDirectory(prefix="sentientos-strategy-preview-") as temp:
        copied_root = Path(temp) / "resident-cognition"
        _copy_without_symlinks(resident_root, copied_root)
        history_root = copied_root / "history"
        state_root = copied_root / "state"
        config = ResidentDevelopmentalCognitionConfig(
            history_root=history_root, state_root=state_root,
            allowed_source_kinds=_source_kinds_from_history(history_root),
            max_selected_facts=32, max_retrieved_records=8,
            comparison_enabled=True, enabled=True,
            max_inference_timeout_seconds=timeout_seconds,
            max_inference_input_chars=max_input_chars)
        ledger = AdmissionLedger(state_root / "runtime_admissions.json")
        definitions = {RESIDENT_DEVELOPMENTAL_WRITEBACK:
            RESIDENT_DEVELOPMENTAL_WRITEBACK_DEFINITION}
        writeback = ResidentDevelopmentalWritebackController(
            history_root=history_root,
            admission_verifier=RuntimeAdmissionVerifier(
                definitions=definitions, ledger=ledger),
            current_sequence=ledger.current_sequence)
        authority_map_digest = None
        if request_builder is not None:
            authority_policy_digest = None
        elif migration is not None:
            target_authority = build_rootless_experimental_developmental_authority_map(
                model_config, allowed_roots=(manifest_path.parent,),
                observed_at="2026-11-23T00:00:00+00:00")
            target_record = target_authority.record_for_active_identity(
                ActiveModelIdentity(**identity),
                "resident_developmental_history_intervention_experiment")
            if target_record is None:
                raise ValueError("target_model_authority_policy_unavailable")
            authority_map_digest = target_authority.map_digest
            authority_policy_digest = target_authority.policy_digest
        else:
            authority_policy_digest = _reconstruct_source_authority_policy_digest(
                cycle_root, source_identity, request)
        invoker = _NoInferenceInvoker(request,
            identity_override=(identity_override if identity_override is not None
                else identity if migration is not None else None),
            request_builder=request_builder,
            authority_policy_digest=authority_policy_digest,
            authority_map_digest=authority_map_digest)
        owner = ResidentDevelopmentalCognitionOwner(config=config,
            writeback=writeback,
            admission_authority=RuntimeAdmissionAuthority(
                definitions=definitions, ledger=ledger),
            invoker=invoker, current_sequence=ledger.current_sequence,
            invocation_receipt_verifier=_LocalReceiptVerifier(cycle_root))
        out_of_context_owner = None
        if split_history_mode:
            if (out_of_context_cycle_root is None
                    or not isinstance(out_of_context_request, Mapping)):
                raise ValueError(
                    "actionability_split_history_owner_sources_invalid")
            out_resident_root = (out_of_context_cycle_root
                / "resident-cognition")
            out_copied_root = Path(temp) / "out-of-context-resident-cognition"
            _copy_without_symlinks(out_resident_root, out_copied_root)
            out_history_root = out_copied_root / "history"
            out_state_root = out_copied_root / "state"
            out_generation_config = out_of_context_receipt.get(
                "generation_config")
            if not isinstance(out_generation_config, Mapping):
                raise ValueError(
                    "actionability_split_history_generation_config_invalid")
            out_timeout_seconds = out_generation_config.get("timeout_seconds")
            out_max_input_chars = out_generation_config.get("max_input_chars")
            if (type(out_timeout_seconds) is not int
                    or type(out_max_input_chars) is not int):
                raise ValueError(
                    "actionability_split_history_generation_bounds_invalid")
            out_config = ResidentDevelopmentalCognitionConfig(
                history_root=out_history_root, state_root=out_state_root,
                allowed_source_kinds=_source_kinds_from_history(
                    out_history_root), max_selected_facts=32,
                max_retrieved_records=8, comparison_enabled=True, enabled=True,
                max_inference_timeout_seconds=out_timeout_seconds,
                max_inference_input_chars=out_max_input_chars)
            out_ledger = AdmissionLedger(
                out_state_root / "runtime_admissions.json")
            out_writeback = ResidentDevelopmentalWritebackController(
                history_root=out_history_root,
                admission_verifier=RuntimeAdmissionVerifier(
                    definitions=definitions, ledger=out_ledger),
                current_sequence=out_ledger.current_sequence)
            out_authority_policy_digest = (
                _reconstruct_source_authority_policy_digest(
                    out_of_context_cycle_root, identity,
                    out_of_context_request))
            out_invoker = _NoInferenceInvoker(out_of_context_request,
                authority_policy_digest=out_authority_policy_digest)
            out_of_context_owner = ResidentDevelopmentalCognitionOwner(
                config=out_config, writeback=out_writeback,
                admission_authority=RuntimeAdmissionAuthority(
                    definitions=definitions, ledger=out_ledger),
                invoker=out_invoker,
                current_sequence=out_ledger.current_sequence,
                invocation_receipt_verifier=_LocalReceiptVerifier(
                    out_of_context_cycle_root))
        out_of_context_task = None
        if actionability_mode:
            if source_task_journal_root is None:
                raise ValueError(
                    "actionability_preflight_source_task_journal_missing")
            if journal_root is None:
                raise ValueError("actionability_preflight_output_journal_missing")
            if source_task_digest is None or source_task_plan_digest is None:
                raise ValueError(
                    "actionability_preflight_source_task_binding_missing")
            if actionability_out_of_context_task_digest is None:
                raise ValueError(
                    "actionability_preflight_out_of_context_task_digest_missing")
            if actionability_out_of_context_task_plan_digest is None:
                raise ValueError(
                    "actionability_preflight_out_of_context_plan_digest_missing")
            if actionability_context_selection_manifest is None:
                raise ValueError(
                    "actionability_preflight_context_selection_manifest_missing")
            source_journal_path = source_task_journal_root.resolve(strict=True)
            output_journal_path = journal_root.resolve(strict=False)
            protected_roots = [source_journal_path, cycle_root]
            if split_history_mode:
                if actionability_out_of_context_task_journal_root is None:
                    raise ValueError(
                        "actionability_preflight_out_of_context_journal_missing")
                if out_of_context_cycle_root is None:
                    raise ValueError(
                        "actionability_preflight_out_of_context_cycle_missing")
                protected_roots.extend((
                    actionability_out_of_context_task_journal_root.resolve(
                        strict=True),
                    out_of_context_cycle_root))
            if any(protected == output_journal_path
                    or protected in output_journal_path.parents
                    or output_journal_path in protected.parents
                    for protected in protected_roots):
                raise ValueError(
                    "actionability_preflight_journal_custody_overlap")
        if source_task_journal_root is not None:
            if (source_task_digest is None
                    or source_task_plan_digest is None):
                raise ValueError("source_private_task_plan_binding_incomplete")
            source_store = DevelopmentalExperimentStore(
                source_task_journal_root)
            task = HistoricalExamplesPairJournal(
                store=source_store).load_private_task_plan(
                    task_digest=source_task_digest,
                    task_plan_digest=source_task_plan_digest)
            if actionability_mode:
                out_source_root = (
                    actionability_out_of_context_task_journal_root
                    if split_history_mode else source_task_journal_root)
                if out_source_root is None:
                    raise ValueError(
                        "actionability_preflight_out_of_context_journal_missing")
                out_source_store = DevelopmentalExperimentStore(
                    out_source_root)
                out_of_context_task = HistoricalExamplesPairJournal(
                    store=out_source_store).load_private_task_plan(
                        task_digest=actionability_out_of_context_task_digest,
                        task_plan_digest=(
                            actionability_out_of_context_task_plan_digest))
                if out_of_context_task is None:
                    raise ValueError(
                        "actionability_preflight_out_of_context_task_missing")
            loaded_task_family = task.public_descriptor().get("task_family_id")
            if actionability_mode:
                out_context_family = (
                    out_of_context_task.public_descriptor().get("task_family_id")
                    if out_of_context_task is not None else None)
                if (not isinstance(loaded_task_family, str)
                        or not loaded_task_family
                        or out_context_family != loaded_task_family):
                    raise ValueError(
                        "actionability_preflight_task_family_mismatch")
                task_family_id = loaded_task_family
            elif loaded_task_family != task_family_id:
                raise ValueError("source_private_task_family_mismatch")
            if (out_of_context_task is not None
                    and out_of_context_task.public_descriptor().get(
                        "task_family_id") != task_family_id):
                raise ValueError("actionability_out_of_context_task_family_mismatch")
        else:
            if (source_task_digest is not None or source_task_plan_digest is not None
                    or actionability_mode):
                raise ValueError("source_private_task_journal_missing")
            task_pair = rootless_integer_affine_transfer_task_pair(seed,
                task_family_id=task_family_id,
                transfer_probe_count=transfer_probe_count)
            task = task_pair[1]
        snapshot = WorldStateBoardBuilder(clock=lambda: datetime(
            2026, 11, 23, tzinfo=timezone.utc)).build((),
                manifest_id="resident-strategy-cpu-preflight")
        if not validate_snapshot(snapshot).valid:
            raise ValueError("synthetic_snapshot_invalid")
        out_of_context_preview = None
        if out_of_context_task is None:
            preview = owner.preview_objective_strategy_inclusion_pair(
                snapshot=snapshot,
                tick_id=f"strategy-cpu-preflight-{seed}",
                objective_task=task)
        else:
            first_descriptor = task.public_descriptor()
            second_descriptor = out_of_context_task.public_descriptor()
            first_specification = task.specification()
            second_specification = out_of_context_task.specification()
            if (first_descriptor.get("response_schema_version") !=
                    TASK_RESPONSE_CONTRACT_ACTIONABILITY_V4
                    or second_descriptor.get("response_schema_version") !=
                        TASK_RESPONSE_CONTRACT_ACTIONABILITY_V4
                    or first_specification.get("recurrence_context_status") !=
                        "stable"
                    or second_specification.get("recurrence_context_status") !=
                        "stable"
                    or first_specification.get("recurrence_context_id") ==
                        second_specification.get("recurrence_context_id")):
                raise ValueError(
                    "actionability_preflight_task_context_contract_invalid")
            first_base = owner.preview_objective_strategy_inclusion_pair(
                snapshot=snapshot,
                tick_id=f"strategy-actionability-base-a-{seed}",
                objective_task=task, include_request_semantics=True)
            other_owner = (out_of_context_owner if split_history_mode
                else owner)
            if other_owner is None:
                raise ValueError(
                    "actionability_split_history_owner_unavailable")
            second_base = other_owner.preview_objective_strategy_inclusion_pair(
                snapshot=snapshot,
                tick_id=f"strategy-actionability-base-b-{seed}",
                objective_task=out_of_context_task,
                include_request_semantics=True)
            preview = owner.preview_objective_strategy_inclusion_pair(
                snapshot=snapshot,
                tick_id=f"strategy-actionability-final-a-{seed}",
                objective_task=task, include_request_semantics=True,
                actionability_out_of_context_owner_pair_preview=second_base)
            out_of_context_preview = other_owner.preview_objective_strategy_inclusion_pair(
                snapshot=snapshot,
                tick_id=f"strategy-actionability-final-b-{seed}",
                objective_task=out_of_context_task,
                include_request_semantics=True,
                actionability_out_of_context_owner_pair_preview=first_base)
        identity_digest = "sha256:" + digest_payload(dict(identity))
        base_preview_request_digests = set(
            preview.get("preview_request_digests", {}).values())
        if len(base_preview_request_digests) != 2:
            raise ValueError("preflight_owner_arm_request_binding_invalid")
        def _base_arm_requests() -> list[LocalModelInvocationRequest]:
            return [item for item in invoker.requests
                if "objective_task_plan_digest" in item.upstream_evidence
                and "sha256:" + item.request_digest
                    in base_preview_request_digests]
        if request_builder is not None:
            arm_requests = _base_arm_requests()
            if len(arm_requests) != 2:
                raise ValueError("planned_arm_requests_missing")
            record = request_builder.authority_map.record_for_active_identity(
                request_builder.model.active_identity,
                "resident_developmental_history_intervention_experiment")
            if record is None:
                raise ValueError("planned_model_authority_record_unavailable")
            def _generation_config(arm_request: LocalModelInvocationRequest
                    ) -> dict[str, Any]:
                actual = {
                    "max_new_tokens": min(arm_request.budget.max_new_tokens,
                        int(record.generation_ceilings.get("max_new_tokens",
                            arm_request.budget.max_new_tokens))),
                    "temperature": 0,
                    "structured_output_schema": (
                        dict(arm_request.structured_output_schema)
                        if arm_request.structured_output_schema is not None else None),
                    "use_model_chat_template": False,
                }
                actual = {key: value for key, value in actual.items()
                    if value is not None}
                return {**arm_request.budget.to_dict(),
                    "actual_generation_parameters": actual}
            generation_config = _generation_config(arm_requests[0])
            omitted_generation_config = _generation_config(arm_requests[1])
            if generation_config != omitted_generation_config:
                differing_fields = sorted(key for key in set(generation_config)
                    | set(omitted_generation_config)
                    if generation_config.get(key) !=
                        omitted_generation_config.get(key))
                details: list[str] = []
                for key in differing_fields:
                    left, right = generation_config.get(key), \
                        omitted_generation_config.get(key)
                    if isinstance(left, Mapping) and isinstance(right, Mapping):
                        nested = sorted(field for field in set(left) | set(right)
                            if left.get(field) != right.get(field))
                        details.append(key + "=" + ",".join(nested))
                        if "structured_output_schema" in nested:
                            details.append("schemas=" + json.dumps({
                                "included": left.get("structured_output_schema"),
                                "omitted": right.get("structured_output_schema")},
                                sort_keys=True, separators=(",", ":")))
                    else:
                        details.append(key)
                raise ValueError("planned_arm_generation_configs_differ:" +
                    ";".join(details) + ";requests=" + json.dumps([{
                        "purpose": item.purpose,
                        "output_format": item.expected_output_format,
                        "condition_id": item.linkage.get("condition_id"),
                        "objective_plan_bound": "objective_task_plan_digest"
                            in item.upstream_evidence,
                        "task_shape": item.upstream_evidence.get(
                            "objective_task_response_shape"),
                        "probe_count": item.upstream_evidence.get(
                            "objective_task_probe_count"),
                        "allow_abstention": item.upstream_evidence.get(
                            "objective_task_allow_abstention"),
                        "include_confidence": item.upstream_evidence.get(
                            "objective_task_include_confidence"),
                    } for item in arm_requests], sort_keys=True,
                        separators=(",", ":")))
            generation_config_source = (
                "governed_invoker_request_projection_without_resource_context")
        else:
            # A historical companion receipt has the same bounded generation
            # budget but may not retain the new task's request objects. The
            # owner preview carries the exact per-arm request semantics, so use
            # its schema projection rather than trying to recover transient
            # requests from the receipt-backed invoker.
            request_semantics = preview.get("request_semantics_by_arm")
            expected_arm_names = {"strategy_included", "strategy_omitted"}
            if (not isinstance(request_semantics, Mapping)
                    or set(request_semantics) != expected_arm_names
                    or any(not isinstance(request_semantics.get(arm), Mapping)
                        for arm in expected_arm_names)):
                raise ValueError(
                    "objective_task_generation_request_semantics_invalid")
            schemas = [request_semantics[arm].get(
                "structured_output_schema")
                for arm in ("strategy_included", "strategy_omitted")]
            if (schemas[0] != schemas[1]
                    or (schemas[0] is not None
                        and not isinstance(schemas[0], Mapping))):
                raise ValueError(
                    "objective_task_generation_schema_pair_invalid:"
                    + type(schemas[0]).__name__ + ":"
                    + type(schemas[1]).__name__ + ":equal="
                    + str(schemas[0] == schemas[1]))
            actual_parameters = generation_config.get(
                "actual_generation_parameters")
            if not isinstance(actual_parameters, Mapping):
                raise ValueError(
                    "historical_receipt_actual_generation_parameters_invalid")
            generation_config = dict(generation_config)
            exact_parameters = dict(actual_parameters)
            if isinstance(schemas[0], Mapping):
                exact_parameters["structured_output_schema"] = dict(schemas[0])
            else:
                exact_parameters.pop("structured_output_schema", None)
            generation_config["actual_generation_parameters"] = exact_parameters
            generation_config_source = (
                "historical_receipt_generation_config_with_objective_schema")
        generation_config_digest = "sha256:" + digest_payload(
            dict(generation_config))
        prepared = prepare_strategy_inclusion_pair(
            target_model_identity_digest=identity_digest,
            task_digest=task.public_descriptor()["task_digest"],
            generation_config_digest=generation_config_digest,
            owner_prompt_pair_preview=preview,
            source_model_identity_digest=(
                "sha256:" + digest_payload(dict(source_identity))
                if migration is not None else None),
            source_identity_migration_digest=(
                migration["migration_digest"] if migration is not None else None))
        protocol = prepared["protocol"]
        private_task_plan_digest = None
        answer_key_digest = None
        if journal_root is not None:
            task_specification = task.specification()
            descriptor = task.public_descriptor()
            probes = descriptor.get("probe_inputs")
            multiplier = task_specification.get("multiplier")
            offset = task_specification.get("offset")
            if (not isinstance(probes, (list, tuple)) or not probes
                    or type(multiplier) is not int or type(offset) is not int):
                raise ValueError("strategy_inclusion_answer_key_invalid")
            answer_key = {_digest({
                "schema_version": "sentientos.objective_probe_binding:v1",
                "task_digest": descriptor["task_digest"],
                "probe_index": index, "probe_input": probe,
            }): multiplier * probe + offset
                for index, probe in enumerate(probes)}
            if set(answer_key) != set(protocol.get(
                    "probe_binding_digests", ())):
                raise ValueError("strategy_inclusion_answer_key_binding_mismatch")
            journal_store = DevelopmentalExperimentStore(journal_root)
            journal = HistoricalExamplesPairJournal(store=journal_store)
            private_task_plan_digest = journal.persist_private_task_plan(
                objective_task=task)
            answer_key_digest = _digest(answer_key)
            prepared = prepare_strategy_inclusion_pair(
                target_model_identity_digest=identity_digest,
                task_digest=descriptor["task_digest"],
                generation_config_digest=generation_config_digest,
                owner_prompt_pair_preview=preview,
                private_task_plan_digest=private_task_plan_digest,
                answer_key_digest=answer_key_digest,
                source_model_identity_digest=(
                    "sha256:" + digest_payload(dict(source_identity))
                    if migration is not None else None),
                source_identity_migration_digest=(
                    migration["migration_digest"] if migration is not None else None))
            protocol = prepared["protocol"]
            persisted_protocol = journal_store.persist_strategy_inclusion_protocol(
                protocol)
            if persisted_protocol != protocol:
                raise ValueError("strategy_inclusion_protocol_persist_mismatch")
        validate_strategy_inclusion_protocol(protocol=protocol,
            target_model_identity_digest=identity_digest,
            task_digest=task.public_descriptor()["task_digest"])
        actionability_packet = None
        if actionability_mode:
            if out_of_context_task is None or out_of_context_preview is None:
                raise ValueError("actionability_preflight_preview_pair_missing")
            if source_task_plan_digest is None:
                raise ValueError(
                    "actionability_preflight_source_plan_digest_missing")
            if actionability_out_of_context_task_plan_digest is None:
                raise ValueError(
                    "actionability_preflight_out_of_context_plan_digest_missing")
            from work.actionability_diagnostic_scoring import (
                build_actionability_diagnostic_cases,
                build_actionability_diagnostic_execution_plan,
                validate_actionability_context_selection_manifest)

            def _actionability_context(*, target_task: Any,
                    target_preview: Mapping[str, Any],
                    other_preview: Mapping[str, Any],
                    source_private_task_plan_digest: str
                    ) -> tuple[str, dict[str, Any]]:
                preparation = target_preview.get(
                    "actionability_diagnostic_preparation")
                descriptor = target_task.public_descriptor()
                specification = target_task.specification()
                probes = descriptor.get("probe_inputs")
                multiplier, offset = (specification.get("multiplier"),
                    specification.get("offset"))
                if (not isinstance(preparation, Mapping)
                        or not isinstance(probes, (list, tuple))
                        or len(probes) != 3
                        or any(type(value) is not int for value in probes)
                        or type(multiplier) is not int or type(offset) is not int
                        or not isinstance(source_private_task_plan_digest, str)
                        or re.fullmatch(r"sha256:[0-9a-f]{64}",
                            source_private_task_plan_digest) is None
                        or descriptor.get("response_schema_version") !=
                            TASK_RESPONSE_CONTRACT_ACTIONABILITY_V4):
                    raise ValueError(
                        "actionability_preflight_target_binding_invalid")
                answers = [multiplier * value + offset for value in probes]
                expected_preview_digest = target_preview.get(
                    "pair_preview_digest")
                expected_task_digest = descriptor.get("task_digest")
                expected_other_preview_digest = other_preview.get(
                    "pair_preview_digest")
                case_set = build_actionability_diagnostic_cases(
                    preparation=preparation, probe_inputs=probes,
                    target_answers=answers,
                    expected_owner_pair_preview_digest=(
                        expected_preview_digest),
                    expected_task_digest=expected_task_digest)
                context_id = preparation.get("target_recurrence_context_id")
                if (not isinstance(context_id, str)
                        or expected_other_preview_digest != preparation.get(
                            "out_of_context_owner_pair_preview_digest")):
                    raise ValueError(
                        "actionability_preflight_context_pair_binding_invalid")
                return context_id, {
                    "preparation": dict(preparation),
                    "case_set": case_set,
                    "probe_inputs": list(probes),
                    "target_answers": answers,
                    "expected_owner_pair_preview_digest":
                        expected_preview_digest,
                    "expected_task_digest": expected_task_digest,
                    "expected_out_of_context_owner_pair_preview_digest":
                        expected_other_preview_digest,
                    "source_private_task_plan_digest":
                        source_private_task_plan_digest,
                }

            first_context_id, first_context = _actionability_context(
                target_task=task, target_preview=preview,
                other_preview=(second_base if out_of_context_preview else {}),
                source_private_task_plan_digest=source_task_plan_digest)
            second_context_id, second_context = _actionability_context(
                target_task=out_of_context_task,
                target_preview=out_of_context_preview,
                other_preview=(first_base if preview else {}),
                source_private_task_plan_digest=(
                    actionability_out_of_context_task_plan_digest))
            if first_context_id == second_context_id:
                raise ValueError(
                    "actionability_preflight_contexts_not_distinct")
            if (split_history_mode
                    and first_context["preparation"].get(
                        "base_owner_history_set_digest")
                    == second_context["preparation"].get(
                        "base_owner_history_set_digest")):
                raise ValueError(
                    "actionability_split_owner_history_digests_not_distinct")
            selection_evidence = validate_actionability_context_selection_manifest(
                actionability_context_selection_manifest,
                expected_context_ids={first_context_id, second_context_id},
                expected_context_plan_digests={
                    first_context_id: first_context[
                        "source_private_task_plan_digest"],
                    second_context_id: second_context[
                        "source_private_task_plan_digest"]})
            first_context["context_selection_evidence"] = selection_evidence[
                first_context_id]
            second_context["context_selection_evidence"] = selection_evidence[
                second_context_id]
            actionability_contexts = {
                first_context_id: first_context,
                second_context_id: second_context,
            }
            actionability_plan = build_actionability_diagnostic_execution_plan(
                contexts=actionability_contexts,
                implementation_source_bundle=implementation_source_bundle)
            actionability_packet = journal_store.persist_actionability_execution_packet(
                plan=actionability_plan, contexts=actionability_contexts)
        actionability_split_history_bindings: dict[str, Any] = {}
        if actionability_packet is not None and split_history_mode:
            if out_of_context_cycle_root is None:
                raise ValueError(
                    "actionability_preflight_out_of_context_cycle_missing")
            if not isinstance(out_of_context_receipt, Mapping):
                raise ValueError(
                    "actionability_preflight_out_of_context_receipt_missing")
            actionability_split_history_bindings = {
                "actionability_owner_cycle_root_ids": {
                    first_context_id: cycle_root.name,
                    second_context_id: out_of_context_cycle_root.name},
                "actionability_out_of_context_source_receipt_id": (
                    out_of_context_receipt.get("receipt_id")),
                "actionability_out_of_context_source_receipt_digest": (
                    out_of_context_receipt.get("receipt_digest")),
            }
        if any(value is True for value in (
                preview.get("inference_performed"),
                protocol.get("inference_performed"),
                preview.get("learning_established"),
                protocol.get("learning_established"),
                preview.get("authority"), protocol.get("authority"))):
            raise ValueError("cpu_preflight_claim_boundary_invalid")
        return {
            "schema_version": ("sentientos.resident_strategy_inclusion_cpu_preflight:v4"
                if actionability_packet is not None else
                "sentientos.resident_strategy_inclusion_cpu_preflight:v3"
                if journal_root is not None else
                "sentientos.resident_strategy_inclusion_cpu_preflight:v2"),
            "cycle_root_id": cycle_root.name,
            "source_receipt_id": receipt.get("receipt_id"),
            "source_receipt_digest": receipt.get("receipt_digest"),
            "source_model_identity_digest": (
                "sha256:" + digest_payload(dict(source_identity))),
            "target_model_identity_digest": identity_digest,
            "source_identity_migration": migration,
            **({"target_model_configuration_payload":
                candidate_configuration_payload(candidate, model_config,
                    "ollama")} if migration is not None else {}),
            "source_identity_posture": "reconstructed_from_verified_historical_receipt",
            "plan_binding": plan_binding,
            "task_family_id": task_family_id,
            "task_digest": task.public_descriptor()["task_digest"],
            "snapshot_id": snapshot.snapshot_id,
            "snapshot_digest": snapshot.digest,
            "pair_preview_digest": preview["pair_preview_digest"],
            "strategy_evidence_summary": dict(
                preview["strategy_evidence_summary"]),
            "private_task_plan_digest": private_task_plan_digest,
            "answer_key_digest": answer_key_digest,
            "private_task_plan_persisted": journal_root is not None,
            "strategy_protocol_persisted": journal_root is not None,
            "protocol_digest": protocol.get("protocol_digest"),
            "generation_config_digest": generation_config_digest,
            "generation_config_source": generation_config_source,
            "arm_request_digests": dict(protocol["preview_request_digests"]),
            "arm_execution_tick_ids": dict(protocol["owner_execution_tick_ids"]),
            "owner_protocol_digests": {
                arm: preview["owner_protocols"][arm]["protocol_digest"]
                for arm in ("strategy_included", "strategy_omitted")},
            "strategy_pair_protocol": dict(protocol),
            "owner_arm_protocols": {
                arm: dict(preview["owner_protocols"][arm]["protocol"])
                for arm in ("strategy_included", "strategy_omitted")},
            "protocol_validation": "verified",
            **({
                "actionability_execution_packet_digest":
                    actionability_packet["packet_digest"],
                "actionability_execution_plan_digest":
                    actionability_packet["plan"]["execution_plan_digest"],
                "actionability_execution_packet_persisted": True,
                "actionability_execution_packet_inference_performed": False,
                **actionability_split_history_bindings,
            } if actionability_packet is not None else {}),
            "source_history_mutated": False,
            "model_loaded": False,
            "model_invoked": False,
            "learning_established": False,
            "authority": False,
        }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cycle-root", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=2026112709)
    parser.add_argument("--task-family-id", default=(
        ROOTLESS_INTEGER_AFFINE_WIDE_TRANSFER_TASK_FAMILY))
    parser.add_argument("--plan", type=Path,
        help="verified campaign plan; reconstruct this cycle's model identity without loading it")
    parser.add_argument("--cycle-index", type=int, default=0)
    parser.add_argument("--transfer-probe-count", type=int, default=3,
        help="number of held-out probes in the task passed through the owner")
    parser.add_argument("--journal-root", type=Path,
        help="private experiment journal for the salted task plan and frozen protocol")
    parser.add_argument("--source-task-journal-root", type=Path,
        help="read-only journal containing an already frozen private task plan")
    parser.add_argument("--source-task-digest")
    parser.add_argument("--source-task-plan-digest")
    parser.add_argument("--actionability-out-of-context-cycle-root",
        type=Path, help="second no-load resident owner cycle for a split-history diagnostic")
    parser.add_argument("--actionability-out-of-context-task-journal-root",
        type=Path, help="private journal containing the second context task plan")
    parser.add_argument("--actionability-out-of-context-task-digest",
        help="second frozen v4 task digest for a same-history context diagnostic")
    parser.add_argument("--actionability-out-of-context-task-plan-digest",
        help="private plan digest for the second actionability task")
    parser.add_argument("--actionability-context-selection-manifest",
        type=Path, help=("digest-bound prior-score references for two contexts, "
            "or a prospective fresh-pair manifest bound to both task plans"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    actionability_mode = (
        args.actionability_out_of_context_task_digest is not None
        or args.actionability_out_of_context_task_plan_digest is not None
        or args.actionability_context_selection_manifest is not None
        or args.actionability_out_of_context_cycle_root is not None
        or args.actionability_out_of_context_task_journal_root is not None)
    if ((args.actionability_out_of_context_cycle_root is None)
            != (args.actionability_out_of_context_task_journal_root is None)):
        parser.error(
            "split-history mode requires both the second cycle and task journal roots")
    if actionability_mode:
        if args.source_task_journal_root is None:
            parser.error("actionability mode requires --source-task-journal-root")
        protected_roots = [
            args.source_task_journal_root.expanduser().resolve(strict=True),
            args.cycle_root.expanduser().resolve(strict=True)]
        if args.actionability_out_of_context_task_journal_root is not None:
            protected_roots.append(
                args.actionability_out_of_context_task_journal_root
                    .expanduser().resolve(strict=True))
        if args.actionability_out_of_context_cycle_root is not None:
            protected_roots.append(
                args.actionability_out_of_context_cycle_root
                    .expanduser().resolve(strict=True))
        output_path = args.output.expanduser().resolve(strict=False)
        if any(root == output_path or root in output_path.parents
                or output_path in root.parents for root in protected_roots):
            parser.error(
                "actionability output must stay outside frozen source journals and cycles")
    with reserve_fresh_private_destination(args.output):
        selection_manifest = None
        if args.actionability_context_selection_manifest is not None:
            def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
                result: dict[str, Any] = {}
                for key, value in pairs:
                    if key in result:
                        raise ValueError(
                            "actionability_context_selection_manifest_duplicate_key")
                    result[key] = value
                return result
            selection_manifest = json.loads(
                args.actionability_context_selection_manifest.read_text(
                    encoding="utf-8"), object_pairs_hook=unique_object)
        result = build_preflight(cycle_root=args.cycle_root, seed=args.seed,
            task_family_id=args.task_family_id, plan_path=args.plan,
            cycle_index=args.cycle_index, journal_root=args.journal_root,
            source_task_journal_root=args.source_task_journal_root,
            source_task_digest=args.source_task_digest,
            source_task_plan_digest=args.source_task_plan_digest,
            actionability_out_of_context_cycle_root=(
                args.actionability_out_of_context_cycle_root),
            actionability_out_of_context_task_journal_root=(
                args.actionability_out_of_context_task_journal_root),
            actionability_out_of_context_task_digest=(
                args.actionability_out_of_context_task_digest),
            actionability_out_of_context_task_plan_digest=(
                args.actionability_out_of_context_task_plan_digest),
            actionability_context_selection_manifest=selection_manifest,
            transfer_probe_count=args.transfer_probe_count)
        raw = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode("utf-8")
        publish_fresh_private_bytes(args.output, raw, max_bytes=1_000_000)
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, TypeError, ValueError, RuntimeError) as exc:
        failure: dict[str, Any] = {"failure_code": str(exc)}
        diagnostic = getattr(exc, "diagnostic", None)
        if isinstance(diagnostic, Mapping):
            failure["diagnostic"] = dict(diagnostic)
        print("preflight failed: " + json.dumps(failure, sort_keys=True,
            separators=(",", ":")), file=sys.stderr)
        raise SystemExit(2)
