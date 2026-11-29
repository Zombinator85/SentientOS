"""Replay one audited affine transfer and preview how its writeback informs a later prompt."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.developmental_history_intervention_experiment import (
    CONDITION_ORDER, DevelopmentalExperimentStore,
)
from sentientos.local_model_authority import digest_payload
from sentientos.resident_developmental_cognition import (
    EXPERIMENT_CONTEXT_INSTRUCTION, REJECTED_AFFINE_GUESS_CHECK,
    _bind_history_and_epistemic_context, _history_context_packet,
)
from work.rootless_history_boundary_campaign import (
    _persist_or_verify, _read_manifest_bound_file, _require_output_outside, create_manifest,
)
from work.summarize_rootless_history_campaign_calibration import _read_json, _verify_receipt


def analyze(audit_path: Path, root: Path, output: Path) -> dict:
    _require_output_outside(output, [root])
    audit = _read_json(audit_path)
    if audit["audit_digest"] != digest_payload({k: v for k, v in audit.items()
            if k != "audit_digest"}):
        raise ValueError("campaign audit digest mismatch")
    boundary, = [b for b in audit["cycle_boundaries"] if b["cycle_id"] == root.name]
    manifest = create_manifest(cycle_root=root, output_path=output)
    if (manifest["manifest_digest"] != boundary["cycle_manifest_digest"]
            or boundary["terminal_status"] != "completed"):
        raise ValueError("cycle differs from the audited snapshot")

    def read(relative: str) -> dict:
        return json.loads(_read_manifest_bound_file(root=root, manifest=manifest,
            relative_path=relative))

    def record(record_id: str) -> dict:
        if not re.fullmatch(r"devrec-[0-9a-f]{24}", record_id):
            raise ValueError("invalid history record ID")
        value = read(f"resident-cognition/history/records/{record_id}.json")
        if value["record_id"] != record_id:
            raise ValueError("history record ID mismatch")
        return value

    result = read("cycle-result.json")
    transfer = result["objective_task_family_transfer"]
    if transfer["status"] != "completed_scored_intervention":
        raise ValueError("a completed scored transfer is required")
    source = record(transfer["acquisition_history_record_id"])
    writeback = record(transfer["transfer_history_record_id"])
    family = transfer["task_family_id"]
    identity = result["active_model_identity"]
    packet = _history_context_packet(source, task_family_id=family,
        target_model_identity=identity, compact_for_input_budget=True)
    experience, = packet["task_relevant_experience"]
    candidate = experience["candidate_integer_affine_strategy"]
    points = sorted((e["probe_input"], e["observed_answer"]) for e in experience["examples"]
        if e["evaluator_correct"] is True)
    if len({x for x, _ in points}) != len(points) or len(points) < 3:
        raise ValueError("candidate needs three distinct correct source examples")
    (x0, y0), (x1, y1) = points[:2]
    slope, remainder = divmod(y1 - y0, x1 - x0)
    intercept = y0 - slope * x0
    if remainder or any(slope * x + intercept != y for x, y in points):
        raise ValueError("correct source examples do not share an integer affine rule")

    store = DevelopmentalExperimentStore(root / "resident-cognition/state",
        invocation_verifier=lambda observation: _verify_receipt(root, observation))
    run = store.load_run(transfer["run_id"])
    if run["run_digest"] != transfer["run_digest"]:
        raise ValueError("transfer run digest mismatch")
    conditions = {}
    for condition, wrapper, observation in zip(CONDITION_ORDER, run["objective_scores"],
            run["conditions"], strict=True):
        score = wrapper["score"]
        if (wrapper["condition_id"] != condition or observation["condition_id"] != condition
                or score["score_digest"] != transfer["probe_level_outcomes"][
                    "condition_score_digests"][condition]):
            raise ValueError("transfer score or condition mismatch")
        request = _verify_receipt(root, observation)["request"]
        projection = request["upstream_evidence"]["task_family_history_prompt_projection"]
        strategies = projection["candidate_integer_affine_strategies"]
        if (request["prompt_digest"] != projection["governed_request_prompt_digest"]
                or projection["condition_id"] != condition):
            raise ValueError("transfer prompt projection mismatch")
        if condition == "history_withheld":
            if strategies or projection["records"]:
                raise ValueError("withheld condition includes history")
        else:
            strategy, = strategies
            delivered, = projection["records"]
            if (strategy["strategy_digest"] != candidate["strategy_digest"]
                    or strategy["record_digest"] != source["record_digest"]
                    or delivered["record_digest"] != source["record_digest"]
                    or delivered["prompt_packet_serialization_present"] is not True
                    or experience["source_score_digest"] not in delivered[
                        "score_bound_source_score_digests"]):
                raise ValueError("delivered rule differs from the retained source")
        pairs = [(p["probe_input"], p["observed_answer"]) for p in score["probe_results"]
            if type(p["observed_answer"]) is int]
        conditions[condition] = {
            "score_digest": score["score_digest"],
            "receipt_digest": wrapper["inference_receipt_digest"],
            "source_candidate_delivered": bool(strategies),
            "probe_count": score["probe_count"], "answered": len(pairs),
            "correct": score["correct_count"],
            "equal_to_input": sum(y == x for x, y in pairs),
            "match_source_rule": sum(y == slope * x + intercept for x, y in pairs),
        }

    # Offer only the completed transfer writeback to isolate its effect on a
    # later prompt. This is a preview, not a replay of historical retrieval.
    previews = {}
    context = {"instruction": EXPERIMENT_CONTEXT_INSTRUCTION,
        "developmental_history_task_family_id": family,
        "developmental_history_target_model_identity": identity}
    for label, present in (("present", True), ("withheld", False)):
        bound, _, prompt, selected, _ = _bind_history_and_epistemic_context(
            context=context, records=(writeback,) if present else (), projection=None,
            history_present=present, compact_history_for_input=True, max_input_chars=28672)
        if list(selected) != ([writeback["record_id"]] if present else []):
            raise ValueError("preview history selection mismatch")
        guesses = [guess for packet in bound["developmental_history"]
            for item in packet.get("task_relevant_experience", [])
            if (guess := (item.get("prior_incorrect_examples") or {}).get("rejected_affine_guess"))]
        serialized = json.loads(prompt)
        if serialized["developmental_history"] != bound["developmental_history"]:
            raise ValueError("preview prompt history mismatch")
        check = REJECTED_AFFINE_GUESS_CHECK in serialized["instruction"]
        if bool(guesses) != check:
            raise ValueError("preview instructions disagree with the delivered rejection")
        previews[label] = {"selected_record_count": len(selected), "prompt_chars": len(prompt),
            "prompt_digest": digest_payload({"prompt": prompt}),
            "rejected_identity_example_counts": [g["supporting_incorrect_example_count"]
                for g in guesses if g["rejected_relation"] == "output = 1 * input + 0"],
            "answer_vector_check_delivered": check}
    return {"schema_version": "sentientos.affine_transfer_replay:v1",
        "campaign_audit_digest": audit["audit_digest"], "cycle_id": root.name,
        "transfer_run_digest": run["run_digest"], "source_strategy_digest": candidate["strategy_digest"],
        "correct_source_example_count": len(points), "conditions": conditions,
        "post_run_single_record_previews": previews, "inference_performed": False,
        "learning_established": False}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", required=True, type=Path)
    parser.add_argument("--cycle-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--verify-existing", action="store_true")
    args = parser.parse_args()
    report = analyze(args.audit, args.cycle_root, args.output)
    print(_persist_or_verify(report, args.output, verify_existing=args.verify_existing))


if __name__ == "__main__":
    main()
