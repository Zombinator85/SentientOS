#!/usr/bin/env python3
"""Amend a pre-inference actionability packet for rootless governed execution."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any, Mapping


def _read_json(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file():
        raise ValueError("actionability_runner_input_unavailable")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("actionability_runner_input_invalid")
    return value


def _write_private_json(path: Path, value: Mapping[str, Any]) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    data = (json.dumps(value, sort_keys=True, indent=2,
        ensure_ascii=True) + "\n").encode("utf-8")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def run(*, workspace: Path, source_journal_root: Path,
        source_packet_digest: str, output_root: Path,
        model_manifest_path: Path, model_name: str,
        api_base: str = "http://127.0.0.1:11434",
        gpu_layers: int = 32, preflight_only: bool = False
        ) -> dict[str, Any]:
    workspace = workspace.resolve(strict=True)
    os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"] = str(workspace)

    from sentientos.developmental_history_intervention_experiment import (
        DevelopmentalExperimentStore,
    )
    from sentientos.local_model_authority import digest_payload
    from sentientos.governed_local_model_invocation import validate_receipt
    from sentientos.rootless_experimental_local_model import EXPERIMENT_ROOT
    from work.actionability_context_disaggregated_audit import (
        audit_actionability_contexts,
    )
    from work.actionability_diagnostic_scoring import (
        _digest, build_actionability_diagnostic_execution_plan,
        capture_actionability_implementation_source,
        execute_actionability_diagnostic_packet,
        score_persisted_actionability_execution_packet,
    )
    from work.actionability_packet_runner import (
        prepare_rootless_actionability_invokers,
    )

    experiment_root = EXPERIMENT_ROOT.resolve(strict=True)
    output_root = Path(output_root)
    if output_root.is_symlink() or output_root.exists():
        raise ValueError("actionability_runner_output_already_exists")
    output_root = output_root.resolve(strict=False)
    try:
        output_root.relative_to(experiment_root)
    except ValueError as exc:
        raise ValueError("actionability_runner_output_outside_experiment_root") from exc
    output_root.mkdir(mode=0o700, parents=True, exist_ok=False)
    os.chmod(output_root, 0o700)

    source_store = DevelopmentalExperimentStore(
        source_journal_root.resolve(strict=True))
    source_packet = source_store.load_actionability_execution_packet(
        source_packet_digest)
    source_plan = source_packet["plan"]
    source_contexts = source_packet["contexts"]
    source_output_root = source_journal_root.resolve(strict=True).parent
    if (source_output_root.is_symlink() or not source_output_root.is_dir()
            or (os.name == "posix"
                and source_output_root.stat().st_mode & 0o077)):
        raise ValueError("actionability_runner_source_output_root_invalid")
    preserved_requests: dict[str, dict[str, Mapping[str, Any]]] = {}
    preserved_receipts: dict[str, dict[str, Mapping[str, Any]]] = {}
    for ordinal, invocation in enumerate(source_plan.get("invocations", [])):
        state = source_store.actionability_condition_state(
            packet_digest=source_packet_digest, ordinal=ordinal)
        if state.get("status") == "claimed_without_receipt":
            raise ValueError(
                "actionability_runner_source_claim_requires_reconciliation")
        if state.get("status") != "completed":
            continue
        context_id = invocation["context_id"]
        condition_id = invocation["condition_id"]
        context = source_contexts[context_id]
        request = context["preparation"]["conditions"][condition_id]["request"]
        binding = state["result"]["receipt_binding"]
        receipt_path = (source_output_root / "targets" / context_id /
            "inference-custody" / "receipts" /
            f"{binding['receipt_id']}.json")
        if receipt_path.is_symlink() or not receipt_path.is_file():
            raise ValueError(
                "actionability_runner_source_receipt_unavailable")
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        valid, _reasons = validate_receipt(receipt)
        if (valid is not True or receipt.get("receipt_id") != binding[
                "receipt_id"] or receipt.get("receipt_digest") != binding[
                "receipt_digest"] or receipt.get("output_digest") != binding[
                "output_digest"] or receipt.get("request") != request
                or request.get("request_digest") != binding[
                    "request_digest"] or request.get("prompt_digest") !=
                    binding["prompt_digest"]):
            raise ValueError(
                "actionability_runner_source_receipt_binding_invalid")
        preserved_requests.setdefault(context_id, {})[
            condition_id] = request
        preserved_receipts.setdefault(context_id, {})[
            condition_id] = receipt
    invokers: dict[str, Any] = {}
    sessions: dict[str, Any] = {}
    try:
        invokers, sessions, preflight, amended_contexts = prepare_rootless_actionability_invokers(
            packet=source_packet, runtime_root=output_root / "targets",
            model_manifest_path=model_manifest_path,
            model_name=model_name, api_base=api_base, gpu_layers=gpu_layers,
            preserved_requests_by_context=preserved_requests,
            preserved_receipts_by_context=preserved_receipts)
        # Rebind only per-session authority metadata. The prompts, model
        # identity, task links, probes, source cohort, cases, and answer-key
        # commitment are carried forward unchanged in this fresh packet.
        implementation_bundle = capture_actionability_implementation_source()
        amended_plan = build_actionability_diagnostic_execution_plan(
            contexts=amended_contexts,
            implementation_source_bundle=implementation_bundle)
        output_store = DevelopmentalExperimentStore(output_root / "journal")
        packet = output_store.persist_actionability_execution_packet(
            plan=amended_plan, contexts=amended_contexts)
        amended_digest = packet["packet_digest"]
        invocation_ordinals = {(row["context_id"], row["condition_id"]):
            row["ordinal"] for row in amended_plan["invocations"]}
        for context_id, conditions in preserved_receipts.items():
            for condition_id, receipt in conditions.items():
                ordinal = invocation_ordinals[(context_id, condition_id)]
                output_store.claim_actionability_condition(
                    packet_digest=amended_digest, ordinal=ordinal)
                output_store.reconcile_actionability_condition(
                    packet_digest=amended_digest, ordinal=ordinal,
                    verified_receipt_candidates=[receipt])
        amendment_body = {
            "schema_version": "sentientos.actionability_packet_execution_amendment:v1",
            "status": "preflight_passed_before_inference",
            "source_packet_digest": source_packet_digest,
            "amended_packet_digest": amended_digest,
            "source_context_digest": "sha256:" + digest_payload(
                source_contexts),
            "amended_context_digest": "sha256:" + digest_payload(
                amended_contexts),
            "source_request_digests_by_context": preflight[
                "source_request_digests_by_context"],
            "amended_request_digests_by_context": preflight[
                "rebound_request_digests_by_context"],
            "source_task_digests": sorted({context["expected_task_digest"]
                for context in source_contexts.values()}),
            "context_ids": sorted(source_contexts),
            "source_attempts_rerun": False,
            "source_history_mutated": False,
            "task_or_target_answers_changed": False,
            "preserved_completed_condition_count": sum(map(len,
                preserved_receipts.values())),
            "preserved_receipt_ids": sorted(receipt["receipt_id"]
                for rows in preserved_receipts.values()
                for receipt in rows.values()),
            "request_count": preflight["request_count"],
            "preflight_digest": preflight["preflight_digest"],
            "model_invoked": False,
            "answer_values_read": False,
            "authority": False,
        }
        amendment_body["amendment_digest"] = _digest(amendment_body)
        preflight_path = output_root / "preflight-amendment.json"
        _write_private_json(preflight_path, amendment_body)

        if preflight_only:
            summary_body = {
                "schema_version": "sentientos.actionability_preflight_only_summary:v1",
                "status": "preflight_complete_no_inference",
                "execution_packet_digest": amended_digest,
                "preflight_amendment_digest": amendment_body[
                    "amendment_digest"],
                "preserved_completed_condition_count": sum(map(len,
                    preserved_receipts.values())),
                "planned_invocations": 8,
                "completed_before_this_run": sum(map(len,
                    preserved_receipts.values())),
                "source_attempts_rerun": False,
                "model_invoked": False,
                "inference_performed": False,
                "learning_established": False,
                "authority": False,
            }
            summary_body["summary_digest"] = _digest(summary_body)
            _write_private_json(
                output_root / "preflight-only-summary.json", summary_body)
            return summary_body

        execution = execute_actionability_diagnostic_packet(
            store=output_store, packet_digest=amended_digest,
            invokers_by_context=invokers)
        score = score_persisted_actionability_execution_packet(
            store=output_store, packet_digest=amended_digest,
            invoker=invokers)
        context_audit = audit_actionability_contexts(
            store=output_store, packet_digest=amended_digest,
            invokers_by_context=invokers)
        _write_private_json(output_root / "context-audit.json", context_audit)
        summary_body = {
            "schema_version": "sentientos.actionability_diagnostic_run_summary:v1",
            "status": "all_eight_calls_scored_and_audited",
            "execution_packet_digest": amended_digest,
            "preflight_amendment_digest": amendment_body[
                "amendment_digest"],
            "pilot_score_digest": score.get("pilot_score_digest"),
            "context_audit_digest": context_audit.get("audit_digest"),
            "planned_invocations": 8,
            "completed_invocations": execution.get("completed_count"),
            "newly_invoked": execution.get("newly_invoked"),
            "preserved_completed_condition_count": sum(map(len,
                preserved_receipts.values())),
            "inference_performed": execution.get(
                "new_inference_performed"),
            "source_attempts_rerun": False,
            "source_history_mutated": False,
            "learning_established": False,
            "authority": False,
        }
        summary_body["summary_digest"] = _digest(summary_body)
        _write_private_json(output_root / "run-summary.json", summary_body)
        return summary_body
    finally:
        for session in sessions.values():
            session.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--source-journal-root", type=Path, required=True)
    parser.add_argument("--source-packet-digest", required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--model-manifest-path", type=Path, required=True)
    parser.add_argument("--model-name", required=True)
    parser.add_argument("--api-base", default="http://127.0.0.1:11434")
    parser.add_argument("--gpu-layers", type=int, default=32)
    parser.add_argument("--preflight-only", action="store_true",
        help="persist a fresh amended packet and reconcile prior receipts without inference")
    args = parser.parse_args()
    result = run(workspace=args.workspace,
        source_journal_root=args.source_journal_root,
        source_packet_digest=args.source_packet_digest,
        output_root=args.output_root,
        model_manifest_path=args.model_manifest_path,
        model_name=args.model_name, api_base=args.api_base,
        gpu_layers=args.gpu_layers,
        preflight_only=args.preflight_only)
    print(json.dumps({key: result.get(key) for key in (
        "status", "execution_packet_digest", "pilot_score_digest",
        "context_audit_digest", "planned_invocations",
        "completed_invocations", "newly_invoked",
        "preserved_completed_condition_count", "inference_performed",
        "model_invoked", "learning_established")}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
