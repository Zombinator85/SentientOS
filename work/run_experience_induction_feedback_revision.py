"""Run and score a verifier-feedback revision experiment.

Each fresh target gets one initial Reflexion proposal. Two second-pass calls
see that same proposal and history: one receives self-review instructions
alone, and one also receives an independently derived support-rule mismatch
count. No hidden key is available until all three receipts are verified.
"""
from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import stat
import sys
import urllib.parse
import urllib.request
import uuid
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work import experience_induction_target_evaluation as target

_CALLS = ("initial_proposal", "self_review", "verifier_feedback")
_PROTOCOL = {
    "schema_version": "sentientos.experience_induction_feedback_revision_protocol:v1",
    "initial_arm": "reflexion_answer_check",
    "review_control": "same_initial_proposal_no_external_rule_audit_result",
    "review_treatment": "same_initial_proposal_with_support_rule_mismatch_count",
    "support_rule_class": "integer_affine_from_two_distinct_positive_rows",
    "feedback_discloses_rule_parameters": False,
    "feedback_discloses_expected_probe_outputs": False,
    "answer_key_read_before_receipt_verification": False,
}


def _json_digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(json.dumps(value, ensure_ascii=False,
        sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def _parse_answers(text: object, *, probe_count: int) -> list[int | None]:
    if not isinstance(text, str):
        raise ValueError("feedback_revision_output_missing")
    from sentientos.strict_json import strict_json_loads
    value = strict_json_loads(text)
    if (not isinstance(value, dict) or set(value) != {"answers"}
            or not isinstance(value["answers"], list)
            or len(value["answers"]) != probe_count
            or any(x is not None and type(x) is not int for x in value["answers"])):
        raise ValueError("feedback_revision_answer_contract_invalid")
    return value["answers"]


def _derive_support_rule(request: dict[str, Any]) -> tuple[int, int, list[int]]:
    descriptor = request.get("task_descriptor")
    support = request.get("target_support_examples")
    if (not isinstance(descriptor, dict)
            or descriptor.get("task_family_id") != "integer_affine_prediction"
            or not isinstance(support, list) or len(support) != 2):
        raise ValueError("feedback_revision_support_contract_invalid")
    if any(not isinstance(row, dict)
            or type(row.get("probe_input")) is not int
            or type(row.get("observed_answer")) is not int
            or row.get("evaluator_correct") is not True for row in support):
        raise ValueError("feedback_revision_support_row_invalid")
    (x1, y1), (x2, y2) = ((row["probe_input"], row["observed_answer"])
        for row in support)
    dx, dy = x2 - x1, y2 - y1
    if dx == 0 or dy % dx:
        raise ValueError("feedback_revision_integer_affine_rule_unidentified")
    multiplier, offset = dy // dx, y1 - (dy // dx) * x1
    if any(multiplier * row["probe_input"] + offset
            != row["observed_answer"] for row in support):
        raise ValueError("feedback_revision_support_rule_mismatch")
    probes = descriptor.get("probe_inputs")
    if (not isinstance(probes, list) or len(probes) != descriptor.get("probe_count")
            or any(type(x) is not int for x in probes)
            or set(probes).intersection({x1, x2})):
        raise ValueError("feedback_revision_probe_contract_invalid")
    return multiplier, offset, probes


def _private(path: Path) -> Path:
    return target._private(path)


def _existing_private(path: Path) -> Path:
    if path.is_symlink():
        raise ValueError("feedback_revision_private_directory_invalid")
    resolved = path.resolve(strict=True)
    if (not resolved.is_dir()
            or resolved.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
        raise ValueError("feedback_revision_private_directory_invalid")
    return resolved


def run(*, heldout_root: Path, freeze_root: Path, workspace: Path,
        manifest: Path, tokenizer: Path, model: Path,
        api_base: str = "http://127.0.0.1:11434",
        gpu_layers: int = 40,
        feedback_mode: str = "mismatch_count",
        tokenizer_url: str | None = None) -> dict[str, Any]:
    """Run proposal, self-review, and verifier-feedback calls in governed custody."""
    workspace = workspace.resolve(strict=True)
    os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"] = str(workspace)
    from sentientos.local_model_authority import (
        ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_PURPOSE,
        ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES,
    )
    from sentientos.local_runtime_provisioning import semantic_digest
    from sentientos.governed_local_model_invocation import LocalModelInvocationBudget
    from sentientos.rootless_experimental_local_model import (
        EXPERIMENT_ROOT, verify_private_experiment_directory,
    )
    from sentientos.rootless_experimental_ollama_epistemic_session import (
        RootlessExperimentalOllamaEpistemicSession,
    )
    from work.audit_token_matched_representation_prompts import (
        _render_pinned_hermes_prompt,
    )

    heldout_root = heldout_root.resolve(strict=True)
    freeze_root = freeze_root.resolve(strict=True)
    verify_private_experiment_directory(heldout_root)
    verify_private_experiment_directory(freeze_root)
    verify_private_experiment_directory(workspace)
    if feedback_mode not in {"mismatch_count", "disclose_rule"}:
        raise ValueError("feedback_revision_mode_invalid")
    protocol = dict(_PROTOCOL)
    protocol["tokenizer_backend"] = ("llama.cpp_server_tokenize_endpoint"
        if tokenizer_url is not None else "llama-tokenize_cli")
    protocol["tokenizer_service_runtime_identity_attested"] = (
        False if tokenizer_url is not None else None)
    protocol["tokenizer_service_model_identity_attested"] = (
        False if tokenizer_url is not None else None)
    if feedback_mode == "disclose_rule":
        protocol["review_treatment"] = (
            "same_initial_proposal_with_support_derived_rule_parameters")
    plan = target._read(heldout_root / "heldout-plan.json")
    plan_body = dict(plan); plan_digest = plan_body.pop("plan_digest", None)
    request_path = heldout_root / "target-request" / "target-request.json"
    request = target._read(request_path)
    request_digest = _json_digest({k: v for k, v in request.items()
        if k != "request_digest"})
    if (plan_digest != target._digest(plan_body)
            or plan.get("target_probe_count") != 12
            or plan.get("target_keys_separate_from_request") is not True
            or plan.get("target_request_exposed_to_candidate_induction") is not False
            or plan.get("prior_target_probe_overlap_count") != 0
            or hashlib.sha256(request_path.read_bytes()).hexdigest()
                != plan.get("target_public_request_file_sha256")
            or request.get("answer_keys_included") is not False
            or request.get("target_probes_included") is not True
            or request.get("candidate_authority") is not False
            or request.get("resident_integration") is not False):
        raise ValueError("feedback_revision_heldout_binding_invalid")
    multiplier, offset, probes = _derive_support_rule(request)
    support_rule_candidate_digest = None
    if feedback_mode == "disclose_rule":
        candidate_path = heldout_root / "support-rule-application-candidate.json"
        candidate = target._read(candidate_path)
        from work.verified_support_rule_application import verify_candidate
        verify_candidate(candidate, request)
        candidate_rule = candidate.get("prescriptive_rule", {})
        if (candidate_rule.get("multiplier") != multiplier
                or candidate_rule.get("offset") != offset
                or candidate.get("target_task_digest") != plan.get("task_digest")):
            raise ValueError("feedback_revision_support_rule_candidate_mismatch")
        support_rule_candidate_digest = candidate.get("candidate_digest")
        protocol["support_rule_application_candidate_digest"] = (
            support_rule_candidate_digest)
    if (plan.get("support_target_probe_overlap_count") != 0
            or plan.get("target_support_example_count") != 2
            or plan.get("target_support_example_digest")
                != target._digest(request["target_support_examples"])):
        raise ValueError("feedback_revision_support_plan_invalid")

    freeze = target._read(freeze_root / "freeze.json")
    freeze_body = dict(freeze); freeze_digest = freeze_body.pop("freeze_digest", None)
    prompt_audit = target._read(freeze_root / "audit.json")
    audit_body = dict(prompt_audit); audit_digest = audit_body.pop("audit_digest", None)
    if (freeze_digest != target._digest(freeze_body)
            or freeze.get("arms") != list(target._ARMS)
            or freeze.get("target_task_digest") != plan.get("task_digest")
            or freeze.get("heldout_plan_digest") != plan.get("plan_digest")
            or prompt_audit.get("freeze_digest") != freeze_digest
            or audit_digest != target._digest(audit_body)
            or prompt_audit.get("status") != "pinned_hermes_prompt_token_parity_verified"
            or prompt_audit.get("arm_token_counts") != {
                arm: freeze.get("common_input_token_count") for arm in target._ARMS}
            or freeze.get("answer_key_read") is not False
            or freeze.get("inference_performed") is not False
            or not 0 <= gpu_layers <= 128):
        raise ValueError("feedback_revision_frozen_prompt_invalid")
    if (freeze.get("target_request_digest") != request_digest
            or freeze.get("target_support_example_digest")
                != target._digest(request["target_support_examples"])):
        raise ValueError("feedback_revision_freeze_request_binding_invalid")

    parsed = urllib.parse.urlsplit(api_base)
    try:
        addr, port = ipaddress.ip_address(parsed.hostname or ""), parsed.port
    except ValueError:
        raise ValueError("feedback_revision_endpoint_invalid") from None
    if (parsed.scheme != "http" or not addr.is_loopback or port not in {11434, 11435}
            or parsed.username or parsed.password or parsed.path not in {"", "/"}
            or parsed.query or parsed.fragment):
        raise ValueError("feedback_revision_endpoint_invalid")
    api_base = f"http://{addr}:{port}"
    if manifest.is_symlink() or not manifest.is_file() or target._sha(manifest) != target._MANIFEST_DIGEST:
        raise ValueError("feedback_revision_model_manifest_invalid")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(urllib.request.Request(api_base + "/api/tags"), timeout=5) as response:
        tags = json.loads(response.read(1_048_576).decode())
    if sum(isinstance(row, dict) and row.get("name") == target._MODEL_TAG
            and row.get("digest") == target._MANIFEST_DIGEST.removeprefix("sha256:")
            for row in tags.get("models", [])) != 1:
        raise ValueError("feedback_revision_model_tag_mismatch")
    with opener.open(urllib.request.Request(api_base + "/api/version"), timeout=5) as response:
        version = str(json.loads(response.read(4096).decode()).get("version", "unknown"))

    prompt_root = freeze_root / "prompts"
    verify_private_experiment_directory(prompt_root)
    initial_arm = protocol["initial_arm"]
    initial_path = prompt_root / (initial_arm + ".txt")
    if (initial_path.is_symlink()
            or target._sha(initial_path) != freeze.get("prompt_file_digests", {}).get(initial_arm)):
        raise ValueError("feedback_revision_initial_prompt_changed")
    initial_prompt = initial_path.read_bytes().decode("utf-8", "strict")
    initial_rendered = _render_pinned_hermes_prompt(template_digest=target._TEMPLATE_DIGEST,
        system_content=b"", user_content=initial_prompt.encode())
    initial_prompt_digest = "sha256:" + hashlib.sha256(initial_rendered).hexdigest()
    if initial_prompt_digest != freeze.get("rendered_prompt_digests", {}).get(initial_arm):
        raise ValueError("feedback_revision_initial_prompt_digest_invalid")

    rootless = EXPERIMENT_ROOT.resolve(strict=True)
    if workspace not in rootless.parents or manifest.resolve(strict=True).parent != (
            rootless / "ollama-model-manifests"):
        raise ValueError("feedback_revision_workspace_binding_invalid")
    run_root = _private(rootless / ("experience-induction-feedback-revision-" + uuid.uuid4().hex[:16]))
    if tokenizer_url is not None:
        # Fail before consuming the held-out block if the warm tokenizer service
        # is unavailable or incompatible. Subsequent count requests reuse it.
        target._token_count(b"", tokenizer=tokenizer, model=model,
            temp=run_root, tokenizer_url=tokenizer_url)
    runtime = {"backend": "ollama-loopback", "api_base": api_base,
        "version": version, "model_manifest_digest":
            target._MANIFEST_DIGEST.removeprefix("sha256:"),
        "runtime_attestation": "local_observation_only"}
    runtime_digest = semantic_digest(runtime)
    run_id = "rootless-cognition-cycle-" + uuid.uuid4().hex[:20]
    session_id = "rootless-cognition-session-" + uuid.uuid4().hex[:24]
    protocol_digest = _json_digest(protocol)
    binding = {"schema_version": "sentientos.rootless_experimental_cognition_session:v1",
        "session_id": session_id, "run_id": run_id,
        "preregistration_digest": "0" * 64,
        "model_manifest_digest": target._MANIFEST_DIGEST.removeprefix("sha256:"),
        "runtime_bundle_digest": runtime_digest, "active_model_identity_digest": "0" * 64,
        "purpose": ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_PURPOSE,
        "production_authority": False, "eligible_as_production_serving_evidence": False}
    session = RootlessExperimentalOllamaEpistemicSession(
        model_manifest_path=manifest.resolve(strict=True), model_name=target._MODEL_TAG,
        root=run_root, session_binding=binding, developmental_cycle=True,
        gpu_layers=gpu_layers, max_context_tokens=target._CONTEXT,
        max_input_chars=70000, max_new_tokens=target._NEW_TOKENS,
        ollama_api_base=api_base)
    try:
        identity = dict(session.observed_current_model_identity())
        preregistration = {"schema_version": "sentientos.experience_induction_feedback_revision_run:v1",
            "status": "three_stage_feedback_revision_frozen_protocol",
            "run_id": run_id, "session_id": session_id,
            "runtime_bundle_digest": runtime_digest,
            "heldout_plan_digest": plan.get("plan_digest"),
            "target_request_digest": freeze.get("target_request_digest"),
            "target_task_digest": freeze.get("target_task_digest"),
            "source_packet_digest": freeze.get("source_packet_digest"),
            "induction_run_digest": freeze.get("induction_run_digest"),
            "initial_freeze_digest": freeze_digest,
            "initial_arm": initial_arm,
            "initial_prompt_digest": initial_prompt_digest,
            "revision_protocol": protocol, "revision_protocol_digest": protocol_digest,
            "revision_arms": list(_CALLS[1:]), "model_identity": identity,
            "model_manifest_digest": target._MANIFEST_DIGEST.removeprefix("sha256:"),
            "template_digest": target._TEMPLATE_DIGEST,
            "tokenizer_backend": protocol["tokenizer_backend"],
            "tokenizer_service_runtime_identity_attested": protocol[
                "tokenizer_service_runtime_identity_attested"],
            "tokenizer_service_model_identity_attested": protocol[
                "tokenizer_service_model_identity_attested"],
            "model_context_tokens": target._CONTEXT,
            "max_new_tokens": target._NEW_TOKENS,
            "output_schema_digest": target._digest(target._OUTPUT_SCHEMA),
            "temperature": 0, "top_p": 1, "seed": 42,
            "gpu_layers": gpu_layers, "answer_key_read": False,
            "scoring_performed": False, "candidate_authority": False,
            "resident_integration": False}
        preregistration_digest = semantic_digest(preregistration)
        target._write(run_root / "preregistration.json", {**preregistration,
            "preregistration_digest": preregistration_digest})
        session_preregistration = {
            "schema_version": "sentientos.rootless_experimental_cognition_session_preregistration:v1",
            "run_id": run_id, "session_id": session_id,
            "model_identity": identity,
            "execution_plan_digest": preregistration_digest,
            "planned_call_count": len(_CALLS), "answer_keys_read": False,
            "candidate_authority": False, "resident_integration": False}
        target._write(run_root / "session-preregistration.json", session_preregistration)
        bound = session.bind_preregistration_digest(preregistration_digest)
        target._write(run_root / "session-binding.json", {**bound,
            "runtime_bundle": runtime, "runtime_bundle_digest": runtime_digest})
        purpose = ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES[0]
        os.environ["SENTIENTOS_HERMES_BACKEND_SEED"] = "42"
        calls: list[dict[str, Any]] = []
        prompts_root = _private(run_root / "prompts")

        def invoke(sequence: int, arm: str, prompt: str,
                prompt_digest: str, upstream: dict[str, Any]) -> dict[str, Any]:
            budget = LocalModelInvocationBudget(max_input_chars=70000,
                max_output_chars=8000, max_new_tokens=target._NEW_TOKENS,
                timeout_seconds=180, max_calls_per_correlation=1)
            request_obj = session.build_request(purpose=purpose,
                prompt=prompt,
                caller="sentientos_experience_induction_feedback_revision",
                correlation_id="exp-feedback-" + uuid.uuid4().hex[:20],
                lifecycle_phase="experimental_target_evaluation",
                expected_output_format="json", budget=budget,
                structured_output_schema=target._OUTPUT_SCHEMA,
                upstream_evidence={"revision_protocol_digest": protocol_digest,
                    "initial_freeze_digest": freeze_digest,
                    "target_request_digest": freeze["target_request_digest"],
                    **upstream},
                linkage={"experiment_run_id": run_id, "sequence": sequence,
                    "arm": arm, "target_task_digest": freeze["target_task_digest"],
                    "target_request_digest": freeze["target_request_digest"],
                    "prompt_digest": prompt_digest, "answer_keys_included": False,
                    "candidate_authority": False, "resident_integration": False})
            receipt = session.invoke(request_obj, persist=True,
                include_output_in_receipt=True)
            session.verify_persisted_invocation_receipt(receipt.receipt_id,
                receipt.receipt_digest, expected_request_id=request_obj.request_id,
                expected_request_digest=request_obj.request_digest,
                expected_active_model_identity=identity)
            row = {"sequence": sequence, "arm": arm,
                "prompt_digest": prompt_digest, "request_id": request_obj.request_id,
                "request_digest": request_obj.request_digest,
                "receipt_id": receipt.receipt_id,
                "receipt_digest": receipt.receipt_digest,
                "receipt_status": receipt.status,
                "output_digest": receipt.output_digest,
                "output_truncated": receipt.output_truncated,
                "fallback_occurred": receipt.fallback_occurred,
                "latency_ms": receipt.latency_ms}
            target._write(run_root / f"{sequence:02d}-{arm}-call.json",
                {**row, "receipt": receipt.to_dict(include_output=True)})
            calls.append(row)
            return row

        initial_file = prompts_root / "initial_proposal.txt"
        initial_file.write_text(initial_prompt, encoding="utf-8")
        os.chmod(initial_file, 0o600)
        initial = invoke(1, _CALLS[0], initial_prompt,
            initial_prompt_digest, {"initial_arm": initial_arm,
                "initial_freeze_prompt_digest": initial_prompt_digest})
        initial_call = target._read(run_root / "01-initial_proposal-call.json",
            maximum=524_288)
        initial_output = initial_call.get("receipt", {}).get("output_text")
        try:
            initial_answers = _parse_answers(initial_output, probe_count=len(probes))
        except (ValueError, json.JSONDecodeError):
            report_body = {"schema_version": "sentientos.experience_induction_feedback_revision_receipt:v1",
                "status": "initial_proposal_invalid_no_retry",
                "run_id": run_id, "preregistration_digest": preregistration_digest,
                "target_request_digest": freeze["target_request_digest"],
                "target_task_digest": freeze["target_task_digest"],
                "model_identity": identity, "planned_call_count": len(_CALLS),
                "calls": calls, "arms": list(_CALLS), "answer_key_read": False,
                "scoring_performed": False, "candidate_authority": False,
                "resident_integration": False, "run_directory": str(run_root)}
            receipt = {**report_body, "run_digest": semantic_digest(report_body)}
            target._write(run_root / "run-receipt.json", receipt)
            return {"status": report_body["status"], "run_digest": receipt["run_digest"],
                "receipt_count": len(calls), "run_directory": str(run_root)}

        answered = [(probe, answer) for probe, answer in zip(probes, initial_answers)
            if answer is not None]
        initial_prediction = [(multiplier * probe + offset)
            for probe, _ in answered]
        mismatch_count = sum(answer != expected for (_, answer), expected
            in zip(answered, initial_prediction))
        initial_answer_digest = _json_digest(initial_answers)
        common_revision = (initial_prompt.rsplit("\n\nANSWER CONTRACT\n", 1)[0]
            + "\n\nINITIAL ANSWER TO REVIEW (MODEL-PROPOSED; UNVERIFIED)\n"
            + str(initial_output)
            + "\n\nSECOND-PASS TASK\nReview the initial answers against the current task and the two "
            "verified positive support rows. Recompute any answer you believe is "
            "wrong. Return a complete replacement answer vector; preserve null "
            "only when you cannot justify an answer. Do not infer target outputs "
            "from source-task history.\n\n")
        control_text = (common_revision +
            "No independent rule-check result is supplied for this review. "
            "Use the task and positive support rows to review the initial vector.")
        if feedback_mode == "mismatch_count":
            treatment_text = (common_revision +
                "An independent developmental verifier derived a provisional "
                "integer-affine rule from the two positive support rows and checked "
                "it against both rows. Of the " + str(len(answered)) +
                " answers in the initial vector, " + str(mismatch_count) +
                " failed that support-derived rule. This feedback does not contain "
                "the rule parameters or expected probe outputs. Re-derive the rule "
                "from the support rows and correct every answer that fails it.")
        else:
            treatment_text = (common_revision +
                "An independent developmental verifier derived a provisional "
                "integer-affine rule from the two positive support rows and "
                "verified that it reproduces both rows. The rule is y = "
                + str(multiplier) + " * x + " + str(offset) + ". For each probe, "
                "apply this rule directly to calculate the answer, then replace "
                "the corresponding initial proposal. Do not copy a probe input "
                "unless the rule yields that same value. Preserve null only if "
                "the task or rule is internally inconsistent.")
        suffix = "\n\nANSWER CONTRACT\n" + request["task_descriptor"]["answer_format"]
        suffix += "\nReturn exactly the field or fields in this contract and no additional fields. Use null for an abstained answer."
        revision_prompts = {"self_review": control_text + suffix,
            "verifier_feedback": treatment_text + suffix}
        equalized, base_counts = target._equalize({arm: text.encode("utf-8")
            for arm, text in revision_prompts.items()}, tokenizer=tokenizer,
            model=model, temp=prompts_root, tokenizer_url=tokenizer_url)
        token_counts = {arm: target._token_count(content, tokenizer=tokenizer,
            model=model, temp=prompts_root, tokenizer_url=tokenizer_url)
            for arm, content in equalized.items()}
        if len(set(token_counts.values())) != 1 or next(iter(token_counts.values())) + target._NEW_TOKENS > target._CONTEXT:
            raise ValueError("feedback_revision_prompt_parity_failed")
        dynamic_digests = {}
        prompt_file_digests = {}
        for arm, content in equalized.items():
            path = prompts_root / (arm + ".txt")
            path.write_bytes(content); os.chmod(path, 0o600)
            prompt_file_digests[arm] = target._sha(path)
            rendered = _render_pinned_hermes_prompt(template_digest=target._TEMPLATE_DIGEST,
                system_content=b"", user_content=content)
            dynamic_digests[arm] = "sha256:" + hashlib.sha256(rendered).hexdigest()
        reopened_counts = {}
        reopened_digests = {}
        for arm in revision_prompts:
            path = prompts_root / (arm + ".txt")
            if path.is_symlink() or target._sha(path) != prompt_file_digests[arm]:
                raise ValueError("feedback_revision_prompt_file_changed")
            content = path.read_bytes()
            reopened_counts[arm] = target._token_count(content,
                tokenizer=tokenizer, model=model, temp=prompts_root,
                tokenizer_url=tokenizer_url)
            rendered = _render_pinned_hermes_prompt(
                template_digest=target._TEMPLATE_DIGEST,
                system_content=b"", user_content=content)
            reopened_digests[arm] = "sha256:" + hashlib.sha256(rendered).hexdigest()
        if (reopened_counts != token_counts or reopened_digests != dynamic_digests):
            raise ValueError("feedback_revision_independent_prompt_audit_failed")
        revision_audit_body = {
            "schema_version": "sentientos.experience_induction_feedback_revision_prompt_audit:v1",
            "status": "dynamic_revision_prompts_reopened_and_token_verified",
            "initial_freeze_digest": freeze_digest,
            "initial_output_digest": initial["output_digest"],
            "initial_answer_digest": initial_answer_digest,
            "revision_prompt_file_digests": prompt_file_digests,
            "revision_prompt_digests": dynamic_digests,
            "revision_arm_token_counts": reopened_counts,
            "common_input_token_count": next(iter(reopened_counts.values())),
            "tokenizer_backend": protocol["tokenizer_backend"],
            "tokenizer_service_runtime_identity_attested": protocol[
                "tokenizer_service_runtime_identity_attested"],
            "tokenizer_service_model_identity_attested": protocol[
                "tokenizer_service_model_identity_attested"],
            "answer_key_read": False, "inference_performed": False}
        revision_audit = {**revision_audit_body,
            "audit_digest": target._digest(revision_audit_body)}
        target._write(run_root / "revision-prompt-audit.json", revision_audit)
        phase2_body = {"schema_version": "sentientos.experience_induction_feedback_revision_phase2:v1",
            "status": "initial_receipt_bound_dynamic_revision_prompts_frozen",
            "run_preregistration_digest": preregistration_digest,
            "initial_call_receipt_id": initial["receipt_id"],
            "initial_call_receipt_digest": initial["receipt_digest"],
            "initial_output_digest": initial["output_digest"],
            "initial_answer_digest": initial_answer_digest,
            "support_rule_digest": _json_digest({"task_digest": freeze["target_task_digest"],
                "support_digest": target._digest(request["target_support_examples"]),
                "hypothesis_class": "integer_affine",
                "multiplier": multiplier, "offset": offset}),
            "initial_answered_count": len(answered),
            "support_rule_mismatch_count": mismatch_count,
            "revision_prompt_digests": dynamic_digests,
            "revision_prompt_audit_digest": revision_audit["audit_digest"],
            "revision_arm_order": ["self_review", "verifier_feedback"],
            "revision_arm_token_counts": token_counts,
            "base_revision_token_counts": base_counts,
            "answer_key_read": False, "candidate_authority": False,
            "resident_integration": False}
        phase2 = {**phase2_body, "phase2_digest": semantic_digest(phase2_body)}
        target._write(run_root / "phase2-preregistration.json", phase2)
        for sequence, arm in enumerate(("self_review", "verifier_feedback"), 2):
            row = invoke(sequence, arm, equalized[arm].decode("utf-8"),
                dynamic_digests[arm], {"phase2_digest": phase2["phase2_digest"],
                    "initial_output_digest": initial["output_digest"],
                    "support_rule_digest": phase2_body["support_rule_digest"]})
            if (row["receipt_status"] != "admitted_completed"
                    or row["output_truncated"] is not False
                    or row["fallback_occurred"] is not False):
                break
        complete = len(calls) == len(_CALLS) and all(
            row["receipt_status"] == "admitted_completed"
            and row["output_truncated"] is False
            and row["fallback_occurred"] is False for row in calls)
        report_body = {"schema_version": "sentientos.experience_induction_feedback_revision_receipt:v1",
            "status": "all_three_feedback_revision_calls_completed" if complete
                else "feedback_revision_incomplete_no_retry",
            "run_id": run_id, "preregistration_digest": preregistration_digest,
            "phase2_digest": phase2["phase2_digest"],
            "target_request_digest": freeze["target_request_digest"],
            "target_task_digest": freeze["target_task_digest"],
            "model_identity": identity, "planned_call_count": len(_CALLS),
            "calls": calls, "arms": list(_CALLS), "answer_key_read": False,
            "scoring_performed": False, "candidate_authority": False,
            "resident_integration": False, "run_directory": str(run_root)}
        final_receipt = {**report_body,
            "run_digest": semantic_digest(report_body)}
        target._write(run_root / "run-receipt.json", final_receipt)
        return {"status": report_body["status"],
            "run_digest": final_receipt["run_digest"],
            "receipt_count": len(calls), "run_directory": str(run_root),
            "answer_key_read": False, "scoring_performed": False}
    finally:
        session.close()


def audit_responses(*, run_root: Path) -> dict[str, Any]:
    run_root = _existing_private(run_root)
    receipt = target._read(run_root / "run-receipt.json")
    body = dict(receipt); recorded = body.pop("run_digest", None)
    from sentientos.local_runtime_provisioning import semantic_digest
    if (recorded != semantic_digest(body)
            or receipt.get("status") != "all_three_feedback_revision_calls_completed"
            or receipt.get("arms") != list(_CALLS)
            or len(receipt.get("calls", [])) != len(_CALLS)
            or receipt.get("answer_key_read") is not False
            or receipt.get("scoring_performed") is not False):
        raise ValueError("feedback_revision_run_receipt_invalid")
    rows = []
    for index, arm in enumerate(_CALLS, 1):
        call_row = receipt["calls"][index - 1]
        if call_row.get("arm") != arm or call_row.get("sequence") != index:
            raise ValueError("feedback_revision_call_order_invalid")
        call = target._read(run_root / f"{index:02d}-{arm}-call.json",
            maximum=524_288)
        saved = call.get("receipt", {})
        output_text = saved.get("output_text")
        try:
            answers = _parse_answers(output_text, probe_count=12)
            valid, failure = True, None
        except (ValueError, json.JSONDecodeError):
            answers, valid, failure = None, False, "answer_only_contract_invalid"
        if (call.get("receipt_id") != call_row.get("receipt_id")
                or call.get("receipt_digest") != call_row.get("receipt_digest")
                or call.get("output_digest") != call_row.get("output_digest")):
            raise ValueError("feedback_revision_call_file_binding_invalid")
        rows.append({"arm": arm, "contract_valid": valid,
            "answer_count": sum(x is not None for x in answers) if valid else None,
            "failure": failure})
    report_body = {"schema_version": "sentientos.experience_induction_feedback_revision_response_audit:v1",
        "status": "three_feedback_revision_responses_audited_without_key",
        "run_digest": recorded, "arms": rows, "answer_key_read": False,
        "scoring_performed": False}
    output = run_root / "response-audit.json"
    target._write(output, {**report_body, "audit_digest": target._digest(report_body)})
    return {"status": report_body["status"],
        "valid_arms": sum(row["contract_valid"] for row in rows),
        "arm_count": len(rows), "answer_key_read": False}


def score(*, heldout_root: Path, run_root: Path, workspace: Path) -> dict[str, Any]:
    workspace = workspace.resolve(strict=True)
    os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"] = str(workspace)
    from sentientos.local_runtime_provisioning import semantic_digest
    from sentientos.rootless_experimental_local_model import (
        EXPERIMENT_ROOT, verify_private_experiment_directory,
    )
    from sentientos.rootless_experimental_ollama_epistemic_session import (
        verify_rootless_historical_invocation_receipt,
    )
    from sentientos.developmental_model_replacement_experiment import (
        ObjectivePredictionTask, VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
        _objective_score,
    )
    heldout_root = _existing_private(heldout_root)
    run_root = _existing_private(run_root)
    verify_private_experiment_directory(heldout_root)
    verify_private_experiment_directory(run_root)
    run_root.relative_to(EXPERIMENT_ROOT.resolve(strict=True))
    receipt = target._read(run_root / "run-receipt.json")
    receipt_body = dict(receipt); run_digest = receipt_body.pop("run_digest", None)
    if (run_digest != semantic_digest(receipt_body)
            or receipt.get("status") != "all_three_feedback_revision_calls_completed"
            or receipt.get("arms") != list(_CALLS)
            or receipt.get("answer_key_read") is not False
            or receipt.get("scoring_performed") is not False):
        raise ValueError("feedback_revision_score_run_invalid")
    response_audit = target._read(run_root / "response-audit.json")
    audit_body = dict(response_audit); audit_digest = audit_body.pop("audit_digest", None)
    if (audit_digest != target._digest(audit_body)
            or response_audit.get("run_digest") != run_digest
            or response_audit.get("answer_key_read") is not False
            or [row.get("arm") for row in response_audit.get("arms", [])]
                != list(_CALLS)
            or not all(row.get("contract_valid") is True
                for row in response_audit.get("arms", []))):
        raise ValueError("feedback_revision_score_response_audit_invalid")
    request_path = heldout_root / "target-request" / "target-request.json"
    request = target._read(request_path); descriptor = request.get("task_descriptor", {})
    if ("sha256:" + target._digest({k: v for k, v in request.items()
            if k != "request_digest"}).removeprefix("sha256:")
            != receipt.get("target_request_digest")
            or descriptor.get("task_digest") != receipt.get("target_task_digest")):
        raise ValueError("feedback_revision_score_request_binding_invalid")
    execution = target._read(run_root / "preregistration.json")
    prereg_body = dict(execution); prereg_digest = prereg_body.pop(
        "preregistration_digest", None)
    if (prereg_digest != semantic_digest(prereg_body)
            or prereg_digest != receipt.get("preregistration_digest")
            or execution.get("target_task_digest") != descriptor.get("task_digest")):
        raise ValueError("feedback_revision_score_preregistration_invalid")
    phase2 = target._read(run_root / "phase2-preregistration.json")
    phase2_body = dict(phase2); phase2_digest = phase2_body.pop("phase2_digest", None)
    if (phase2_digest != semantic_digest(phase2_body)
            or phase2_digest != receipt.get("phase2_digest")
            or phase2.get("initial_output_digest")
                != receipt["calls"][0].get("output_digest")
            or phase2.get("revision_arm_order") != list(_CALLS[1:])):
        raise ValueError("feedback_revision_score_phase2_invalid")
    revision_audit = target._read(run_root / "revision-prompt-audit.json")
    revision_audit_body = dict(revision_audit)
    revision_audit_digest = revision_audit_body.pop("audit_digest", None)
    if (revision_audit_digest != target._digest(revision_audit_body)
            or revision_audit_digest != phase2.get("revision_prompt_audit_digest")
            or revision_audit.get("answer_key_read") is not False
            or revision_audit.get("inference_performed") is not False
            or revision_audit.get("tokenizer_backend")
                != execution.get("tokenizer_backend")
            or revision_audit.get("tokenizer_service_runtime_identity_attested")
                != execution.get("tokenizer_service_runtime_identity_attested")
            or revision_audit.get("tokenizer_service_model_identity_attested")
                != execution.get("tokenizer_service_model_identity_attested")
            or revision_audit.get("revision_arm_token_counts")
                != {arm: revision_audit.get("common_input_token_count")
                    for arm in _CALLS[1:]}):
        raise ValueError("feedback_revision_score_prompt_audit_invalid")

    verified = {}
    for row in receipt["calls"]:
        arm = row["arm"]
        if (row.get("receipt_status") != "admitted_completed"
                or row.get("output_truncated") is not False
                or row.get("fallback_occurred") is not False):
            raise ValueError("feedback_revision_score_call_incomplete")
        call = target._read(run_root / f"{row['sequence']:02d}-{arm}-call.json",
            maximum=524_288)
        historical = verify_rootless_historical_invocation_receipt(
            cycle_root=run_root, receipt_id=row["receipt_id"],
            receipt_digest=row["receipt_digest"],
            expected_request_id=row["request_id"],
            expected_request_digest=row["request_digest"],
            expected_active_model_identity=receipt["model_identity"])
        request_obj = historical.get("request", {})
        linkage = request_obj.get("linkage", {})
        if (call.get("receipt_id") != row.get("receipt_id")
                or call.get("receipt_digest") != row.get("receipt_digest")
                or historical.get("output_digest") != row.get("output_digest")
                or semantic_digest(request_obj.get("structured_output_schema"))
                    != semantic_digest(target._OUTPUT_SCHEMA)
                or linkage.get("experiment_run_id") != receipt.get("run_id")
                or linkage.get("arm") != arm
                or linkage.get("prompt_digest") != (
                    execution.get("initial_prompt_digest") if arm == _CALLS[0]
                    else phase2.get("revision_prompt_digests", {}).get(arm))
                or linkage.get("target_task_digest") != descriptor.get("task_digest")
                or linkage.get("target_request_digest")
                    != receipt.get("target_request_digest")
                or linkage.get("answer_keys_included") is not False
                or linkage.get("candidate_authority") is not False
                or linkage.get("resident_integration") is not False):
            raise ValueError("feedback_revision_score_receipt_binding_invalid")
        _parse_answers(historical.get("output_text"), probe_count=12)
        verified[arm] = historical
    if set(verified) != set(_CALLS):
        raise ValueError("feedback_revision_score_roster_invalid")

    plan = target._read(heldout_root / "heldout-plan.json")
    key_path = heldout_root / "scoring-key" / "answer-key.json"
    if key_path.is_symlink() or not key_path.is_file():
        raise ValueError("feedback_revision_key_path_invalid")
    if hashlib.sha256(key_path.read_bytes()).hexdigest() != plan.get("private_key_file_sha256"):
        raise ValueError("feedback_revision_key_digest_invalid")
    key = target._read(key_path)
    if (key.get("task_digest") != descriptor.get("task_digest")
            or key.get("probe_inputs") != descriptor.get("probe_inputs")):
        raise ValueError("feedback_revision_key_binding_invalid")
    support = request.get("target_support_examples")
    if (not isinstance(support, list) or len(support) != 2
            or any(not isinstance(row, dict)
                or row.get("evaluator_correct") is not True
                or type(row.get("probe_input")) is not int
                or type(row.get("observed_answer")) is not int for row in support)):
        raise ValueError("feedback_revision_key_support_binding_invalid")
    (x1, y1), (x2, y2) = ((row["probe_input"], row["observed_answer"])
        for row in support)
    if (x1 == x2 or (y2 - y1) % (x2 - x1)
            or (key["multiplier"], key["offset"]) !=
                ((y2 - y1) // (x2 - x1), y1 - ((y2 - y1) // (x2 - x1)) * x1)):
        raise ValueError("feedback_revision_key_support_mismatch")
    task = ObjectivePredictionTask(multiplier=key["multiplier"],
        offset=key["offset"], probe_input=key["probe_inputs"][0],
        additional_probe_inputs=tuple(key["probe_inputs"][1:]),
        task_family_id=VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
        requires_task_family_history=True,
        family_contract_version=plan.get("family_contract_version", 4),
        commitment_nonce=key["commitment_nonce"])
    specification = task.specification()
    summaries = []
    for arm in _CALLS:
        historical = verified[arm]
        plan_body = {"schema_version": "sentientos.experience_induction_feedback_revision_score_plan:v1",
            "run_digest": run_digest, "arm": arm,
            "target_task_digest": descriptor["task_digest"],
            "key_file_digest": plan["private_key_file_sha256"],
            "task_specification_digest": semantic_digest(specification)}
        scored = _objective_score({"task": specification,
            "task_descriptor": descriptor,
            "plan_digest": semantic_digest(plan_body)},
            historical.get("output_text"), historical.get("output_digest"),
            output_truncated=historical.get("output_truncated", False))
        summaries.append({"arm": arm, "status": scored.get("status"),
            "correct_count": scored.get("correct_count"),
            "answered_count": scored.get("answered_count"),
            "abstained_count": scored.get("abstained_count"),
            "score_digest": scored.get("score_digest")})
    body = {"schema_version": "sentientos.experience_induction_feedback_revision_score:v1",
        "status": "three_stage_feedback_revision_scored_after_receipt_verification",
        "run_digest": run_digest, "target_task_digest": descriptor["task_digest"],
        "arms": summaries, "answer_key_opened_after_receipt_verification": True,
        "candidate_authority": False, "resident_integration": False,
        "heldout_block_consumed": True}
    score_document = {**body, "score_digest": semantic_digest(body)}
    score_path = run_root / "score.json"
    if score_path.exists():
        if target._read(score_path) != score_document:
            raise ValueError("feedback_revision_existing_score_mismatch")
    else:
        target._write(score_path, score_document)
    return {"status": body["status"],
        "arm_results": [{"arm": row["arm"],
            "correct": row["correct_count"],
            "answered": row["answered_count"],
            "abstained": row["abstained_count"]} for row in summaries],
        "score_digest": score_document["score_digest"],
        "answer_function_identifiable": True,
        "candidate_authority": False, "resident_integration": False}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    r = sub.add_parser("run")
    r.add_argument("--heldout-root", type=Path, required=True)
    r.add_argument("--freeze-root", type=Path, required=True)
    r.add_argument("--workspace", type=Path, required=True)
    r.add_argument("--manifest", type=Path, required=True)
    r.add_argument("--tokenizer", type=Path, required=True)
    r.add_argument("--model", type=Path, required=True)
    r.add_argument("--api-base", default="http://127.0.0.1:11434")
    r.add_argument("--gpu-layers", type=int, default=40)
    r.add_argument("--feedback-mode", choices=("mismatch_count", "disclose_rule"),
        default="mismatch_count")
    r.add_argument("--tokenizer-url", default=None,
        help="reuse an already-running local llama.cpp /tokenize endpoint")
    a = sub.add_parser("audit-response")
    a.add_argument("--run-root", type=Path, required=True)
    s = sub.add_parser("score")
    s.add_argument("--heldout-root", type=Path, required=True)
    s.add_argument("--run-root", type=Path, required=True)
    s.add_argument("--workspace", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "run":
        result = run(heldout_root=args.heldout_root, freeze_root=args.freeze_root,
            workspace=args.workspace, manifest=args.manifest,
            tokenizer=args.tokenizer, model=args.model,
            api_base=args.api_base, gpu_layers=args.gpu_layers,
            feedback_mode=args.feedback_mode, tokenizer_url=args.tokenizer_url)
    elif args.action == "audit-response":
        result = audit_responses(run_root=args.run_root)
    else:
        result = score(heldout_root=args.heldout_root,
            run_root=args.run_root, workspace=args.workspace)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
