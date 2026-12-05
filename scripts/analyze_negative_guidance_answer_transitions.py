"""Join verified correctness outcomes to answer changes for a frozen pair.

The report distinguishes a changed wrong answer from a correction or an
abstention change. It retains no answer values and does not infer learning or
causality; the pair journal remains the scoring authority.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.developmental_history_intervention_experiment import (
    DevelopmentalExperimentStore,
)
from work.negative_guidance_intervention import (
    ARMS,
    NegativeGuidancePairJournal,
    digest,
)

_OUTCOMES = ("correct", "incorrect", "abstained")
_RELATIONS = (
    "both_abstained", "present_only_answered", "omitted_only_answered",
    "same_answer", "different_answers",
)


def _reject_constant(value: str) -> None:
    raise ValueError("answer_transition_nonfinite_output:" + value)


def analyze_pair(*, journal_root: Path, protocol_digest: str,
        task_generation_seed: int) -> dict[str, Any]:
    if type(task_generation_seed) is not int or task_generation_seed < 0:
        raise ValueError("answer_transition_task_seed_invalid")
    store = DevelopmentalExperimentStore(journal_root)
    journal = NegativeGuidancePairJournal(store=store)
    protocol = journal.load_protocol(protocol_digest)
    score = journal.load_score(protocol_digest=protocol_digest)
    probe_digests = protocol.get("probe_binding_digests")
    scored_rows = score.get("paired_probe_outcomes")
    if (not isinstance(probe_digests, list) or not probe_digests  # invariant-allow: evaluation
            or not isinstance(scored_rows, list)
            or len(scored_rows) != len(probe_digests)
            or score.get("protocol_digest") != protocol_digest):
        raise ValueError("answer_transition_score_binding_invalid")

    answers_by_arm: dict[str, list[int | None]] = {}
    receipt_bindings: dict[str, dict[str, str]] = {}
    score_receipts = score.get("invocation_receipt_bindings")
    if not isinstance(score_receipts, Mapping):
        raise ValueError("answer_transition_score_receipts_missing")
    for arm in ARMS:
        state = journal.arm_state(protocol_digest=protocol_digest, arm=arm)
        receipt = state.get("receipt")
        if state.get("status") != "completed" or not isinstance(receipt, Mapping):
            raise ValueError("answer_transition_pair_arm_incomplete:" + arm)
        request = receipt.get("request")
        if (not isinstance(request, Mapping)
                or request.get("prompt_digest") != protocol[
                    "invocation_prompt_digests"][arm].removeprefix("sha256:")):
            raise ValueError("answer_transition_prompt_binding_mismatch:" + arm)
        binding = score_receipts.get(arm)
        if (not isinstance(binding, Mapping)
                or binding.get("receipt_id") != receipt.get("receipt_id")
                or binding.get("receipt_digest") != receipt.get("receipt_digest")
                or binding.get("output_digest") != receipt.get("output_digest")):
            raise ValueError("answer_transition_score_receipt_mismatch:" + arm)
        raw = receipt.get("output_text")
        if not isinstance(raw, str):
            raise ValueError("answer_transition_output_missing:" + arm)
        decoded = json.loads(raw, parse_constant=_reject_constant)
        answers = decoded.get("answers") if isinstance(decoded, Mapping) else None
        if (not isinstance(answers, list) or len(answers) != len(probe_digests)
                or any(value is not None and type(value) is not int
                    for value in answers)):
            raise ValueError("answer_transition_answer_shape_invalid:" + arm)
        answers_by_arm[arm] = answers
        receipt_bindings[arm] = {
            "receipt_id": str(receipt["receipt_id"]),
            "receipt_digest": str(receipt["receipt_digest"]),
            "request_digest": str(request["request_digest"]),
            "prompt_digest": "sha256:" + str(request["prompt_digest"]),
        }

    cross_tab: Counter[tuple[str, str, str]] = Counter()
    relation_counts: Counter[str] = Counter()
    both_wrong_relations: Counter[str] = Counter()
    per_probe: list[dict[str, str]] = []
    for index, probe_digest in enumerate(probe_digests):
        scored = scored_rows[index]
        if (not isinstance(scored, Mapping)
                or scored.get("probe_binding_digest") != probe_digest):
            raise ValueError("answer_transition_score_probe_order_mismatch")
        present_outcome = scored.get(ARMS[0])
        omitted_outcome = scored.get(ARMS[1])
        if present_outcome not in _OUTCOMES or omitted_outcome not in _OUTCOMES:
            raise ValueError("answer_transition_scored_outcome_invalid")
        present_answer = answers_by_arm[ARMS[0]][index]
        omitted_answer = answers_by_arm[ARMS[1]][index]
        if ((present_answer is None) != (present_outcome == "abstained")
                or (omitted_answer is None) != (omitted_outcome == "abstained")):
            raise ValueError("answer_transition_score_answer_disagreement")
        relation = ("both_abstained" if present_answer is None and omitted_answer is None
            else "omitted_only_answered" if present_answer is None
            else "present_only_answered" if omitted_answer is None
            else "same_answer" if present_answer == omitted_answer
            else "different_answers")
        cross_tab[(present_outcome, omitted_outcome, relation)] += 1
        relation_counts[relation] += 1
        if present_outcome == omitted_outcome == "incorrect":
            both_wrong_relations[relation] += 1
        per_probe.append({
            "probe_binding_digest": probe_digest,
            "present_outcome": present_outcome,
            "omitted_outcome": omitted_outcome,
            "response_relation": relation,
        })

    cross_tab_rows = [
        {"present_outcome": present, "omitted_outcome": omitted,
            "response_relation": relation, "count": cross_tab[(present, omitted, relation)]}
        for present in _OUTCOMES for omitted in _OUTCOMES for relation in _RELATIONS
    ]
    semantic = {
        "schema_version": "sentientos.negative_guidance_answer_transitions:v1",
        "task_generation_seed": task_generation_seed,
        "task_digest": protocol["task_digest"],
        "protocol_digest": protocol_digest,
        "score_digest": score.get("score_digest"),
        "probe_count": len(probe_digests),
        "arm_receipt_bindings": receipt_bindings,
        "correctness_response_cross_tab": cross_tab_rows,
        "both_incorrect_answer_relation_counts": {
            "same_wrong_answer": both_wrong_relations["same_answer"],
            "different_wrong_answers": both_wrong_relations["different_answers"],
        },
        "response_relation_counts": {name: relation_counts[name]
            for name in _RELATIONS},
        "per_probe_outcomes": per_probe,
        "answer_values_excluded": True,
        "raw_prompts_and_model_outputs_excluded": True,
        "score_source": "verified_pair_journal_owner_score",
        "independent_scorer_attested": False,
        "learning_established": False,
        "causal_effect_established": False,
        "authority": False,
    }
    return {**semantic, "report_digest": digest(semantic)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--journal-root", required=True, type=Path)
    parser.add_argument("--pair", required=True, action="append",
        metavar="SEED:PROTOCOL_DIGEST",
        help="Repeat for each completed pair; digest includes sha256: prefix")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    pairs = []
    for value in args.pair:
        seed_text, separator, protocol_hex = value.partition(":sha256:")
        if not separator or not seed_text.isdecimal():
            raise SystemExit("answer_transition_pair_argument_invalid")
        pairs.append(analyze_pair(journal_root=args.journal_root,
            task_generation_seed=int(seed_text),
            protocol_digest="sha256:" + protocol_hex))
    semantic = {
        "schema_version": "sentientos.negative_guidance_answer_transitions_series:v1",
        "pairs": pairs,
        "pair_count": len(pairs),
        "aggregate_both_incorrect_answer_relation_counts": {
            name: sum(pair["both_incorrect_answer_relation_counts"][name]
                for pair in pairs)
            for name in ("same_wrong_answer", "different_wrong_answers")},
        "answer_values_excluded": True,
        "independent_scorer_attested": False,
        "learning_established": False,
        "causal_effect_established": False,
        "authority": False,
    }
    report = {**semantic, "report_digest": digest(semantic)}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(report, handle, indent=2, sort_keys=True,
            ensure_ascii=False, allow_nan=False)
        handle.write("\n")
    print(json.dumps({
        "schema_version": report["schema_version"],
        "pair_count": report["pair_count"],
        "aggregate_both_incorrect_answer_relation_counts":
            report["aggregate_both_incorrect_answer_relation_counts"],
        "answer_values_excluded": True,
        "causal_effect_established": False,
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
