from __future__ import annotations

import hashlib

import pytest

from sentientos.experimental_procedural_skill import (
    build_experimental_procedure,
    build_target_validated_procedure_from_skill,
    execute_experimental_candidate,
    validate_experimental_procedure,
)
from sentientos.experimental_procedural_skill_archive import (
    build_experimental_procedure_archive,
)
from work.acquisition_strategy_history_ablation import (
    build_acquisition_strategy_outcome_record,
)
from work.history_guided_bounded_composition import (
    build_composition_pair_strategy_inventory,
    reverify_compositions_with_support_fit_fallback,
    reverify_history_guided_composition_search,
    search_compositions_with_support_fit_fallback,
    search_compositions_with_strategy_history,
    prepare_ordered_pair_history_generation_extension,
)

pytestmark = pytest.mark.no_legacy_skip

_CONTEXT = "ctx_" + "a" * 64
_PROFILE = "sha256:" + "c" * 64
_SOURCE_PROFILE = "sha256:" + "9" * 64
_ARCHIVE_SOURCE = "sha256:" + "d" * 64
_HISTORY_INVENTORY = {
    "evidence_id": "history-pair-inventory-v1",
    "evidence_digest": "sha256:" + "e" * 64,
    "evidence_type": "frozen_strategy_outcome_inventory",
}


def _proof(*, evidence_ref, expected_bindings):
    return {"evidence_id": evidence_ref["evidence_id"],
        "evidence_digest": evidence_ref["evidence_digest"],
        "verified": True, "bindings": expected_bindings}


def _qualified_affine(skill_id: str, multiplier: int,
        offset: int) -> dict:
    skill = build_experimental_procedure(
        skill_id=skill_id, task_family_id="affine-pair-family",
        input_type="integer", output_type="integer",
        program=[{"op": "integer_affine", "multiplier": multiplier,
            "offset": offset}],
        source_bindings=[{"source_id": "source-" + skill_id,
            "source_digest": "sha256:" + "f" * 64}],
        recurrence_context_id=_CONTEXT)
    acquisition = [{"input": 1, "expected_output": multiplier + offset,
        "recurrence_context_id": _CONTEXT}]
    validation = [{"input": value,
        "expected_output": multiplier * value + offset,
        "recurrence_context_id": _CONTEXT} for value in (2, 3)]
    receipt = validate_experimental_procedure(skill=skill,
        acquisition_examples=acquisition,
        validation_examples=validation)
    return build_target_validated_procedure_from_skill(skill=skill,
        validation_receipt=receipt, skill_id=skill_id + "-qualified")


def _qualified_text_boolean(skill_id: str) -> dict:
    skill = build_experimental_procedure(
        skill_id=skill_id, task_family_id="text-predicate-family",
        input_type="text", output_type="boolean",
        program=[{"op": "text_starts_with_literal", "value": "mark"}],
        source_bindings=[{"source_id": "source-" + skill_id,
            "source_digest": "sha256:" + "f" * 64}],
        recurrence_context_id=_CONTEXT)
    acquisition = [
        {"input": "mark one", "expected_output": True,
            "recurrence_context_id": _CONTEXT},
        {"input": "other one", "expected_output": False,
            "recurrence_context_id": _CONTEXT},
    ]
    validation = [
        {"input": "marker two", "expected_output": True,
            "recurrence_context_id": _CONTEXT},
        {"input": "two mark", "expected_output": False,
            "recurrence_context_id": _CONTEXT},
    ]
    receipt = validate_experimental_procedure(skill=skill,
        acquisition_examples=acquisition, validation_examples=validation)
    return build_target_validated_procedure_from_skill(skill=skill,
        validation_receipt=receipt, skill_id=skill_id + "-qualified")


def test_text_to_boolean_composition_is_available_to_history_pair_selector():
    reverse = build_experimental_procedure(
        skill_id="text-reverse", task_family_id="text-transform-family",
        input_type="text", output_type="text",
        program=[{"op": "text_reverse"}],
        source_bindings=[{"source_id": "source-text-reverse",
            "source_digest": "sha256:" + "f" * 64}],
        recurrence_context_id=_CONTEXT)
    reverse_receipt = validate_experimental_procedure(skill=reverse,
        acquisition_examples=[{"input": "abc", "expected_output": "cba",
            "recurrence_context_id": _CONTEXT}],
        validation_examples=[
            {"input": "mark", "expected_output": "kram",
                "recurrence_context_id": _CONTEXT},
            {"input": "abc mark", "expected_output": "kram cba",
                "recurrence_context_id": _CONTEXT},
        ])
    qualified_reverse = build_target_validated_procedure_from_skill(
        skill=reverse, validation_receipt=reverse_receipt,
        skill_id="text-reverse-qualified")
    archive = build_experimental_procedure_archive(
        archive_id="text-to-boolean-composition-test",
        procedures=[qualified_reverse,
            _qualified_text_boolean("text-prefix-predicate")],
        source_protocol_digest=_ARCHIVE_SOURCE)

    inventory = build_composition_pair_strategy_inventory(archive=archive,
        task_profile_digest=_PROFILE, input_type="text", output_type="boolean")
    result = _search(archive, inventory, [])

    assert inventory["pair_strategy_count"] == 1
    assert result["search_mode"] == "exhaustive_without_complete_history"
    assert result["ordered_pair_evaluations"] == 2
    assert result["search_receipt"]["type_compatible_pair_count"] == 1
    assert len(result["selected_candidates"]) == 1
    assert execute_experimental_candidate(
        result["selected_candidates"][0], "kram") is True

    records = _complete_pair_history(archive, inventory,
        ("text-reverse-qualified", "text-prefix-predicate-qualified"))
    history_result = _search(archive, inventory, records,
        history_task_profile_digests=[_PROFILE],
        allow_same_profile_history=True)

    assert history_result["search_mode"] == "history_guided_pair"
    assert len(history_result["selected_candidates"]) == 1
    assert execute_experimental_candidate(
        history_result["selected_candidates"][0], "kram") is True


def _archive() -> dict:
    return build_experimental_procedure_archive(
        archive_id="history-guided-pair-test",
        procedures=[_qualified_affine("source-a", 2, 1),
            _qualified_affine("source-b", 3, 1),
            _qualified_affine("source-c", 5, 2)],
        source_protocol_digest=_ARCHIVE_SOURCE)


def _inventory(archive: dict) -> dict:
    return build_composition_pair_strategy_inventory(archive=archive,
        task_profile_digest=_PROFILE,
        input_type="integer", output_type="integer")


def test_pair_strategy_revisions_are_profile_independent_but_inventories_are_not():
    archive = _archive()
    source_inventory = build_composition_pair_strategy_inventory(
        archive=archive, task_profile_digest=_SOURCE_PROFILE,
        input_type="integer", output_type="integer")
    target_inventory = build_composition_pair_strategy_inventory(
        archive=archive, task_profile_digest=_PROFILE,
        input_type="integer", output_type="integer")

    assert source_inventory["strategy_revision_digests"] == target_inventory[
        "strategy_revision_digests"]
    assert source_inventory["inventory_digest"] != target_inventory[
        "inventory_digest"]
    assert source_inventory["task_profile_digest"] == _SOURCE_PROFILE
    assert target_inventory["task_profile_digest"] == _PROFILE


def _complete_pair_history(archive: dict, inventory: dict,
        successful_pair: tuple[str, str], *,
        task_profile_digest: str = _PROFILE) -> list[dict]:
    records = []
    for strategy in inventory["pair_strategies"]:
        succeeds = (strategy["first_skill_id"],
            strategy["second_skill_id"]) == successful_pair
        for observation in range(2):
            evidence_ref = {"evidence_id":
                f"pair-outcome-{len(records)}-{observation}",
                "evidence_digest": "sha256:" + hashlib.sha256(
                    f"{strategy['strategy_id']}|{observation}".encode()
                    ).hexdigest(),
                "evidence_type": "independently_scored_strategy_outcome"}
            records.append(build_acquisition_strategy_outcome_record(
                record_id=f"pair-record-{len(records)}",
                strategy_id=strategy["strategy_id"],
                strategy_revision_digest=strategy[
                    "strategy_revision_digest"],
                source_task_digest="sha256:" + hashlib.sha256(
                    f"task-{len(records)}".encode()).hexdigest(),
                task_profile_digest=task_profile_digest,
                procedure_archive_digest=archive["archive_digest"],
                termination_status="qualified" if succeeds else "failed",
                pair_evaluations=1, candidate_example_evaluations=2,
                feedback_label_count=2, selection_work_units=1,
                elapsed_ns=100, peak_memory_bytes=512,
                evidence_ref=evidence_ref,
                evidence_verifier=lambda *, evidence_ref,
                    expected_bindings: _proof(evidence_ref=evidence_ref,
                        expected_bindings=expected_bindings)))
    return records


def _search(archive: dict, inventory: dict,
        history: list[dict], *,
        history_task_profile_digests: list[str] | None = None,
        allow_same_profile_history: bool = False,
        event_observer=None) -> dict:
    return search_compositions_with_strategy_history(
        archive=archive, pair_inventory=inventory,
        context_transfer_protocols=[], max_pair_evaluations=100,
        history_records=history,
        history_inventory_evidence_ref=_HISTORY_INVENTORY,
        history_inventory_verifier=lambda *, evidence_ref,
            expected_bindings: _proof(evidence_ref=evidence_ref,
                expected_bindings=expected_bindings),
        outcome_evidence_verifier=lambda *, evidence_ref,
            expected_bindings: _proof(evidence_ref=evidence_ref,
                expected_bindings=expected_bindings),
        history_task_profile_digests=history_task_profile_digests,
        allow_same_profile_history=allow_same_profile_history,
        event_observer=event_observer)


def _search_with_support_fallback(archive: dict, inventory: dict,
        history: list[dict], support_examples: list[dict], *,
        max_pair_evaluations: int = 100,
        max_total_pair_evaluations: int = 200) -> dict:
    return search_compositions_with_support_fit_fallback(
        archive=archive, pair_inventory=inventory,
        context_transfer_protocols=[],
        max_pair_evaluations=max_pair_evaluations,
        history_records=history,
        history_inventory_evidence_ref=_HISTORY_INVENTORY,
        history_inventory_verifier=lambda *, evidence_ref,
            expected_bindings: _proof(evidence_ref=evidence_ref,
                expected_bindings=expected_bindings),
        outcome_evidence_verifier=lambda *, evidence_ref,
            expected_bindings: _proof(evidence_ref=evidence_ref,
                expected_bindings=expected_bindings),
        support_examples=support_examples,
        max_total_pair_evaluations=max_total_pair_evaluations)


def _candidate_for_pair(candidates: list[dict], inventory: dict,
        first_skill_id: str, second_skill_id: str) -> dict:
    pair = next(row for row in inventory["pair_strategies"]
        if row["first_skill_id"] == first_skill_id
        and row["second_skill_id"] == second_skill_id)
    return next(candidate for candidate in candidates
        if candidate["source_skill_digests"] == [
            pair["first_skill_digest"], pair["second_skill_digest"]])


def _separating_support(*, target: dict, rejected: dict) -> list[dict]:
    rows = []
    for value in range(-20, 21):
        target_output = execute_experimental_candidate(target, value)
        rejected_output = execute_experimental_candidate(rejected, value)
        if target_output != rejected_output:
            rows.append({"input": value, "observed_output": target_output})
        if len(rows) == 2:
            return rows
    raise AssertionError("test candidate pair has no two separating inputs")


def test_source_family_history_can_select_for_excluded_target_profile() -> None:
    archive = _archive()
    inventory = _inventory(archive)
    records = _complete_pair_history(archive, inventory,
        ("source-a-qualified", "source-b-qualified"),
        task_profile_digest=_SOURCE_PROFILE)

    result = _search(archive, inventory, records,
        history_task_profile_digests=[_SOURCE_PROFILE])

    assert result["search_mode"] == "history_guided_pair"
    assert result["history_selection_record"]["task_profile_digest"] == _PROFILE
    assert result["history_selection_record"]["history_task_profile_digests"] == [
        _SOURCE_PROFILE]
    assert result["selected_pair"]["first_skill_id"] == "source-a-qualified"
    assert result["selected_pair"]["second_skill_id"] == "source-b-qualified"


def test_source_history_scope_rejects_target_profile_leak() -> None:
    archive = _archive()
    inventory = _inventory(archive)
    records = _complete_pair_history(archive, inventory,
        ("source-a-qualified", "source-b-qualified"),
        task_profile_digest=_SOURCE_PROFILE)

    with pytest.raises(ValueError,
            match="acquisition_strategy_history_profile_scope_includes_target"):
        _search(archive, inventory, records,
            history_task_profile_digests=[_SOURCE_PROFILE, _PROFILE])


def test_same_profile_history_requires_and_accepts_explicit_opt_in() -> None:
    archive = _archive()
    inventory = _inventory(archive)
    records = _complete_pair_history(archive, inventory,
        ("source-a-qualified", "source-b-qualified"))

    with pytest.raises(ValueError,
            match="acquisition_strategy_history_profile_scope_includes_target"):
        _search(archive, inventory, records,
            history_task_profile_digests=[_PROFILE])

    result = _search(archive, inventory, records,
        history_task_profile_digests=[_PROFILE],
        allow_same_profile_history=True)

    assert result["search_mode"] == "history_guided_pair"
    assert result["history_selection_record"][
        "history_task_profile_digests"] == [_PROFILE]
    assert result["selected_pair"]["first_skill_id"] == "source-a-qualified"
    assert result["selected_pair"]["second_skill_id"] == "source-b-qualified"


def test_complete_history_selects_pair_before_bounded_composition_search() -> None:
    archive = _archive()
    inventory = _inventory(archive)
    records = _complete_pair_history(archive, inventory,
        ("source-a-qualified", "source-b-qualified"))

    observed_events = []
    warm = _search(archive, inventory, records,
        event_observer=lambda kind, details: observed_events.append(
            (kind, dict(details))))
    cold = _search(archive, inventory, [])

    assert warm["search_mode"] == "history_guided_pair"
    assert warm["history_complete_for_pair_inventory"] is True
    assert warm["ordered_pair_evaluations"] == 4
    assert sum(kind == "pair_evaluation" for kind, _ in observed_events) == (
        warm["ordered_pair_evaluations"])
    assert sum(kind == "selection_work_unit"
        for kind, _ in observed_events) == warm["selection_work_units"]
    assert warm["selected_pair"]["first_skill_id"] == "source-a-qualified"
    assert warm["selected_pair"]["second_skill_id"] == "source-b-qualified"
    assert len(warm["selected_candidates"]) == 1
    assert warm["history_records_scanned"] == len(records)
    assert warm["selection_work_units"] > 0
    assert cold["search_mode"] == "exhaustive_without_complete_history"
    assert cold["ordered_pair_evaluations"] == 9
    assert len(cold["selected_candidates"]) == len(cold["candidates"])
    assert warm["heldout_answers_accessed"] is False
    assert warm["candidate_qualification_performed"] is False
    assert reverify_history_guided_composition_search(
        search_plan=warm, archive=archive, pair_inventory=inventory,
        context_transfer_protocols=[], max_pair_evaluations=100,
        history_records=records,
        history_inventory_evidence_ref=_HISTORY_INVENTORY,
        history_inventory_verifier=lambda *, evidence_ref,
            expected_bindings: _proof(evidence_ref=evidence_ref,
                expected_bindings=expected_bindings),
        outcome_evidence_verifier=lambda *, evidence_ref,
            expected_bindings: _proof(evidence_ref=evidence_ref,
                expected_bindings=expected_bindings))["candidate_lineage_preserved"] is True


def test_partial_history_cannot_narrow_the_candidate_pair_inventory() -> None:
    archive = _archive()
    inventory = _inventory(archive)
    all_records = _complete_pair_history(archive, inventory,
        ("source-a-qualified", "source-b-qualified"))
    one_strategy = inventory["pair_strategies"][0]["strategy_id"]
    partial = [row for row in all_records
        if row["strategy_id"] == one_strategy]

    result = _search(archive, inventory, partial)

    assert result["search_mode"] == "exhaustive_without_complete_history"
    assert result["history_complete_for_pair_inventory"] is False
    assert result["ordered_pair_evaluations"] == 9


def test_support_fit_fallback_keeps_history_selected_pair_when_it_fits():
    archive = _archive()
    inventory = _inventory(archive)
    records = _complete_pair_history(archive, inventory,
        ("source-a-qualified", "source-b-qualified"))
    selected = _search(archive, inventory, records)["selected_candidates"][0]
    support = [{"input": value,
        "observed_output": execute_experimental_candidate(selected, value)}
        for value in (2, 3)]

    result = _search_with_support_fallback(archive, inventory, records, support)

    assert result["fallback_triggered"] is False
    assert result["fallback_reason"] is None
    assert result["search_mode"] == "history_guided_pair"
    assert result["support_probe"]["support_fit"] is True
    assert result["support_probe"]["support_example_evaluations"] == 2
    assert result["ordered_pair_evaluations"] == (
        result["primary_ordered_pair_evaluations"])
    assert result["candidate_digests"] == [selected["candidate_digest"]]


def test_support_fit_fallback_restores_candidates_for_task_mismatch():
    archive = _archive()
    inventory = _inventory(archive)
    records = _complete_pair_history(archive, inventory,
        ("source-a-qualified", "source-b-qualified"))
    primary = _search(archive, inventory, records)
    exhaustive = _search(archive, inventory, [])
    target = _candidate_for_pair(exhaustive["candidates"], inventory,
        "source-b-qualified", "source-c-qualified")
    rejected = primary["selected_candidates"][0]
    support = _separating_support(target=target, rejected=rejected)

    result = _search_with_support_fallback(archive, inventory, records, support)

    assert result["fallback_triggered"] is True
    assert result["fallback_reason"] == "selected_pair_support_mismatch"
    assert result["search_mode"] == (
        "history_guided_pair_with_exhaustive_fallback")
    assert result["support_probe"]["support_fit"] is False
    assert result["support_probe"]["support_example_evaluations"] == 2
    assert target["candidate_digest"] in result["candidate_digests"]
    assert result["ordered_pair_evaluations"] == (
        result["primary_ordered_pair_evaluations"]
        + result["fallback_ordered_pair_evaluations"])
    replay = reverify_compositions_with_support_fit_fallback(
        search_plan=result, archive=archive, pair_inventory=inventory,
        context_transfer_protocols=[], max_pair_evaluations=100,
        history_records=records,
        history_inventory_evidence_ref=_HISTORY_INVENTORY,
        history_inventory_verifier=lambda *, evidence_ref,
            expected_bindings: _proof(evidence_ref=evidence_ref,
                expected_bindings=expected_bindings),
        outcome_evidence_verifier=lambda *, evidence_ref,
            expected_bindings: _proof(evidence_ref=evidence_ref,
                expected_bindings=expected_bindings),
        support_examples=support,
        max_total_pair_evaluations=200)
    assert replay["fallback_replayed"] is True
    assert replay["heldout_answers_accessed"] is False
    changed_support = [dict(row) for row in support]
    changed_support[0]["observed_output"] += 1
    with pytest.raises(ValueError,
            match="composition_pair_support_fallback_replay_mismatch"):
        reverify_compositions_with_support_fit_fallback(
            search_plan=result, archive=archive, pair_inventory=inventory,
            context_transfer_protocols=[], max_pair_evaluations=100,
            history_records=records,
            history_inventory_evidence_ref=_HISTORY_INVENTORY,
            history_inventory_verifier=lambda *, evidence_ref,
                expected_bindings: _proof(evidence_ref=evidence_ref,
                    expected_bindings=expected_bindings),
            outcome_evidence_verifier=lambda *, evidence_ref,
                expected_bindings: _proof(evidence_ref=evidence_ref,
                    expected_bindings=expected_bindings),
            support_examples=changed_support,
            max_total_pair_evaluations=200)


def test_incomplete_history_stays_exhaustive_without_support_probe():
    archive = _archive()
    inventory = _inventory(archive)
    exhaustive = _search(archive, inventory, [])
    target = exhaustive["candidates"][0]
    support = [{"input": value,
        "observed_output": execute_experimental_candidate(target, value)}
        for value in (2, 3)]

    result = _search_with_support_fallback(archive, inventory, [], support)

    assert result["fallback_triggered"] is False
    assert result["support_probe"] is None
    assert result["search_mode"] == "exhaustive_without_complete_history"
    assert result["candidate_digests"] == [
        row["candidate_digest"] for row in exhaustive["candidates"]]
    assert result["ordered_pair_evaluations"] == (
        result["primary_ordered_pair_evaluations"])


def test_support_fit_fallback_requires_nonempty_example_rows():
    archive = _archive()
    inventory = _inventory(archive)
    with pytest.raises(ValueError,
            match="composition_pair_support_examples_invalid"):
        _search_with_support_fallback(archive, inventory, [], [])


def test_support_fit_fallback_requires_budget_for_primary_and_fallback():
    archive = _archive()
    inventory = _inventory(archive)
    support = [{"input": 2, "observed_output": 10}]
    with pytest.raises(ValueError,
            match="composition_pair_support_fallback_budget_invalid"):
        _search_with_support_fallback(archive, inventory, [], support,
            max_pair_evaluations=4, max_total_pair_evaluations=7)


def test_tampered_pair_inventory_is_rebuilt_and_rejected() -> None:
    archive = _archive()
    inventory = _inventory(archive)
    tampered = {**inventory, "inventory_work_units": 0}
    semantic = {key: value for key, value in tampered.items()
        if key != "inventory_digest"}
    tampered["inventory_digest"] = "sha256:" + hashlib.sha256(
        __import__("json").dumps(semantic, ensure_ascii=False,
            sort_keys=True, separators=(",", ":"), allow_nan=False
            ).encode()).hexdigest()

    with pytest.raises(ValueError,
            match="composition_pair_history_inventory_replay_mismatch"):
        _search(archive, tampered, [])

def _generation_pair_records(archive: dict, inventory: dict,
        target_strategy_id: str, *, generation: int,
        task_count: int) -> list[dict]:
    records = []
    for task_index in range(task_count):
        task_digest = "sha256:" + hashlib.sha256(
            f"generation-{generation}-task-{task_index}".encode()).hexdigest()
        for pair in inventory["pair_strategies"]:
            evidence_ref = {"evidence_id":
                f"generation-{generation}-{task_index}-{pair['strategy_id']}",
                "evidence_digest": "sha256:" + hashlib.sha256(
                    f"generation-{generation}|{task_index}|"
                    f"{pair['strategy_id']}".encode()).hexdigest(),
                "evidence_type": "independently_scored_strategy_outcome"}
            records.append(build_acquisition_strategy_outcome_record(
                record_id=f"generation-{generation}-{task_index}-"
                    f"{pair['strategy_id']}",
                strategy_id=pair["strategy_id"],
                strategy_revision_digest=pair["strategy_revision_digest"],
                source_task_digest=task_digest,
                task_profile_digest=_PROFILE,
                procedure_archive_digest=archive["archive_digest"],
                termination_status=("qualified"
                    if pair["strategy_id"] == target_strategy_id else "failed"),
                pair_evaluations=1, candidate_example_evaluations=2,
                feedback_label_count=2, selection_work_units=1,
                elapsed_ns=100, peak_memory_bytes=512,
                evidence_ref=evidence_ref,
                evidence_verifier=lambda *, evidence_ref,
                    expected_bindings: _proof(evidence_ref=evidence_ref,
                        expected_bindings=expected_bindings)))
    return records


def test_cumulative_pair_history_extension_changes_later_selection() -> None:
    archive = _archive()
    inventory = _inventory(archive)
    seed_target = next(row for row in inventory["pair_strategies"]
        if row["first_skill_id"] == "source-a-qualified"
        and row["second_skill_id"] == "source-b-qualified")
    alternative = next(row for row in inventory["pair_strategies"]
        if row["strategy_id"] != seed_target["strategy_id"])
    seed = _complete_pair_history(archive, inventory,
        ("source-a-qualified", "source-b-qualified"))
    generation_records = _generation_pair_records(archive, inventory,
        alternative["strategy_id"], generation=1, task_count=3)

    extension = prepare_ordered_pair_history_generation_extension(
        pair_inventory=inventory, prior_history_records=seed,
        generation_records=generation_records, generation_index=1,
        outcome_evidence_verifier=lambda *, evidence_ref,
            expected_bindings: _proof(evidence_ref=evidence_ref,
                expected_bindings=expected_bindings))

    assert extension["generation_index"] == 1
    assert extension["custodian_signature_required"] is True
    assert extension["custodian_attestation_payload"]["generation_index"] == 1
    assert extension["custodian_attestation_payload"]["extension_digest"] == (
        extension["extension_digest"])
    assert extension["custodian_attestation_payload"]["history_inventory_bindings"] == (
        extension["history_inventory_bindings"])
    assert extension["authority"] is False
    assert extension["answer_values_recorded"] is False
    assert extension["heldout_answers_accessed"] is False
    assert extension["history_inventory_bindings"]["history_record_count"] == (
        len(seed) + len(generation_records))
    assert extension["generation_record_ids"] == sorted(
        row["record_id"] for row in generation_records)

    cumulative = _search(archive, inventory, extension["history_records"])
    assert cumulative["search_mode"] == "history_guided_pair"
    assert cumulative["history_selection_record"]["history_inventory_digest"] == (
        extension["history_inventory_bindings"]["history_inventory_digest"])
    assert cumulative["selected_strategy_id"] == alternative["strategy_id"]
    assert cumulative["history_selection_record"]["history_record_count"] == (
        len(seed) + len(generation_records))


def test_cumulative_pair_history_extension_rejects_scope_and_duplicates() -> None:
    archive = _archive()
    inventory = _inventory(archive)
    seed = _complete_pair_history(archive, inventory,
        ("source-a-qualified", "source-b-qualified"))
    strategy = inventory["pair_strategies"][0]
    record = _generation_pair_records(archive, inventory,
        strategy["strategy_id"], generation=2, task_count=1)[0]

    with pytest.raises(ValueError,
            match="composition_pair_generation_history_duplicate_outcome"):
        prepare_ordered_pair_history_generation_extension(
            pair_inventory=inventory, prior_history_records=seed,
            generation_records=[record, record], generation_index=2,
            outcome_evidence_verifier=lambda *, evidence_ref,
                expected_bindings: _proof(evidence_ref=evidence_ref,
                    expected_bindings=expected_bindings))

    wrong_profile = build_acquisition_strategy_outcome_record(
        record_id="wrong-profile-record", strategy_id=strategy["strategy_id"],
        strategy_revision_digest=strategy["strategy_revision_digest"],
        source_task_digest="sha256:" + "1" * 64,
        task_profile_digest=_SOURCE_PROFILE,
        procedure_archive_digest=archive["archive_digest"],
        termination_status="qualified", pair_evaluations=1,
        candidate_example_evaluations=2, feedback_label_count=2,
        selection_work_units=1, elapsed_ns=100, peak_memory_bytes=512,
        evidence_ref={"evidence_id": "wrong-profile-evidence",
            "evidence_digest": "sha256:" + "2" * 64,
            "evidence_type": "independently_scored_strategy_outcome"},
        evidence_verifier=lambda *, evidence_ref, expected_bindings:
            _proof(evidence_ref=evidence_ref,
                expected_bindings=expected_bindings))
    with pytest.raises(ValueError,
            match="composition_pair_generation_history_scope_mismatch"):
        prepare_ordered_pair_history_generation_extension(
            pair_inventory=inventory, prior_history_records=seed,
            generation_records=[wrong_profile], generation_index=2,
            outcome_evidence_verifier=lambda *, evidence_ref,
                expected_bindings: _proof(evidence_ref=evidence_ref,
                    expected_bindings=expected_bindings))
