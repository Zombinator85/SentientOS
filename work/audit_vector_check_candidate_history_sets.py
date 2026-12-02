"""Rebuild CPU-only prompt previews for candidate history subsets after a vector-check run."""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.preflight_resident_historical_examples_pair import (
    _LocalReceiptVerifier, _NoInferenceInvoker, _copy_without_symlinks,
    _read_receipt, _source_kinds_from_history,
)
from sentientos.codex_task_authority_admission import (
    RESIDENT_DEVELOPMENTAL_WRITEBACK,
    RESIDENT_DEVELOPMENTAL_WRITEBACK_DEFINITION,
)
from sentientos.developmental_history_intervention_experiment import (
    DevelopmentalExperimentStore,
)
from sentientos.local_model_authority import digest_payload
from sentientos.resident_developmental_cognition import (
    ResidentDevelopmentalCognitionConfig, ResidentDevelopmentalCognitionOwner,
    _affine_vector_check_prompt_ablation,
)
from sentientos.resident_developmental_writeback import (
    ResidentDevelopmentalWritebackController,
)
from sentientos.runtime_admission import (
    AdmissionLedger, RuntimeAdmissionAuthority, RuntimeAdmissionVerifier,
)
from sentientos.world_state_board import WorldStateBoardBuilder, validate_snapshot
from work.rootless_history_boundary_campaign import (
    _persist_or_verify, _require_output_outside,
)
from work.score_affine_vector_check_pair import prepare
from work.summarize_rootless_history_campaign_calibration import _read_json


CURRENT = "devrec-4e8634d2f2fe49b340bc16a7"
SAME_MODEL_V7 = "devrec-b1f3474c80cb4787350c1881"
OTHER_MODEL_V7_SUCCESS = "devrec-15987a72e5caaa82da66a19f"
LOW_RANGE_ANCHORS = (
    "devrec-97839cfc90a8bd497154936a",
    "devrec-6e3f64dbeb9ae7ae911631c3",
)
MAX_INPUT_CHARS = 28_672


def _build_candidate_pair(owner: ResidentDevelopmentalCognitionOwner, *,
        snapshot: Any, task: Any, tick_id: str,
        allowlist: tuple[str, ...] | None,
        record_rows: dict[str, dict[str, Any]],
        target_model_identity_digest: str) -> dict[str, Any]:
    arms = {}
    for arm, omit_evidence in (("vector_check_present", False),
            ("vector_check_omitted", True)):
        result = owner._run_tick(snapshot=snapshot,
            tick_id=f"{tick_id}:vector_check-preview:{arm}",
            prior_self_model=None, prior_epistemic_state=None,
            objective_task=task, objective_only=True,
            objective_request_id=None, objective_request_digest=None,
            accumulated_strategy_inclusion="included",
            objective_strategy_prompt_preview=True,
            omit_historical_examples_prompt=omit_evidence,
            historical_examples_prompt_ablation_target="vector_check",
            objective_history_record_allowlist=allowlist)
        if (result.status != "objective_strategy_prompt_preview_completed"
                or not isinstance(result.prompt_preview, dict)):
            raise ValueError("owner did not produce a candidate prompt preview")
        arms[arm] = dict(result.prompt_preview)

    control_prompt, ablation = _affine_vector_check_prompt_ablation(
        arms["vector_check_present"]["prompt"])
    if arms["vector_check_omitted"]["prompt"] != control_prompt:
        raise ValueError("candidate pair changed more than the vector-check instruction")

    def prompt_details(arm: str) -> dict[str, Any]:
        row = arms[arm]
        request = row["request"]
        upstream = request["upstream_evidence"]
        selection = upstream["developmental_history_selection"]
        projection = upstream["task_family_history_prompt_projection"]
        records = projection.get("records", ())
        strategies = projection.get("candidate_integer_affine_strategies", ())
        return {
            "prompt_chars": len(row["prompt"]),
            "prompt_digest": "sha256:" + digest_payload({"prompt": row["prompt"]}),
            "fits_character_budget": len(row["prompt"]) <= MAX_INPUT_CHARS,
            "prompt_selection_record_ids": [item["record_id"]
                for item in selection.get("selected_records", ())],
            "serialized_history_record_ids": [item["record_id"]
                for item in records],
            "candidate_strategy_record_ids": [item["record_id"]
                for item in strategies],
            "candidate_strategy_task_family_ids": sorted({
                record_rows[item["record_id"]]["task_family_id"]
                for item in strategies if item.get("record_id") in record_rows}),
            "rejected_guess_count": projection.get("rejected_affine_guess_count", 0),
        }

    def history_record_summaries(ids: list[str]) -> list[dict[str, Any]]:
        return [{
            "record_id": record_id,
            "task_family_id": record_rows[record_id]["task_family_id"],
            "model_identity_relation": (
                "same_active_model_identity"
                if record_rows[record_id]["model_identity_digest"]
                    == target_model_identity_digest else
                "different_active_model_identity"),
            "history_present_withheld_restored_correct_counts":
                record_rows[record_id]["history_present_withheld_restored_correct_counts"],
            "history_effect": record_rows[record_id]["history_effect"],
        } for record_id in ids]

    return {
        "candidate": tick_id,
        "requested_record_ids": list(allowlist) if allowlist is not None else None,
        "delivered_record_ids": list(ablation["selected_record_ids"]),
        "delivered_record_digests": list(ablation["selected_record_digests"]),
        "requested_set_fully_delivered": (allowlist is None
            or set(allowlist) == set(ablation["selected_record_ids"])),
        "requested_record_summaries": (history_record_summaries(list(allowlist))
            if allowlist is not None else None),
        "delivered_record_summaries": history_record_summaries(
            list(ablation["selected_record_ids"])),
        "treatment": prompt_details("vector_check_present"),
        "control": prompt_details("vector_check_omitted"),
        "changed_context_fields": ablation["changed_context_fields"],
        "retained_per_record_strategy_count": (
            ablation["retained_per_record_strategy_count"]),
    }


def analyze(*, preview_path: Path, coverage_path: Path,
        source: Path, journal: Path) -> dict[str, Any]:
    coverage = _read_json(coverage_path)
    saved_preview = _read_json(preview_path)
    plan, _, task, _, _ = prepare(preview_path, source, journal)
    record_rows = {item["record_id"]: item
        for item in coverage["available_record_audit"]}
    if len(record_rows) != 8:
        raise ValueError("the coverage audit does not contain the expected eight records")

    _, receipt = _read_receipt(source.resolve(strict=True))
    request = receipt.get("request")
    generation = receipt.get("generation_config")
    if not isinstance(request, dict) or not isinstance(generation, dict):
        raise ValueError("source cycle request or generation config is unavailable")
    if generation.get("max_input_chars") != MAX_INPUT_CHARS:
        raise ValueError("source prompt limit differs from the bound candidate audit limit")
    source_root = source / "resident-cognition"
    candidate_sets = [
        ("frozen_selected_history", tuple(
            saved_preview["affine_vector_check_ablation"]["selected_record_ids"])),
        ("failed_plus_same_model_v7_record", (CURRENT, SAME_MODEL_V7)),
        ("failed_plus_other_model_v7_12_of_12_record",
            (CURRENT, OTHER_MODEL_V7_SUCCESS)),
        ("failed_plus_other_model_success_plus_one_v6_anchor",
            (LOW_RANGE_ANCHORS[0], OTHER_MODEL_V7_SUCCESS, CURRENT)),
        ("attempt_four_records_other_model_success_two_v6_anchors",
            (*LOW_RANGE_ANCHORS, OTHER_MODEL_V7_SUCCESS, CURRENT)),
        ("failed_plus_same_model_record_plus_other_model_success",
            (SAME_MODEL_V7, OTHER_MODEL_V7_SUCCESS, CURRENT)),
    ]
    if any(record_id not in record_rows for _, ids in candidate_sets
            for record_id in ids):
        raise ValueError("a candidate set references a record absent from the audit")

    previews: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="sentientos-vector-history-sets-") as temp:
        temp_root = Path(temp)
        copied_root = temp_root / "resident-cognition"
        _copy_without_symlinks(source_root, copied_root)
        history_root = copied_root / "history"
        state_root = copied_root / "state"
        config = ResidentDevelopmentalCognitionConfig(
            history_root=history_root, state_root=state_root,
            allowed_source_kinds=_source_kinds_from_history(history_root),
            max_selected_facts=32, max_retrieved_records=8,
            comparison_enabled=True, enabled=True,
            max_inference_timeout_seconds=int(generation["timeout_seconds"]),
            max_inference_input_chars=int(generation["max_input_chars"]))
        ledger = AdmissionLedger(state_root / "runtime_admissions.json")
        definitions = {RESIDENT_DEVELOPMENTAL_WRITEBACK:
            RESIDENT_DEVELOPMENTAL_WRITEBACK_DEFINITION}
        writeback = ResidentDevelopmentalWritebackController(
            history_root=history_root,
            admission_verifier=RuntimeAdmissionVerifier(
                definitions=definitions, ledger=ledger),
            current_sequence=ledger.current_sequence)
        owner = ResidentDevelopmentalCognitionOwner(
            config=config, writeback=writeback,
            admission_authority=RuntimeAdmissionAuthority(
                definitions=definitions, ledger=ledger),
            invoker=_NoInferenceInvoker(request),
            current_sequence=ledger.current_sequence,
            invocation_receipt_verifier=_LocalReceiptVerifier(source.resolve(strict=True)))
        snapshot = WorldStateBoardBuilder(clock=lambda: datetime(
            2026, 11, 23, tzinfo=timezone.utc)).build((),
                manifest_id="resident-historical-examples-cpu-preflight")
        if not validate_snapshot(snapshot).valid:
            raise ValueError("reconstructed snapshot is invalid")

        current = _build_candidate_pair(owner, snapshot=snapshot, task=task,
            tick_id=f"vector-check-history-audit-{saved_preview['task_generation_seed']}-current",
            allowlist=None, record_rows=record_rows,
            target_model_identity_digest=saved_preview[
                "source_model_identity_digest"])
        expected = saved_preview["invocation_prompt_digests"]
        current_matches = (
            current["treatment"]["prompt_digest"]
                == expected["vector_check_present"]
            and current["control"]["prompt_digest"]
                == expected["vector_check_omitted"]
            and current["delivered_record_ids"]
                == saved_preview["affine_vector_check_ablation"]["selected_record_ids"])
        if not current_matches:
            raise ValueError("pinned owner did not reconstruct the frozen history pair")
        current["candidate"] = "frozen_selected_history"
        previews.append(current)

        for index, (name, ids) in enumerate(candidate_sets[1:], start=1):
            preview = _build_candidate_pair(owner, snapshot=snapshot, task=task,
                tick_id=f"vector-check-history-audit-{saved_preview['task_generation_seed']}-candidate-{index}",
                allowlist=ids, record_rows=record_rows,
                target_model_identity_digest=saved_preview[
                    "source_model_identity_digest"])
            preview["candidate"] = name
            previews.append(preview)

    return {
        "schema_version": "sentientos.affine_vector_check_candidate_history_sets:v1",
        "source_revision": "9435744f56b6fdbb26fe8bf685c5d38ee59fe5f9",
        "source_checkpoint_cycle_id": source.name,
        "paired_run_id": coverage["paired_run_id"],
        "owner_pair_preview_digest": saved_preview["pair_preview_digest"],
        "frozen_analysis_plan_digest": plan["analysis_plan_digest"],
        "current_pair_reconstruction_matches_frozen_artifact": True,
        "max_input_chars": MAX_INPUT_CHARS,
        "candidate_previews": previews,
        "inference_performed": False,
        "gpu_used": False,
        "learning_established": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", type=Path, required=True)
    parser.add_argument("--coverage-audit", type=Path, required=True)
    parser.add_argument("--source-cycle", type=Path, required=True)
    parser.add_argument("--journal-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify-existing", action="store_true")
    args = parser.parse_args()
    _require_output_outside(args.output, [args.source_cycle, args.journal_root])
    report = analyze(preview_path=args.preview, coverage_path=args.coverage_audit,
        source=args.source_cycle, journal=args.journal_root)
    print(_persist_or_verify(report, args.output,
        verify_existing=args.verify_existing))


if __name__ == "__main__":
    main()
