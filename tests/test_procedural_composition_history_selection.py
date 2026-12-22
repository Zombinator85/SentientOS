from __future__ import annotations

import hashlib

import pytest

from sentientos.experimental_candidate_equivalence import (
    normalize_candidate_program,
)
from sentientos.experimental_procedural_skill import (
    build_context_transfer_protocol,
    build_experimental_procedure,
    build_target_validated_procedure_from_skill,
    validate_experimental_procedure,
)
from sentientos.experimental_procedural_skill_archive import (
    build_experimental_procedure_archive,
    filter_experimental_procedure_composition_candidates,
    search_experimental_procedure_compositions,
)
from work.acquisition_strategy_history_ablation import (
    build_acquisition_strategy_outcome_record,
)
from work.procedural_composition_history_selection import (
    reverify_procedural_composition_history_selection,
    select_procedural_composition_by_history,
)

pytestmark = pytest.mark.no_legacy_skip


def _context(letter: str) -> str:
    return "ctx_" + letter * 64


def _qualified_rewrite(*, skill_id: str, context: str,
        preceding: str, target: str, replacement: str):
    skill = build_experimental_procedure(skill_id=skill_id,
        task_family_id="conditional-text", input_type="text",
        output_type="text", program=[{"op": "text_replace_after_token",
            "preceding_token": preceding, "target_token": target,
            "replacement": replacement}],
        source_bindings=[{"source_id": "source-" + skill_id,
            "source_digest": "sha256:" + "1" * 64}],
        recurrence_context_id=context)
    acquisition = [{"input": preceding + " " + target,
        "expected_output": preceding + " " + replacement,
        "recurrence_context_id": context}]
    validation = [{"input": "unmatched token",
        "expected_output": "unmatched token",
        "recurrence_context_id": context},
        {"input": preceding + " " + target + " tail",
        "expected_output": preceding + " " + replacement + " tail",
        "recurrence_context_id": context}]
    receipt = validate_experimental_procedure(skill=skill,
        acquisition_examples=acquisition, validation_examples=validation)
    return build_target_validated_procedure_from_skill(skill=skill,
        validation_receipt=receipt, skill_id=skill_id + "-qualified")


def _record(*, record_id: str, strategy_id: str, revision: str,
        profile: str, archive_digest: str, qualified: bool):
    ref = {"evidence_id": "score-" + record_id,
        "evidence_digest": "sha256:" + hashlib.sha256(
            record_id.encode()).hexdigest(),
        "evidence_type": "independently_scored_strategy_outcome"}
    bindings_seen = {}

    def verify(*, evidence_ref, expected_bindings):
        valid = evidence_ref == ref
        bindings_seen.update(expected_bindings)
        return {"evidence_id": evidence_ref["evidence_id"],
            "evidence_digest": evidence_ref["evidence_digest"],
            "verified": valid,
            "bindings": dict(expected_bindings) if valid else {}}

    row = build_acquisition_strategy_outcome_record(
        record_id=record_id, strategy_id=strategy_id,
        strategy_revision_digest=revision,
        source_task_digest="sha256:" + hashlib.sha256(
            (record_id + "-task").encode()).hexdigest(),
        task_profile_digest=profile,
        procedure_archive_digest=archive_digest,
        termination_status="qualified" if qualified else "failed",
        pair_evaluations=4, candidate_example_evaluations=8,
        feedback_label_count=3, selection_work_units=6,
        elapsed_ns=100, peak_memory_bytes=1024,
        evidence_ref=ref, evidence_verifier=verify)
    return row


def test_history_selects_semantics_but_keeps_current_context_lineage():
    source_a = _qualified_rewrite(skill_id="source-a", context=_context("a"),
        preceding="before", target="old", replacement="new")
    source_b = _qualified_rewrite(skill_id="source-b", context=_context("b"),
        preceding="other", target="stale", replacement="fresh")
    source_c = _qualified_rewrite(skill_id="source-c", context=_context("d"),
        preceding="third", target="pending", replacement="done")
    archive = build_experimental_procedure_archive(
        archive_id="history-selection-test",
        procedures=[source_a, source_b, source_c],
        source_protocol_digest="sha256:" + "2" * 64)
    target_context = _context("c")
    transfers = [build_context_transfer_protocol(
        experiment_id="history-selection-test",
        target_recurrence_context_id=target_context,
        allowed_source_context_pair=pair) for pair in (
            [_context("a"), _context("b")],
            [_context("a"), _context("d")],
            [_context("b"), _context("d")])]
    candidates, search_receipt = search_experimental_procedure_compositions(
        archive=archive, input_type="text", output_type="text",
        context_transfer_protocols=transfers, max_pair_evaluations=9,
        allow_same_context_pairs=True, preserve_components=True)
    target_semantic = next(normalize_candidate_program(
        row["program"], normalization_version=2)[
            "normalized_program_digest"] for row in candidates
        if set(row["source_skill_digests"]) == {
            source_a["skill_digest"], source_b["skill_digest"]})
    support = [{"input": "common untouched", "expected_output":
        "common untouched", "recurrence_context_id": target_context}]
    profile = "sha256:" + hashlib.sha256(b"matched-composition-profile").hexdigest()
    support_fit, _ = filter_experimental_procedure_composition_candidates(
        search_receipt=search_receipt, candidates=candidates,
        target_recurrence_context_id=target_context,
        labeled_examples=support, reuse_proven_equivalent_programs=True,
        equivalence_normalization_version=2)
    revisions = {}
    for candidate in support_fit:
        semantic = normalize_candidate_program(candidate["program"],
            normalization_version=2)["normalized_program_digest"]
        strategy_id = "semantic_" + semantic.removeprefix("sha256:")
        revisions[strategy_id] = semantic
    strategy_id_by_semantic = {
        revision: strategy_id for strategy_id, revision in revisions.items()}
    history = [_record(record_id=f"history-{index}-{trial}",
        strategy_id=strategy_id_by_semantic[semantic], revision=semantic,
        profile=profile, archive_digest=archive["archive_digest"],
        qualified=semantic == target_semantic)
        for index, semantic in enumerate(sorted(revisions.values()))
        for trial in range(2)]
    default_candidate = min(row["candidate_digest"] for row in support_fit
        if normalize_candidate_program(row["program"], normalization_version=2)[
            "normalized_program_digest"] != target_semantic)

    inventory_ref = {"evidence_id": "inventory-test",
            "evidence_digest": "sha256:" + "3" * 64,
            "evidence_type": "frozen_strategy_outcome_inventory"}
    def selection_inputs(records):
        return {"archive": archive, "search_receipt": search_receipt,
            "candidates": candidates, "input_type": "text",
            "output_type": "text", "context_transfer_protocols": transfers,
            "max_pair_evaluations": 9, "allow_same_context_pairs": True,
            "preserve_components": True,
            "target_recurrence_context_id": target_context,
            "support_examples": support, "task_profile_digest": profile,
            "history_records": records,
            "history_inventory_evidence_ref": inventory_ref,
            "history_inventory_verifier": lambda *, evidence_ref,
                expected_bindings: {"evidence_id": evidence_ref["evidence_id"],
                    "evidence_digest": evidence_ref["evidence_digest"],
                    "verified": True, "bindings": dict(expected_bindings)},
            "outcome_evidence_verifier": lambda *, evidence_ref,
                expected_bindings: {"evidence_id": evidence_ref["evidence_id"],
                    "evidence_digest": evidence_ref["evidence_digest"],
                    "verified": True, "bindings": dict(expected_bindings)},
            "default_candidate_digest": default_candidate}

    def select(records):
        return select_procedural_composition_by_history(
            **selection_inputs(records))

    without_history = select([])
    with_history = select(history)
    assert without_history["selected_candidate_digest"] == default_candidate
    assert with_history["selected_semantic_digest"] == target_semantic
    assert with_history["selected_candidate_digest"] in {
        row["candidate_digest"] for row in candidates
        if normalize_candidate_program(row["program"],
            normalization_version=2)["normalized_program_digest"]
                == target_semantic}
    assert len(set(with_history["semantic_to_lineage_candidate_digests"][
        target_semantic])) == 2
    assert set(with_history["selected_source_skill_digests"]) == {
        source_a["skill_digest"], source_b["skill_digest"]}
    assert reverify_procedural_composition_history_selection(
        selection_record=with_history,
        **selection_inputs(history)).get("lineage_preserved") is True
