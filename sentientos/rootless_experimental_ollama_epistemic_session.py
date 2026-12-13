"""Bounded rootless experimental epistemic and developmental sessions.

These adapters keep local Ollama in a development-only posture, enforce a
small purpose and resource envelope, and verify persisted invocation receipts.
They do not provide production serving authority.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.request
from contextlib import nullcontext
from pathlib import Path
from typing import Any, Mapping, cast

from .config import GenerationConfig, ModelCandidate, ModelConfig
from .control_plane_kernel import ControlPlaneKernel
from .governed_local_model_invocation import (
    GovernedLocalModelInvoker, validate_receipt,
)
from .local_model import (
    ActiveModelIdentity, LocalModel,
    _ollama_manifest_identity,
    candidate_configuration_digest_from_payload,
    candidate_configuration_payload,
)
from .local_model_authority import (
    ROOTLESS_EXPERIMENTAL_EPISTEMIC_PURPOSE,
    ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_PURPOSE,
    ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES,
    ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_COMPANION_INVOCATION_PURPOSES,
    build_rootless_experimental_epistemic_authority_map,
    build_rootless_experimental_developmental_authority_map,
    stream_sha256, LocalModelAuthorityMap, digest_payload,
)
from .local_runtime_provisioning import semantic_digest
from .rootless_experimental_epistemic_session import (
    MAX_CONTEXT_TOKENS, MAX_NEW_TOKENS, MAX_OUTPUT_CHARS, MAX_PROMPT_CHARS,
    MAX_CALL_TIMEOUT_SECONDS,
    RootlessExperimentalEpistemicSession,
)
from .rootless_experimental_local_model import (
    EXPERIMENT_ROOT, MAX_RECORD_BYTES, RootlessExperimentalError, _no_symlink_path,
    _read_json,
    _rootless_governance_custody, _safe_child, validate_experiment_root,
)


_raw_backend_seed = os.environ.get("SENTIENTOS_HERMES_BACKEND_SEED", "42")
if (not isinstance(_raw_backend_seed, str)
        or not _raw_backend_seed.isascii()
        or not _raw_backend_seed.isdecimal()
        or len(_raw_backend_seed) > 10
        or int(_raw_backend_seed) > 2**31 - 1):
    raise RootlessExperimentalError("ollama_backend_seed_invalid")
ROOTLESS_EXPERIMENTAL_OLLAMA_BACKEND_SEED = int(_raw_backend_seed)
ROOTLESS_OLLAMA_CPU_THREADS = 5
ROOTLESS_RECEIPT_ID_RE = re.compile(r"^lmrec-[0-9a-f]{24}$")


def rootless_process_instance_digest() -> str:
    """Digest this OS process instance without persisting raw identifiers."""
    try:
        pid = os.getpid()
        if os.name == "posix":
            boot_id = Path("/proc/sys/kernel/random/boot_id").read_text(
                encoding="ascii").strip()
            stat = Path("/proc/self/stat").read_text(encoding="ascii")
            command_end = stat.rfind(")")
            fields = stat[command_end + 2:].split()
            # /proc/PID/stat field 22 (starttime), with fields beginning at 3.
            start_ticks = fields[19]
            if (not boot_id or command_end < 0
                    or not start_ticks.isdecimal()):
                raise ValueError("process_start_identity_invalid")
            identity = {"boot_id": boot_id, "pid": pid,
                "start_ticks": start_ticks}
        elif os.name == "nt":
            import psutil
            identity = {"pid": pid,
                "create_time": psutil.Process(pid).create_time()}
        else:
            raise ValueError("process_identity_platform_unsupported")
        canonical = json.dumps(identity, sort_keys=True,
            separators=(",", ":"), ensure_ascii=True).encode("ascii")
        return hashlib.sha256(canonical).hexdigest()
    except Exception as exc:
        raise RootlessExperimentalError(
            "process_instance_identity_unavailable") from exc

ROOTLESS_DEVELOPMENTAL_MAX_CALLS = 32
ROOTLESS_DEVELOPMENTAL_MAX_INPUT_CHARS = 48_000
ROOTLESS_DEVELOPMENTAL_MAX_NEW_TOKENS = 4096


def _rootless_ollama_model_options(*, model_name: str,
        manifest_digest: str, gpu_layers: int = 0,
        api_base: str = "http://127.0.0.1:11434") -> dict[str, Any]:
    """Bound experimental Ollama placement; acceleration is always explicit."""
    if type(gpu_layers) is not int or not 0 <= gpu_layers <= 128:
        raise RootlessExperimentalError("ollama_gpu_layer_limit_invalid")
    return {
        "api_base": api_base,
        "model": model_name,
        "manifest_sha256": manifest_digest,
        "num_gpu": gpu_layers,
        "num_thread": ROOTLESS_OLLAMA_CPU_THREADS,
        "keep_alive": "15m",
        "think": False,
        "timeout_seconds": MAX_CALL_TIMEOUT_SECONDS,
        "seed": ROOTLESS_EXPERIMENTAL_OLLAMA_BACKEND_SEED,
    }


def verify_rootless_historical_invocation_receipt(*, cycle_root: Path,
        receipt_id: str, receipt_digest: str, expected_request_id: str,
        expected_request_digest: str,
        expected_active_model_identity: Mapping[str, Any],
        workspace_root: Path | None = None) -> Mapping[str, Any]:
    """Verify a retained invocation receipt without constructing a model session."""
    root = validate_experiment_root(cycle_root, workspace_root=workspace_root)
    runtime_root = root / "inference-custody"
    _no_symlink_path(runtime_root)
    if (not isinstance(receipt_id, str)
            or not ROOTLESS_RECEIPT_ID_RE.fullmatch(receipt_id)
            or not isinstance(receipt_digest, str)
            or not isinstance(expected_request_id, str)
            or not isinstance(expected_request_digest, str)
            or not isinstance(expected_active_model_identity, Mapping)):
        raise RootlessExperimentalError(
            "developmental_historical_receipt_binding_invalid")
    payload = _read_json(runtime_root / "receipts" / f"{receipt_id}.json",
        max_bytes=MAX_RECORD_BYTES)
    valid, _reasons = validate_receipt(payload)
    request = payload.get("request") if isinstance(payload, Mapping) else None
    linkage = request.get("linkage") if isinstance(request, Mapping) else None
    historical_session = (linkage.get("rootless_experimental_session")
        if isinstance(linkage, Mapping) else None)
    from .resident_developmental_cognition import (
        _valid_rootless_epistemic_session_binding)
    identity = dict(expected_active_model_identity)
    if (not valid
            or payload.get("receipt_id") != receipt_id
            or payload.get("receipt_digest") != receipt_digest
            or payload.get("status") != "admitted_completed"
            or not isinstance(request, Mapping)
            or request.get("purpose") not in {
                ROOTLESS_EXPERIMENTAL_EPISTEMIC_PURPOSE,
                *ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES}
            or request.get("request_id") != expected_request_id
            or request.get("request_digest") != expected_request_digest
            or request.get("active_model_identity") != identity
            or not isinstance(linkage, Mapping)
            or "resident_cognitive_serving" in linkage
            or not isinstance(historical_session, Mapping)
            or not _valid_rootless_epistemic_session_binding(historical_session)
            or historical_session.get("active_model_identity_digest")
                != digest_payload({"identity": identity})):
        raise RootlessExperimentalError(
            "developmental_historical_receipt_binding_invalid")
    return payload


class RootlessExperimentalOllamaEpistemicSession(
        RootlessExperimentalEpistemicSession):
    """Bounded rootless local-Ollama session for epistemic or developmental work."""

    def __init__(self, *, model_manifest_path: Path, model_name: str,
                 root: Path, session_binding: Mapping[str, Any],
                 kernel_factory: Any | None = None,
                 developmental_cycle: bool = False,
                 gpu_layers: int = 0,
                 max_context_tokens: int | None = None,
                 max_input_chars: int | None = None,
                 max_new_tokens: int | None = None,
                 ollama_api_base: str = "http://127.0.0.1:11434") -> None:
        self.root = validate_experiment_root(root)
        self.experimental_profile = ("developmental_cognition_cycle"
            if developmental_cycle else "epistemic_revision")
        purpose = (ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_PURPOSE
            if developmental_cycle else ROOTLESS_EXPERIMENTAL_EPISTEMIC_PURPOSE)
        # The developmental companion prompt carries current World-State,
        # typed history, provenance bindings, and a structured response schema.
        # Hermes advertises a 40k native context; use an 8k bounded window here
        # so the actual governed hosted-companion call can fit while keeping
        # the separate epistemic-revision profile at its existing bound.
        context_limit = 8192 if developmental_cycle else MAX_CONTEXT_TOKENS
        max_context_tokens = (context_limit if max_context_tokens is None
            else max_context_tokens)
        max_new_tokens = ((ROOTLESS_DEVELOPMENTAL_MAX_NEW_TOKENS
            if developmental_cycle else MAX_NEW_TOKENS)
            if max_new_tokens is None else max_new_tokens)
        if (type(max_context_tokens) is not int
                or not 1 <= max_context_tokens <= context_limit
                or (max_input_chars is not None and
                    (not developmental_cycle
                    or type(max_input_chars) is not int
                    or not 1 <= max_input_chars <= 131_072))
                or type(max_new_tokens) is not int
                or not 1 <= max_new_tokens <= ROOTLESS_DEVELOPMENTAL_MAX_NEW_TOKENS
                or max_new_tokens >= max_context_tokens):
            raise RootlessExperimentalError(
                "ollama_experimental_context_or_generation_budget_invalid")
        try:
            self.root.relative_to(EXPERIMENT_ROOT.resolve(strict=True))
        except (ValueError, OSError) as exc:
            raise RootlessExperimentalError(
                "epistemic_session_root_outside_rootless_experiment") from exc
        from .resident_developmental_cognition import (
            _valid_rootless_epistemic_session_binding)
        if (not isinstance(session_binding, Mapping)
                or not _valid_rootless_epistemic_session_binding(session_binding)
                or session_binding.get("purpose") != purpose
                or session_binding.get("production_authority") is not False
                or session_binding.get("eligible_as_production_serving_evidence") is not False
                or session_binding.get("preregistration_digest") != "0" * 64
                or session_binding.get("active_model_identity_digest") != "0" * 64
                or (session_binding.get("schema_version")
                        == "sentientos.rootless_experimental_cognition_session:v2"
                    and session_binding.get("process_instance_digest")
                        != rootless_process_instance_digest())):
            raise RootlessExperimentalError("epistemic_session_binding_invalid")
        self.session_binding = dict(session_binding)
        path = _safe_child(EXPERIMENT_ROOT, Path(model_manifest_path)).resolve(strict=True)
        (manifest_digest, manifest_size, model_content_digest,
            model_content_size) = _ollama_manifest_identity(path)
        if (not isinstance(model_name, str) or not model_name
                or len(model_name) > 128):
            raise RootlessExperimentalError("ollama_experimental_model_binding_invalid")
        options = _rootless_ollama_model_options(model_name=model_name,
            manifest_digest=manifest_digest, gpu_layers=gpu_layers,
            api_base=ollama_api_base)
        self.config = ModelConfig(
            [ModelCandidate(path, "ollama", model_name, options)],
            default_engine="ollama", max_context_tokens=max_context_tokens,
            generation=GenerationConfig(max_new_tokens=max_new_tokens,
                temperature=0, top_p=1))
        configuration_payload = candidate_configuration_payload(
            self.config.candidates[0], self.config, "ollama")
        configuration_digest = candidate_configuration_digest_from_payload(
            configuration_payload)
        self.active_model_configuration_observation = {
            "schema_version": "sentientos.active_model_configuration_observation:v1",
            "configuration_digest": configuration_digest,
            "payload": configuration_payload,
        }
        authority_builder = (build_rootless_experimental_developmental_authority_map
            if developmental_cycle else build_rootless_experimental_epistemic_authority_map)
        self.authority_map = authority_builder(self.config, allowed_roots=[path.parent])
        required_purposes = (ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES
            if developmental_cycle else (ROOTLESS_EXPERIMENTAL_EPISTEMIC_PURPOSE,))
        # Keep each session profile's purpose and resource envelope aligned
        # with the authority map used to construct its worker. The older
        # wrapper accidentally applied the developmental purpose set to the
        # epistemic-revision profile, so every real epistemic-series run was
        # denied before its first inference.
        self._allowed_purposes = frozenset(required_purposes)
        self._max_input_chars = (max_input_chars
            if max_input_chars is not None else
            ROOTLESS_DEVELOPMENTAL_MAX_INPUT_CHARS
            if developmental_cycle else MAX_PROMPT_CHARS)
        self._max_output_chars = 131072 if developmental_cycle else MAX_OUTPUT_CHARS
        self._max_new_tokens = 4096 if developmental_cycle else MAX_NEW_TOKENS
        self._max_timeout_seconds = MAX_CALL_TIMEOUT_SECONDS
        self._max_calls = (ROOTLESS_DEVELOPMENTAL_MAX_CALLS
            if developmental_cycle else 4)
        record = next((self.authority_map.eligible_record(item)
            for item in required_purposes
            if self.authority_map.eligible_record(item) is not None), None)
        if record is None or record.engine != "ollama":
            raise RootlessExperimentalError("ollama_experimental_authority_unavailable")
        self.worker = LocalModel.load_candidate(0, config=self.config)
        identity = self.worker.active_identity
        if (identity.engine != "ollama" or identity.posture != "development_only"
                or identity.fallback or identity.candidate_index != 0
                or identity.semantic_artifact_identity
                    != f"sha256:{manifest_digest}"
                or identity.model_content_sha256 != model_content_digest
                or identity.artifact_size_bytes != model_content_size
                or identity.configuration_digest != configuration_digest
                or not any(self.authority_map.record_for_active_identity(identity, item)
                    is not None for item in required_purposes)):
            raise RootlessExperimentalError("epistemic_session_model_identity_mismatch")
        self.active_model_identity = identity.to_dict()
        self.model_manifest = {
            "manifest_digest": manifest_digest, "artifact_sha256": manifest_digest,
            "artifact_size_bytes": manifest_size, "artifact_path": str(path),
            "model_id": model_name,
            "schema_version": "sentientos.ollama_local_manifest_observation:v1"}
        api_base = str(options["api_base"])
        request = urllib.request.Request(
            api_base + "/api/version", method="GET")
        try:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with opener.open(request, timeout=5) as response:
                payload = json.loads(response.read(4096).decode("utf-8"))
        except Exception as exc:
            raise RootlessExperimentalError(
                "ollama_runtime_observation_failed") from exc
        self.runtime_bundle = {
            "backend": "ollama-loopback",
            "api_base": api_base,
            "version": str(payload.get("version", "unknown")),
            "model_manifest_digest": manifest_digest,
            "runtime_attestation": "local_observation_only"}
        self.runtime_bundle_digest = semantic_digest(self.runtime_bundle)
        if (self.session_binding.get("model_manifest_digest") != manifest_digest
                or self.session_binding.get("runtime_bundle_digest")
                    != self.runtime_bundle_digest):
            raise RootlessExperimentalError(
                "epistemic_session_evidence_binding_mismatch")
        self.runtime_root = self.root / "inference-custody"
        _no_symlink_path(self.runtime_root)
        self._preregistration_bound = False
        self._governance_context = _rootless_governance_custody(self.root)
        self._governance_context.__enter__()
        if kernel_factory is None:
            from .runtime_governor import RuntimeGovernor
            kernel = ControlPlaneKernel(runtime_governor=RuntimeGovernor(),
                decisions_path=self.root / "control-plane" / "decisions.jsonl")
        else:
            kernel = kernel_factory(self.root)
        self.invoker = GovernedLocalModelInvoker(model=self.worker,
            authority_map=self.authority_map, kernel=kernel,
            runtime_root=self.runtime_root)
        self._correlations: set[str] = set()
        self._closed = False

    @classmethod
    def wrap_existing_developmental_invoker(
            cls, *, invoker: Any, root: Path,
            session_binding: Mapping[str, Any],
            runtime_bundle: Mapping[str, Any],
            workspace_root: Path,
            preregistration: Mapping[str, Any],
            allowed_purposes: tuple[str, ...] = (
                "resident_developmental_retrieval_cognition",)
            ) -> "RootlessExperimentalOllamaEpistemicSession":
        """Bind an already-governed local companion invoker to a bounded experiment.

        This adapter does not load or call a model. It preserves the supplied
        invoker and receipt store while adding the rootless session linkage and
        the same purpose, budget, and receipt checks as the standalone session.
        """
        self = cls.__new__(cls)
        self.root = validate_experiment_root(root, workspace_root=workspace_root)
        experiment_root = _no_symlink_path(
            Path(workspace_root) / "sentientos-data" / "rootless-experimental")
        try:
            self.root.relative_to(experiment_root.resolve(strict=True))
        except (ValueError, OSError) as exc:
            raise RootlessExperimentalError(
                "epistemic_session_root_outside_rootless_experiment") from exc
        worker = getattr(invoker, "model", None)
        identity = getattr(worker, "active_identity", None)
        if not isinstance(identity, ActiveModelIdentity):
            raise RootlessExperimentalError(
                "ollama_experimental_existing_invoker_invalid")
        identity_payload = identity.to_dict()
        authority_value = getattr(invoker, "authority_map", None)
        runtime_root = getattr(invoker, "runtime_root", None)
        if (not isinstance(identity_payload, Mapping)
                or identity_payload.get("engine") != "ollama"
                or identity_payload.get("posture") != "development_only"
                or identity_payload.get("fallback") is not False
                or identity_payload.get("candidate_index") != 0
                or not callable(getattr(authority_value, "record_for_active_identity", None))
                or not isinstance(runtime_root, (str, Path))
                or not isinstance(runtime_bundle, Mapping)
                or not isinstance(session_binding, Mapping)
                or not isinstance(preregistration, Mapping)):
            raise RootlessExperimentalError(
                "ollama_experimental_existing_invoker_invalid")
        authority = cast(LocalModelAuthorityMap, authority_value)
        allowed = tuple(allowed_purposes)
        if (not allowed or len(set(allowed)) != len(allowed)
                or any(purpose not in ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_COMPANION_INVOCATION_PURPOSES
                    for purpose in allowed)
                or preregistration.get("allowed_invocation_purposes") != list(allowed)
                or any(authority.record_for_active_identity(identity, purpose) is None
                    for purpose in allowed)):
            raise RootlessExperimentalError(
                "ollama_experimental_existing_invoker_authority_mismatch")
        required = {"schema_version", "session_id", "run_id",
            "preregistration_digest", "model_manifest_digest",
            "runtime_bundle_digest", "active_model_identity_digest", "purpose",
            "production_authority", "eligible_as_production_serving_evidence"}
        binding_version = session_binding.get("schema_version")
        if binding_version == "sentientos.rootless_experimental_cognition_session:v2":
            required = required | {"process_instance_digest"}
        digests = ("preregistration_digest", "model_manifest_digest",
            "runtime_bundle_digest", "active_model_identity_digest")
        runtime_digest = semantic_digest(dict(runtime_bundle))
        if (set(session_binding) != required
                or binding_version not in {
                    "sentientos.rootless_experimental_cognition_session:v1",
                    "sentientos.rootless_experimental_cognition_session:v2"}
                or (binding_version.endswith(":v2")
                    and (session_binding.get("purpose")
                            != ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_PURPOSE
                        or not isinstance(session_binding.get(
                            "process_instance_digest"), str)
                        or not re.fullmatch(r"[0-9a-f]{64}",
                            session_binding["process_instance_digest"])
                        or session_binding["process_instance_digest"]
                            != rootless_process_instance_digest()))
                or not isinstance(session_binding.get("session_id"), str)
                or not session_binding["session_id"].startswith(
                    "rootless-cognition-session-")
                or not isinstance(session_binding.get("run_id"), str)
                or not session_binding["run_id"].startswith(
                    "rootless-cognition-cycle-")
                or any(not isinstance(session_binding.get(key), str)
                    or not re.fullmatch(r"[0-9a-f]{64}", session_binding[key])
                    for key in digests)
                or session_binding.get("purpose")
                    != ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_PURPOSE
                or session_binding.get("production_authority") is not False
                or session_binding.get("eligible_as_production_serving_evidence") is not False
                or session_binding.get("model_manifest_digest")
                    != (identity_payload.get("semantic_artifact_identity", "")
                        .removeprefix("sha256:"))
                or session_binding.get("runtime_bundle_digest") != runtime_digest
                or session_binding.get("active_model_identity_digest")
                    != semantic_digest({"identity": dict(identity_payload)})
                or session_binding.get("preregistration_digest")
                    != semantic_digest(dict(preregistration))
                or preregistration.get("session_id") != session_binding.get("session_id")
                or preregistration.get("run_id") != session_binding.get("run_id")
                or preregistration.get("model_identity_digest")
                    != semantic_digest({"identity": dict(identity_payload)})
                or preregistration.get("runtime_bundle_digest") != runtime_digest):
            raise RootlessExperimentalError(
                "epistemic_session_evidence_binding_mismatch")
        self.experimental_profile = "developmental_cognition_cycle"
        self.session_binding = dict(session_binding)
        self.active_model_identity = dict(identity_payload)
        self.authority_map = authority
        self.worker = worker
        candidate = worker.config.candidates[identity.candidate_index]
        configuration_payload = candidate_configuration_payload(
            candidate, worker.config, identity.engine)
        configuration_digest = candidate_configuration_digest_from_payload(
            configuration_payload)
        if configuration_digest != identity.configuration_digest:
            raise RootlessExperimentalError(
                "ollama_experimental_existing_invoker_configuration_mismatch")
        self.active_model_configuration_observation = {
            "schema_version": "sentientos.active_model_configuration_observation:v1",
            "configuration_digest": configuration_digest,
            "payload": configuration_payload,
        }
        self.invoker = invoker
        self.runtime_root = Path(runtime_root).resolve()
        try:
            self.runtime_root.relative_to(self.root.resolve())
        except ValueError as exc:
            raise RootlessExperimentalError(
                "developmental_session_receipt_root_outside_session") from exc
        self.model_manifest = {
            "manifest_digest": session_binding["model_manifest_digest"],
            "artifact_sha256": session_binding["model_manifest_digest"],
            "model_id": getattr(identity, "semantic_artifact_identity", "unknown"),
            "schema_version": "sentientos.ollama_local_manifest_observation:v1"}
        self.runtime_bundle = dict(runtime_bundle)
        self.runtime_bundle_digest = runtime_digest
        self._allowed_purposes = frozenset(allowed)
        self._max_input_chars = ROOTLESS_DEVELOPMENTAL_MAX_INPUT_CHARS
        self._max_output_chars = 131072
        self._max_new_tokens = 512
        self._max_timeout_seconds = MAX_CALL_TIMEOUT_SECONDS
        self._max_calls = ROOTLESS_DEVELOPMENTAL_MAX_CALLS
        self._correlations = set()
        self._closed = False
        self._preregistration_bound = True
        # The existing runner owns the invocation governor and lifecycle.
        self._governance_context = cast(Any, nullcontext())
        self._governance_context.__enter__()
        return self

    @property
    def model(self) -> Any:
        """Expose the current runner model through the bounded session."""
        return self.invoker.model

    @model.setter
    def model(self, value: Any) -> None:
        identity = getattr(value, "active_identity", None)
        if (identity is None or identity.to_dict() != self.active_model_identity):
            raise RootlessExperimentalError(
                "ollama_experimental_session_model_switch_out_of_scope")
        self.invoker.model = value
        self.worker = value

    def release_model_residency(self, **kwargs: Any) -> Any:
        return self.invoker.release_model_residency(**kwargs)

    def preload_model_residency(self, **kwargs: Any) -> Any:
        return self.invoker.preload_model_residency(**kwargs)

    def cancel_pending_generation(self) -> bool:
        cancel = getattr(self.invoker, "cancel_pending_generation", None)
        return cancel() is True if callable(cancel) else False

    def register_evidence_sink(self, sink: Any) -> None:
        register = getattr(self.invoker, "register_evidence_sink", None)
        if callable(register):
            register(sink)

    def build_request(self, **kwargs: Any) -> Any:
        purpose = kwargs.get("purpose")
        prompt = kwargs.get("prompt")
        linkage = kwargs.get("linkage")
        budget = kwargs.get("budget")
        correlation = kwargs.get("correlation_id")
        if (self._closed
                or purpose not in self._allowed_purposes
                or not isinstance(prompt, str)
                or len(prompt) > self._max_input_chars
                or not isinstance(linkage, Mapping)
                or not isinstance(correlation, str) or not correlation
                or correlation in self._correlations
                or (budget is not None and (
                    budget.max_input_chars > self._max_input_chars
                    or budget.max_output_chars > self._max_output_chars
                    or budget.max_new_tokens > self._max_new_tokens
                    or budget.timeout_seconds > self._max_timeout_seconds
                    or budget.max_calls_per_correlation != 1))):
            raise RootlessExperimentalError("ollama_experimental_session_request_out_of_scope")
        return self.invoker.build_request(**{
            **kwargs,
            "linkage": {**dict(linkage),
                "rootless_experimental_session": self.session_binding},
        })

    def invoke(self, request: Any, **kwargs: Any) -> Any:
        if (self._closed
                or request.purpose not in self._allowed_purposes
                or request.linkage.get("rootless_experimental_session")
                    != self.session_binding
                or request.correlation_id in self._correlations
                or request.budget.max_calls_per_correlation != 1
                or request.budget.max_new_tokens > self._max_new_tokens
                or request.budget.max_input_chars > self._max_input_chars
                or request.budget.max_output_chars > self._max_output_chars
                or request.budget.timeout_seconds > self._max_timeout_seconds
                or len(self._correlations) >= self._max_calls):
            raise RootlessExperimentalError("ollama_experimental_session_invocation_out_of_scope")
        if kwargs.get("persist", True) is not True:
            raise RootlessExperimentalError("developmental_session_receipt_custody_required")
        self._correlations.add(request.correlation_id)
        return self.invoker.invoke(request, **kwargs)

    def verify_persisted_invocation_receipt(
            self, receipt_id: str, receipt_digest: str, **expected: Any) -> Mapping[str, Any]:
        if not isinstance(receipt_id, str) or not ROOTLESS_RECEIPT_ID_RE.fullmatch(receipt_id):
            raise RootlessExperimentalError("developmental_receipt_identity_invalid")
        payload = _read_json(self.runtime_root / "receipts" / f"{receipt_id}.json",
            max_bytes=MAX_RECORD_BYTES)
        valid, _reasons = validate_receipt(payload)
        request = payload.get("request")
        linkage = request.get("linkage") if isinstance(request, Mapping) else None
        if (not valid or payload.get("receipt_id") != receipt_id
                or payload.get("receipt_digest") != receipt_digest
                or not isinstance(request, Mapping)
                or request.get("purpose")
                    not in self._allowed_purposes
                or request.get("active_model_identity") != self.active_model_identity
                or not isinstance(linkage, Mapping)
                or linkage.get("rootless_experimental_session") != self.session_binding
                or request.get("request_id") != expected.get("expected_request_id",
                    request.get("request_id"))
                or request.get("request_digest") != expected.get(
                    "expected_request_digest", request.get("request_digest"))):
            raise RootlessExperimentalError("developmental_receipt_verification_failed")
        if (expected.get("expected_active_model_identity") is not None
                and expected["expected_active_model_identity"] != self.active_model_identity):
            raise RootlessExperimentalError("developmental_receipt_model_identity_mismatch")
        return payload

    def verify_historical_invocation_receipt(
            self, receipt_id: str, receipt_digest: str, *,
            expected_request_id: str, expected_request_digest: str,
            expected_active_model_identity: Mapping[str, Any]
            ) -> Mapping[str, Any]:
        """Verify a retained receipt against its own prior session binding.

        Historical cognition may have been produced by a different session or
        model. The receipt must still validate independently and bind exactly to
        the observation's request and recorded model identity.
        """
        return verify_rootless_historical_invocation_receipt(
            cycle_root=self.root, receipt_id=receipt_id,
            receipt_digest=receipt_digest,
            expected_request_id=expected_request_id,
            expected_request_digest=expected_request_digest,
            expected_active_model_identity=expected_active_model_identity)

    def measured_process_resources(self) -> Mapping[str, Any]:
        return {"measurement_source":
            "Ollama process telemetry not sampled per invocation",
            "platform": "linux", "peak_rss_bytes": None,
            "worker_user_cpu_seconds": None, "worker_system_cpu_seconds": None,
            "measurement_scope": "external_model_server_not_per_invocation"}

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            resident = self.worker.is_resident()
            if resident is True:
                receipt = self.invoker.release_model_residency(
                    reason_code=("rootless_experimental_developmental_complete"
                        if self.experimental_profile == "developmental_cognition_cycle"
                        else "rootless_experimental_epistemic_complete"))
                if receipt.status != "released":
                    raise RootlessExperimentalError(
                        "ollama_governed_release_unconfirmed")
            elif resident is not False:
                raise RootlessExperimentalError(
                    "ollama_residency_observation_unavailable")
        finally:
            self._governance_context.__exit__(None, None, None)


class RootlessExperimentalOllamaDevelopmentalSession(
        RootlessExperimentalOllamaEpistemicSession):
    """Governed Ollama session restricted to resident developmental cognition purposes."""

    def __init__(self, *, model_manifest_path: Path, model_name: str,
                 root: Path, session_binding: Mapping[str, Any],
                 kernel_factory: Any | None = None,
                 gpu_layers: int = 99,
                 max_new_tokens: int | None = None) -> None:
        super().__init__(model_manifest_path=model_manifest_path, model_name=model_name,
            root=root, session_binding=session_binding, kernel_factory=kernel_factory,
            developmental_cycle=True, gpu_layers=gpu_layers,
            max_new_tokens=max_new_tokens)
