import os
import subprocess
import sys
from types import SimpleNamespace

import pytest

pytestmark = pytest.mark.no_legacy_skip

from sentientos.local_model_authority import (
    ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES,
    ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_COMPANION_INVOCATION_PURPOSES,
    ROOTLESS_EXPERIMENTAL_EPISTEMIC_PURPOSE,
)
from sentientos.rootless_experimental_local_model import RootlessExperimentalError
from sentientos.rootless_experimental_ollama_epistemic_session import (
    MAX_NEW_TOKENS, MAX_OUTPUT_CHARS, MAX_PROMPT_CHARS,
    ROOTLESS_DEVELOPMENTAL_MAX_CALLS,
    ROOTLESS_DEVELOPMENTAL_MAX_INPUT_CHARS,
    ROOTLESS_OLLAMA_CPU_THREADS,
    _rootless_ollama_model_options, rootless_process_instance_digest,
    RootlessExperimentalOllamaEpistemicSession,
    RootlessExperimentalOllamaDevelopmentalSession,
)




def test_process_instance_digest_is_stable_and_distinguishes_child_process():
    current = rootless_process_instance_digest()
    assert current == rootless_process_instance_digest()
    assert len(current) == 64
    assert all(char in "0123456789abcdef" for char in current)
    if os.name != "posix":
        pytest.skip("child process identity test requires POSIX /proc")
    code = ("from sentientos.rootless_experimental_ollama_epistemic_session "
        "import rootless_process_instance_digest; "
        "print(rootless_process_instance_digest())")
    child = subprocess.check_output([sys.executable, "-c", code],
        text=True).strip()
    assert len(child) == 64
    assert child != current


class _Invoker:
    def build_request(self, **kwargs):
        return SimpleNamespace(**kwargs)

    def invoke(self, request, **kwargs):
        return (request, kwargs)


def _session(*, developmental):
    session = object.__new__(RootlessExperimentalOllamaEpistemicSession)
    session._closed = False
    session._correlations = set()
    session._allowed_purposes = frozenset(
        ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES
        if developmental else (ROOTLESS_EXPERIMENTAL_EPISTEMIC_PURPOSE,))
    session._max_input_chars = (ROOTLESS_DEVELOPMENTAL_MAX_INPUT_CHARS
        if developmental else MAX_PROMPT_CHARS)
    session._max_output_chars = 4000 if developmental else MAX_OUTPUT_CHARS
    session._max_new_tokens = 512 if developmental else MAX_NEW_TOKENS
    session._max_timeout_seconds = 120 if developmental else 180
    session._max_calls = ROOTLESS_DEVELOPMENTAL_MAX_CALLS if developmental else 4
    session.session_binding = {"purpose": "test"}
    session.invoker = _Invoker()
    return session


def _kwargs(purpose, correlation, *, input_chars=128, output_chars=256,
        tokens=16, timeout=10):
    return {
        "purpose": purpose,
        "prompt": "p" * input_chars,
        "caller": "rootless-test-controller",
        "correlation_id": correlation,
        "budget": SimpleNamespace(max_input_chars=input_chars,
            max_output_chars=output_chars, max_new_tokens=tokens,
            timeout_seconds=timeout, max_calls_per_correlation=1),
        "linkage": {"source": "test"},
    }


def test_rootless_ollama_backend_is_bounded_to_cpu():
    options = _rootless_ollama_model_options(
        model_name="hermes-fixture", manifest_digest="a" * 64)

    assert options["num_gpu"] == 0
    assert options["num_thread"] == ROOTLESS_OLLAMA_CPU_THREADS == 5
    assert options["manifest_sha256"] == "a" * 64
    assert options["model"] == "hermes-fixture"


def test_rootless_ollama_gpu_placement_requires_bounded_explicit_selection():
    from sentientos.rootless_experimental_local_model import RootlessExperimentalError

    options = _rootless_ollama_model_options(model_name="hermes-fixture",
        manifest_digest="a" * 64, gpu_layers=99)
    assert options["num_gpu"] == 99
    with pytest.raises(RootlessExperimentalError,
            match="ollama_gpu_layer_limit_invalid"):
        _rootless_ollama_model_options(model_name="hermes-fixture",
            manifest_digest="a" * 64, gpu_layers=129)


def test_developmental_ollama_session_forwards_explicit_gpu_layers(monkeypatch,
        tmp_path):
    import sentientos.rootless_experimental_ollama_epistemic_session as module

    captured = {}

    def base_init(self, **kwargs):
        captured.update(kwargs)

    monkeypatch.setattr(module.RootlessExperimentalOllamaEpistemicSession,
        "__init__", base_init)
    result = RootlessExperimentalOllamaDevelopmentalSession(
        model_manifest_path=tmp_path / "manifest.json",
        model_name="hermes-fixture", root=tmp_path,
        session_binding={}, gpu_layers=48)

    assert isinstance(result, RootlessExperimentalOllamaDevelopmentalSession)
    assert captured["developmental_cycle"] is True
    assert captured["gpu_layers"] == 48



def test_existing_companion_invoker_is_bound_to_rootless_receipt_custody(
        tmp_path, monkeypatch):
    from sentientos.local_runtime_provisioning import semantic_digest
    from sentientos.config import ModelCandidate, ModelConfig
    from sentientos.local_model import (
        ActiveModelIdentity, candidate_configuration_digest)
    import sentientos.rootless_experimental_ollama_epistemic_session as module
    import sentientos.rootless_experimental_local_model as local_model

    workspace = tmp_path / "workspace"
    monkeypatch.setattr(local_model, "WORKSPACE_ROOT", workspace)
    experiment_root = workspace / "sentientos-data" / "rootless-experimental"
    session_root = experiment_root / "live-companion-sessions" / "rootless-cognition-cycle-test"
    runtime_root = session_root / "inference-custody"
    runtime_root.mkdir(parents=True)
    model_digest = "a" * 64
    candidate = ModelCandidate(path=None, engine="ollama", name="fixture")
    model_config = ModelConfig(candidates=[candidate])
    configuration_digest = candidate_configuration_digest(
        candidate, model_config, "ollama")
    identity = ActiveModelIdentity(
        engine="ollama", resolved_artifact_path=None,
        semantic_artifact_identity="sha256:" + model_digest,
        model_content_sha256=model_digest, artifact_size_bytes=1,
        sidecar_metadata_digest=None, configuration_digest=configuration_digest,
        candidate_index=0, posture="development_only", fallback=False)
    identity_payload = identity.to_dict()
    model = SimpleNamespace(active_identity=identity, config=model_config)
    purpose = ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES[1]
    allowed_purposes = ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_COMPANION_INVOCATION_PURPOSES

    class Authority:
        def record_for_active_identity(self, active_identity, requested):
            return (object() if active_identity is identity
                and requested in allowed_purposes else None)

    invoker = _Invoker()
    invoker.model = model
    invoker.authority_map = Authority()
    invoker.runtime_root = runtime_root
    runtime_bundle = {"backend": "ollama-loopback", "version": "test",
        "model_manifest_digest": model_digest,
        "runtime_attestation": "local_observation_only"}
    preregistration = {
        "schema_version": "sentientos.live_companion_developmental_preregistration:v1",
        "session_id": "rootless-cognition-session-test",
        "run_id": "rootless-cognition-cycle-test",
        "model_identity_digest": semantic_digest({"identity": identity_payload}),
        "runtime_bundle_digest": semantic_digest(runtime_bundle),
        "allowed_invocation_purposes": list(allowed_purposes),
    }
    binding = {
        "schema_version": "sentientos.rootless_experimental_cognition_session:v1",
        "session_id": preregistration["session_id"],
        "run_id": preregistration["run_id"],
        "preregistration_digest": semantic_digest(preregistration),
        "model_manifest_digest": model_digest,
        "runtime_bundle_digest": semantic_digest(runtime_bundle),
        "active_model_identity_digest": semantic_digest({"identity": identity_payload}),
        "purpose": "rootless_experimental_developmental_cognition_cycle",
        "production_authority": False,
        "eligible_as_production_serving_evidence": False,
    }
    session = RootlessExperimentalOllamaEpistemicSession.wrap_existing_developmental_invoker(
        invoker=invoker, root=session_root, workspace_root=workspace,
        session_binding=binding, runtime_bundle=runtime_bundle,
        preregistration=preregistration, allowed_purposes=allowed_purposes)
    with pytest.raises(RootlessExperimentalError,
            match="epistemic_session_evidence_binding_mismatch"):
        RootlessExperimentalOllamaEpistemicSession.wrap_existing_developmental_invoker(
            invoker=invoker, root=session_root, workspace_root=workspace,
            session_binding=binding, runtime_bundle=runtime_bundle,
            preregistration={**preregistration, "run_id": "different-run"},
            allowed_purposes=allowed_purposes)
    with pytest.raises(RootlessExperimentalError,
            match="ollama_experimental_existing_invoker_authority_mismatch"):
        RootlessExperimentalOllamaEpistemicSession.wrap_existing_developmental_invoker(
            invoker=invoker, root=session_root, workspace_root=workspace,
            session_binding=binding, runtime_bundle=runtime_bundle,
            preregistration={**preregistration,
                "allowed_invocation_purposes": list(allowed_purposes[:-1])},
            allowed_purposes=allowed_purposes)
    kwargs = _kwargs(purpose, "bounded-call")
    request = session.build_request(**kwargs)
    assert request.linkage["rootless_experimental_session"] == binding
    assert session.invoke(request)[0] is request
    for index, admitted_purpose in enumerate(allowed_purposes):
        if admitted_purpose == purpose:
            continue
        admitted = session.build_request(**_kwargs(
            admitted_purpose, f"bounded-call-{index}"))
        assert admitted.linkage["rootless_experimental_session"] == binding
        session.invoke(admitted)
    assert session.model is model
    session.model = model
    assert invoker.model is model
    with pytest.raises(RootlessExperimentalError,
            match="ollama_experimental_session_model_switch_out_of_scope"):
        session.model = SimpleNamespace(active_identity=SimpleNamespace(
            to_dict=lambda: {**identity_payload, "model_content_sha256": "0" * 64}))

    receipt_id = "lmrec-" + "c" * 24
    receipt_digest = "d" * 64
    receipt = {"receipt_id": receipt_id, "receipt_digest": receipt_digest,
        "status": "admitted_completed", "output_digest": "e" * 64,
        "request": {"request_id": "request-1", "request_digest": "f" * 64,
            "purpose": purpose, "active_model_identity": identity_payload,
            "linkage": {"rootless_experimental_session": binding}}}
    monkeypatch.setattr(module, "_read_json", lambda *args, **kwargs: receipt)
    monkeypatch.setattr(module, "validate_receipt", lambda value: (True, ()))
    verified = session.verify_persisted_invocation_receipt(
        receipt_id, receipt_digest, expected_request_id="request-1",
        expected_request_digest="f" * 64,
        expected_active_model_identity=identity_payload)
    assert verified is receipt

    from sentientos.resident_developmental_cognition import (
        ResidentDevelopmentalCognitionOwner,
    )
    owner = object.__new__(ResidentDevelopmentalCognitionOwner)
    owner.invocation_receipt_verifier = session
    owner.invoker = session
    observation = {
        "active_model_identity": identity_payload,
        "request_id": "request-1",
        "request_digest": "f" * 64,
        "inference_receipt_id": receipt_id,
        "inference_receipt_digest": receipt_digest,
        "output_digest": "e" * 64,
    }
    assert owner._verify_observation_invocation(observation) is receipt

    historical_binding = {**binding,
        "session_id": "rootless-cognition-session-" + "b" * 20,
        "run_id": "rootless-cognition-cycle-" + "b" * 20}
    historical_receipt = {**receipt, "request": {**receipt["request"],
        "linkage": {"rootless_experimental_session": historical_binding}}}
    monkeypatch.setattr(module, "_read_json",
        lambda *args, **kwargs: historical_receipt)
    assert session.verify_historical_invocation_receipt(
        receipt_id, receipt_digest, expected_request_id="request-1",
        expected_request_digest="f" * 64,
        expected_active_model_identity=identity_payload) is historical_receipt
    assert owner._verify_observation_invocation(observation) is historical_receipt

    with pytest.raises(RootlessExperimentalError,
            match="ollama_experimental_session_request_out_of_scope"):
        session.build_request(**_kwargs("avatar_renderer_command", "out-of-scope"))
    forged = {**receipt, "request": {**receipt["request"],
        "linkage": {"rootless_experimental_session": {**binding,
            "session_id": "rootless-cognition-session-other"}}}}
    monkeypatch.setattr(module, "_read_json", lambda *args, **kwargs: forged)
    with pytest.raises(RootlessExperimentalError,
            match="developmental_receipt_verification_failed"):
        session.verify_persisted_invocation_receipt(
            receipt_id, receipt_digest, expected_request_id="request-1",
            expected_request_digest="f" * 64)

def test_ollama_epistemic_profile_accepts_only_epistemic_authority():
    session = _session(developmental=False)
    request = session.build_request(**_kwargs(
        ROOTLESS_EXPERIMENTAL_EPISTEMIC_PURPOSE, "epistemic-call",
        timeout=180))
    assert request.purpose == ROOTLESS_EXPERIMENTAL_EPISTEMIC_PURPOSE
    assert request.linkage["rootless_experimental_session"] == session.session_binding
    result = session.invoke(request)
    assert result[0] is request
    rejected = session.build_request(**_kwargs(
        ROOTLESS_EXPERIMENTAL_EPISTEMIC_PURPOSE, "wrong-invoke"))
    rejected.purpose = ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES[0]
    with pytest.raises(RootlessExperimentalError,
            match="ollama_experimental_session_invocation_out_of_scope"):
        session.invoke(rejected)
    with pytest.raises(RootlessExperimentalError,
            match="ollama_experimental_session_request_out_of_scope"):
        session.build_request(**_kwargs(
            ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES[0],
            "wrong-profile"))
    with pytest.raises(RootlessExperimentalError,
            match="ollama_experimental_session_request_out_of_scope"):
        session.build_request(**_kwargs(
            ROOTLESS_EXPERIMENTAL_EPISTEMIC_PURPOSE, "epistemic-timeout-over",
            timeout=181))


def test_ollama_developmental_profile_retains_developmental_authority():
    session = _session(developmental=True)
    purpose = ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES[0]
    request = session.build_request(**_kwargs(purpose, "developmental-call",
        input_chars=ROOTLESS_DEVELOPMENTAL_MAX_INPUT_CHARS,
        output_chars=4000, tokens=512, timeout=120))
    session._correlations.clear()
    request.correlation_id = "invoke-call"
    request.linkage = {"rootless_experimental_session": session.session_binding}
    result = session.invoke(request)
    assert result[0] is request
    assert session._max_calls == ROOTLESS_DEVELOPMENTAL_MAX_CALLS


def test_ollama_epistemic_profile_enforces_epistemic_resource_envelope():
    session = _session(developmental=False)
    with pytest.raises(RootlessExperimentalError,
            match="ollama_experimental_session_request_out_of_scope"):
        session.build_request(**_kwargs(ROOTLESS_EXPERIMENTAL_EPISTEMIC_PURPOSE,
            "over-limit", input_chars=MAX_PROMPT_CHARS + 1))


def test_ollama_epistemic_profile_accepts_complete_resident_prompt():
    session = _session(developmental=False)
    request = session.build_request(**_kwargs(
        ROOTLESS_EXPERIMENTAL_EPISTEMIC_PURPOSE, "resident-prompt",
        input_chars=16_544))

    assert len(request.prompt) == 16_544
