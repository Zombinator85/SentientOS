"""Reconcile reported affine rules against score-bound correct history, CPU only."""
from __future__ import annotations

import argparse
import importlib.util
import os
import sys
from pathlib import Path

SOURCE_ROOT = Path(os.environ.get("SENTIENTOS_ANALYSIS_SOURCE_ROOT",
    Path(__file__).resolve().parents[1])).resolve()
sys.path.insert(0, str(SOURCE_ROOT))

from sentientos.developmental_model_replacement_experiment import _strict_model_replacement_json_loads
from sentientos.cognition_retrieval import (
    derive_ordinary_chat_integer_affine_hypothesis,
)
from sentientos.resident_developmental_cognition import _task_family_history_examples
from work.negative_guidance_intervention import digest
from work.rootless_history_boundary_campaign import _persist_or_verify, _require_output_outside
from work.score_affine_vector_check_pair import CONTROL, TREATMENT, prepare, score_run
from work.summarize_rootless_history_campaign_calibration import _read_json


_CURRENT_RETRIEVAL_PATH = (Path(__file__).resolve().parents[1]
    / "sentientos/cognition_retrieval.py")
_CURRENT_RETRIEVAL_SPEC = importlib.util.spec_from_file_location(
    "_sentientos_current_cognition_retrieval", _CURRENT_RETRIEVAL_PATH)
if (_CURRENT_RETRIEVAL_SPEC is None
        or _CURRENT_RETRIEVAL_SPEC.loader is None):
    raise RuntimeError("current_cognition_retrieval_source_unavailable")
_CURRENT_RETRIEVAL_MODULE = importlib.util.module_from_spec(
    _CURRENT_RETRIEVAL_SPEC)
_CURRENT_RETRIEVAL_SPEC.loader.exec_module(_CURRENT_RETRIEVAL_MODULE)
derive_correct_subset_hypothesis = (
    _CURRENT_RETRIEVAL_MODULE
    .derive_ordinary_chat_integer_affine_hypothesis_from_correct_rows)


def _correct_history_examples(preview: dict, source: Path, task_family_id: str):
    rows = []
    refs = []
    total_scored_rows = 0
    ineligible_rows = 0
    candidate_available = False
    record_summaries = []
    for record_id, record_digest in zip(
            preview["affine_vector_check_ablation"]["selected_record_ids"],
            preview["affine_vector_check_ablation"]["selected_record_digests"],
            strict=True):
        record = _read_json(source / "resident-cognition/history/records" /
            (record_id + ".json"))
        if (record.get("record_id") != record_id
                or record.get("record_digest") != record_digest
                or not isinstance(record.get("candidate"), dict)):
            raise ValueError("selected_history_record_binding_invalid")
        experiences = _task_family_history_examples(record["candidate"],
            task_family_id=task_family_id)
        record_total = 0
        record_correct = 0
        record_strict_candidate = False
        record_correct_subset_candidate = False
        for experience in experiences:
            examples = experience.get("examples")
            if not isinstance(examples, (list, tuple)):
                raise ValueError("score_bound_history_examples_invalid")
            total_scored_rows += len(examples)
            record_total += len(examples)
            candidate_available = (candidate_available or
                derive_ordinary_chat_integer_affine_hypothesis(
                    task_family_id, examples) is not None)
            record_strict_candidate = (record_strict_candidate or
                derive_ordinary_chat_integer_affine_hypothesis(
                    task_family_id, examples) is not None)
            correct_subset_fit = (
                derive_correct_subset_hypothesis(task_family_id, examples)
                    is not None)
            record_correct_subset_candidate = (record_correct_subset_candidate
                or correct_subset_fit)
            for example in examples:
                if not isinstance(example, dict):
                    raise ValueError("score_bound_history_example_invalid")
                if example.get("evaluator_correct") is not True:
                    ineligible_rows += 1
                    continue
                record_correct += 1
                if (type(example.get("probe_input")) is not int
                        or type(example.get("observed_answer")) is not int):
                    raise ValueError("score_bound_correct_example_invalid")
                if example.get("abstained") is None:
                    ineligible_rows += 1
                    continue
                if example.get("abstained") is not False:
                    raise ValueError("score_bound_correct_example_invalid")
                rows.append({"probe_input": example["probe_input"],
                    "observed_answer": example["observed_answer"],
                    "evaluator_correct": True, "abstained": False})
            refs.append({"record_id": record_id,
                "record_digest": record_digest,
                "source_fact_id": experience.get("source_fact_id"),
                "source_run_id": experience.get("source_run_id"),
                "source_score_digest": experience.get("source_score_digest")})
        record_summaries.append({
            "record_id": record_id,
            "record_digest": record_digest,
            "scored_example_count": record_total,
            "evaluator_correct_example_count": record_correct,
            "strict_candidate_available": record_strict_candidate,
            "correct_subset_candidate_available": record_correct_subset_candidate,
        })
    if not rows:
        raise ValueError("no_evaluator_correct_history_examples")
    return (rows, refs, total_scored_rows, ineligible_rows,
        candidate_available, record_summaries)


def _arm_outputs(run: Path, preview: dict) -> dict[str, str]:
    arms_by_digest = {value.removeprefix("sha256:"): arm
        for arm, value in preview["invocation_prompt_digests"].items()}
    result = {}
    for path in sorted((run / "inference-custody/receipts").glob("*.json")):
        receipt = _read_json(path)
        request = receipt.get("request")
        if not isinstance(request, dict):
            continue
        arm = arms_by_digest.get(request.get("prompt_digest"))
        if arm is None:
            continue
        session = ((request.get("linkage") or {}).get(
            "rootless_experimental_session") or {})
        if session.get("run_id") != run.name:
            continue
        if (arm in result or receipt.get("status") != "admitted_completed"
                or not isinstance(receipt.get("output_text"), str)):
            raise ValueError("frozen_arm_output_invalid")
        result[arm] = receipt["output_text"]
    if set(result) != {CONTROL, TREATMENT}:
        raise ValueError("frozen_arm_outputs_incomplete")
    return result


def _rule_fit(output: str, examples: list[dict],
        correct_history_candidate: dict | None, probes: list[int]):
    decoded = _strict_model_replacement_json_loads(output)
    if not isinstance(decoded, dict):
        raise ValueError("reported_response_shape_invalid")
    answers = decoded.get("answers")
    if (not isinstance(answers, list) or len(answers) != len(probes)
            or any(answer is not None and type(answer) is not int
                for answer in answers)):
        raise ValueError("reported_response_answers_invalid")
    candidate_answer_fit_count = (None if correct_history_candidate is None else
        sum(answer == correct_history_candidate["multiplier"] * probe
                + correct_history_candidate["offset"]
            for probe, answer in zip(probes, answers, strict=True)
            if type(answer) is int))
    answered_count = sum(type(answer) is int for answer in answers)
    relation = decoded.get("inferred_relation")
    if relation is None:
        return {"reported_relation_present": False,
            "correct_history_fit_count": None,
            "correct_history_example_count": len(examples),
            "reported_relation_matches_correct_history_candidate": None,
            "answers_matching_correct_history_candidate_count": (
                candidate_answer_fit_count),
            "answered_count": answered_count}
    if (not isinstance(relation, dict)
            or set(relation) != {"multiplier", "offset"}
            or type(relation.get("multiplier")) is not int
            or type(relation.get("offset")) is not int):
        raise ValueError("reported_relation_shape_invalid")
    fit_count = sum(example["observed_answer"] ==
        relation["multiplier"] * example["probe_input"] + relation["offset"]
        for example in examples)
    return {"reported_relation_present": True,
        "correct_history_fit_count": fit_count,
        "correct_history_example_count": len(examples),
        "reported_relation_matches_correct_history_candidate": (
            None if correct_history_candidate is None else
            relation["multiplier"] == correct_history_candidate["multiplier"]
            and relation["offset"] == correct_history_candidate["offset"]),
        "answers_matching_correct_history_candidate_count": (
            candidate_answer_fit_count),
        "answered_count": answered_count}


def diagnose(preview_path: Path, source: Path, journal: Path,
        run: Path, frozen_plan_path: Path):
    prepared = prepare(preview_path, source, journal)
    plan, preview, task, _expected, _rejected = prepared
    if _read_json(frozen_plan_path) != plan:
        raise ValueError("frozen_analysis_plan_reconstruction_mismatch")
    score = score_run(prepared, run)
    task_family_id = task.public_descriptor().get("task_family_id")
    if not isinstance(task_family_id, str):
        raise ValueError("task_family_identity_invalid")
    (examples, source_refs, total_scored_rows, ineligible_rows,
        candidate_available, record_summaries) = _correct_history_examples(
        preview, source, task_family_id)
    correct_history_candidate = derive_correct_subset_hypothesis(
        task_family_id, examples)
    outputs = _arm_outputs(run, preview)
    probes = task.specification().get("probe_inputs")
    if (not isinstance(probes, list) or any(type(value) is not int
            for value in probes)):
        raise ValueError("task_probe_inputs_invalid")
    by_arm = {arm: _rule_fit(outputs[arm], examples,
        correct_history_candidate, probes)
        for arm in (CONTROL, TREATMENT)}
    body = {
        "schema_version": "sentientos.reported_affine_relation_history_fit:v4",
        "run_id": run.name,
        "analysis_plan_digest": plan["analysis_plan_digest"],
        "score_digest": score["score_digest"],
        "task_digest": preview["task_digest"],
        "selected_history_record_refs": [{
            "record_id": record_id,
            "record_digest": record_digest}
            for record_id, record_digest in zip(
                preview["affine_vector_check_ablation"]["selected_record_ids"],
                preview["affine_vector_check_ablation"]["selected_record_digests"],
                strict=True)],
        "score_bound_source_refs_digest": digest(source_refs),
        "correct_history_example_count": len(examples),
        "history_scored_example_count": total_scored_rows,
        "history_ineligible_affine_fit_row_count": ineligible_rows,
        "ordinary_chat_candidate_available_from_history": candidate_available,
        "ordinary_chat_correct_subset_candidate_available_from_history": any(
            row["correct_subset_candidate_available"]
            for row in record_summaries),
        "combined_correct_history_candidate_available": (
            correct_history_candidate is not None),
        "selected_record_outcome_summaries": record_summaries,
        "by_arm": by_arm,
        "answer_values_retained": False,
        "reported_relation_values_retained": False,
        "private_reasoning_established": False,
        "learning_established": False,
        "authority": False,
    }
    return {**body, "diagnostic_digest": digest(body)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("preview", "source-cycle", "journal-root", "run-root",
            "frozen-plan", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--verify-existing", action="store_true")
    args = parser.parse_args()
    roots = [args.source_cycle, args.journal_root, args.run_root]
    _require_output_outside(args.output, roots)
    report = diagnose(args.preview, args.source_cycle, args.journal_root,
        args.run_root, args.frozen_plan)
    print(_persist_or_verify(report, args.output,
        verify_existing=args.verify_existing))


if __name__ == "__main__":
    main()
