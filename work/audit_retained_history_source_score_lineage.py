"""Verify score and receipt lineage for allowlisted retained-history examples.

This WSL-only, CPU audit follows the allowlist's selected records through the
private history store, verifies the durable writeback receipt binding each
record to its admitted candidate and admission, reloads each referenced
developmental run through the canonical semantic verifier, and matches
carried examples to the verified history-present score. It also summarizes evaluator-correct support available
across all three verified history conditions as an opportunity analysis; that
pooled evidence is not added to resident memory. Positive support comes from
evaluator-correct answers; incorrect and unknown outcomes remain separate
descriptive evidence. Only conflicting evaluator-correct answers for one probe
block that probe's support. The report omits relation parameters and answer
values.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from dataclasses import asdict
from pathlib import Path
import re
import stat
import sys
from typing import Any, Iterator, Mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.developmental_history_intervention_experiment import (
    DevelopmentalExperimentStore,
)
from sentientos.rootless_experimental_ollama_epistemic_session import (
    verify_rootless_historical_invocation_receipt,
)
from sentientos.resident_developmental_writeback import (
    DevelopmentalHistoryStore, MAX_RETRIEVAL_RECORDS,
)
from work.negative_guidance_intervention import digest
from work.score_history_derived_relation_candidate import (
    classify_positive_support,
)


_FAMILY = "rootless_integer_affine_transfer_low_range_v6"
_REPORT_SCHEMA = "sentientos.retained_history_source_score_lineage_audit:v4"
_CONDITIONS = ("history_present", "history_withheld", "history_restored")
_ALLOWLIST_FIELDS = {
    "allowlist_digest", "authority", "basis", "cycle_root_id",
    "inference_performed", "learning_established", "record_digests",
    "record_ids", "schema_version", "source_receipt_digest", "task_digest",
}
_AUDIT_IMPLEMENTATION_FILES = (
    "work/audit_retained_history_source_score_lineage.py",
    "sentientos/developmental_history_intervention_experiment.py",
    "sentientos/rootless_experimental_ollama_epistemic_session.py",
    "sentientos/rootless_experimental_local_model.py",
    "sentientos/resident_developmental_writeback.py",
    "work/score_history_derived_relation_candidate.py",
    "work/negative_guidance_intervention.py",
    "work/experience_induction_target_evaluation.py",
    "sentientos/local_runtime_provisioning.py",
)


def _read(path: Path, *, maximum: int = 16_000_000) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum:
        raise ValueError("retained_history_input_invalid")
    raw = path.read_bytes()

    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("retained_history_duplicate_json_key")
            result[key] = value
        return result

    value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
        parse_constant=lambda item: (_ for _ in ()).throw(
            ValueError("retained_history_json_constant:" + item)))
    if not isinstance(value, dict):
        raise ValueError("retained_history_object_required")
    return value


def _walk(value: Any) -> Iterator[Mapping[str, Any]]:
    if isinstance(value, Mapping):
        yield value
        for item in value.values():
            yield from _walk(item)
    elif isinstance(value, list):
        for item in value:
            yield from _walk(item)


def _implementation_digest() -> str:
    repository_root = Path(__file__).resolve().parents[1]
    digestor = hashlib.sha256()
    for relative_path in _AUDIT_IMPLEMENTATION_FILES:
        path = repository_root / relative_path
        if path.is_symlink() or not path.is_file():
            raise ValueError("retained_history_audit_implementation_missing")
        digestor.update(relative_path.encode("utf-8"))
        digestor.update(b"\0")
        digestor.update(path.read_bytes())
        digestor.update(b"\0")
    return "sha256:" + digestor.hexdigest()


def _private_directory(path: Path) -> Path:
    if path.is_symlink():
        raise ValueError("retained_history_private_directory_invalid")
    resolved = path.resolve(strict=True)
    if (not resolved.is_dir()
            or resolved.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
        raise ValueError("retained_history_private_directory_invalid")
    return resolved


def _history_references(value: Any) -> Iterator[str]:
    if isinstance(value, Mapping):
        for key, item in value.items():
            if key in {"history_record_ids", "selected_record_ids"} and isinstance(item, list):
                yield from (record_id for record_id in item
                    if isinstance(record_id, str)
                    and re.fullmatch(r"devrec-[0-9a-f]{24}", record_id))
            else:
                yield from _history_references(item)
    elif isinstance(value, list):
        for item in value:
            yield from _history_references(item)


def _contrastive_positive_support(observations: Mapping[tuple[str, int],
        tuple[bool | None, int, int | None]]) -> dict[str, Any]:
    """Fit from verified-correct answers and retain failures as contrastive data.

    A model failure does not contradict the task's answer when another
    observation for the same probe is evaluator-confirmed correct. Only
    disagreement between verified-correct answers blocks that probe from rule
    support; mixed correct/incorrect behavior is reported separately.
    """
    by_probe: dict[int, list[tuple[bool | None, int | None]]] = {}
    for correct, probe, answer in observations.values():
        by_probe.setdefault(probe, []).append((correct, answer))
    eligible: list[tuple[int, int]] = []
    mixed_correctness = 0
    conflicting_correct_answers = 0
    positive_with_failures = 0
    positive_with_unknowns = 0
    failure_only = 0
    unknown_only = 0
    for probe, outcomes in by_probe.items():
        correctness = {correct for correct, _ in outcomes
            if correct is not None}
        correct_answers = {answer for correct, answer in outcomes
            if correct is True and type(answer) is int}
        if True in correctness and False in correctness:
            mixed_correctness += 1
        if len(correct_answers) > 1:
            conflicting_correct_answers += 1
            continue
        if len(correct_answers) == 1:
            eligible.append((probe, next(iter(correct_answers))))
            positive_with_failures += int(False in correctness)
            positive_with_unknowns += int(any(
                correct is None for correct, _ in outcomes))
        elif False in correctness:
            failure_only += 1
        elif None in {correct for correct, _ in outcomes}:
            unknown_only += 1
    _, fit_status, support_count, distinct_inputs = classify_positive_support(
        eligible)
    return {
        "positive_support_count": support_count,
        "positive_distinct_input_count": distinct_inputs,
        "positive_support_fit_status": fit_status,
        "unambiguous_positive_input_count": len(eligible),
        "mixed_correctness_probe_input_count": mixed_correctness,
        "conflicting_verified_correct_answer_probe_input_count": (
            conflicting_correct_answers),
        "positive_probe_with_verified_failures_count": positive_with_failures,
        "positive_probe_with_unknown_outcome_count": positive_with_unknowns,
        "verified_failure_only_probe_input_count": failure_only,
        "unknown_only_probe_input_count": unknown_only,
    }


def _load_record(store: DevelopmentalHistoryStore, record_id: str,
        expected_digest: str | None = None) -> dict[str, Any]:
    record = asdict(store.get(record_id))
    if (record.get("record_id") != record_id
            or (expected_digest is not None
                and record.get("record_digest") != expected_digest)):
        raise ValueError("retained_history_record_digest_mismatch")
    return record


def audit(*, source_cycle: Path, cycle_index: Path,
        allowlist_path: Path,
        target_run_receipt: Path | None = None) -> dict[str, Any]:
    if os.name == "nt":
        raise ValueError("retained_history_posix_custody_required")
    source_cycle = _private_directory(source_cycle)
    cycle_index = _private_directory(cycle_index)
    _private_directory(allowlist_path.parent)
    if target_run_receipt is not None:
        _private_directory(target_run_receipt.parent)
    allowlist = _read(allowlist_path)
    allowlist_body = {key: value for key, value in allowlist.items()
        if key != "allowlist_digest"}
    record_ids = allowlist.get("record_ids")
    record_digests = allowlist.get("record_digests")
    if (set(allowlist) != _ALLOWLIST_FIELDS
            or allowlist.get("schema_version")
            != "sentientos.historical_examples_record_allowlist:v1"
            or allowlist.get("cycle_root_id") != source_cycle.name
            or not isinstance(allowlist.get("basis"), str)
            or not allowlist["basis"]
            or not isinstance(allowlist.get("task_digest"), str)
            or re.fullmatch(r"sha256:[0-9a-f]{64}",
                allowlist["task_digest"]) is None
            or not isinstance(allowlist.get("source_receipt_digest"), str)
            or re.fullmatch(r"[0-9a-f]{64}",
                allowlist["source_receipt_digest"]) is None
            or allowlist.get("inference_performed") is not False
            or allowlist.get("learning_established") is not False
            or allowlist.get("authority") is not False
            or allowlist.get("allowlist_digest") != digest(allowlist_body)
            or not isinstance(record_ids, list)
            or not 1 <= len(record_ids) <= 16
            or any(not isinstance(record_id, str)
                or re.fullmatch(r"devrec-[0-9a-f]{24}", record_id) is None
                for record_id in record_ids)
            or len(set(record_ids)) != len(record_ids)
            or not isinstance(record_digests, Mapping)
            or set(record_digests) != set(record_ids)
            or any(not isinstance(record_digest, str)
                or re.fullmatch(r"sha256:[0-9a-f]{64}", record_digest) is None
                for record_digest in record_digests.values())):
        raise ValueError("retained_history_allowlist_invalid")

    history_store = DevelopmentalHistoryStore(
        source_cycle / "resident-cognition" / "history")
    record_root = history_store.records_root
    reachable: dict[str, dict[str, Any]] = {}
    pending = list(record_ids)
    while pending:
        record_id = pending.pop()
        if (not isinstance(record_id, str)
                or re.fullmatch(r"devrec-[0-9a-f]{24}", record_id) is None
                or record_id in reachable):
            if record_id in reachable:
                continue
            raise ValueError("retained_history_record_id_invalid")
        pinned_digest = record_digests.get(record_id)
        record = _load_record(history_store, record_id,
            pinned_digest if record_id in record_ids else None)
        reachable[record_id] = record
        pending.extend(reference for reference in _history_references(
            record.get("candidate")) if reference not in reachable
            and (record_root / (reference + ".json")).is_file())

    acquisitions: list[tuple[str, Mapping[str, Any]]] = []
    for record_id, record in reachable.items():
        for value in _walk(record.get("candidate")):
            if (value.get("objective_task_family") == _FAMILY
                    and isinstance(value.get("acquisition_examples"), list)):
                acquisitions.append((record_id, value))

    verified_admission_receipts = []
    record_items = list(reachable.items())
    for offset in range(0, len(record_items), MAX_RETRIEVAL_RECORDS):
        chunk = record_items[offset:offset + MAX_RETRIEVAL_RECORDS]
        admitted_records = history_store.load_verified_admitted_records(
            record_digests={record_id: record["record_digest"]
                for record_id, record in chunk})
        for record, receipt in admitted_records:
            stored = reachable.get(record.record_id)
            if stored != asdict(record):
                raise ValueError(
                    "retained_history_admitted_record_snapshot_changed")
            verified_admission_receipts.append({"record_id": record.record_id,
                "record_digest": record.record_digest,
                "receipt_id": receipt.receipt_id,
                "receipt_digest": receipt.receipt_digest})

    errors: dict[str, str] = {}
    verified_runs: set[str] = set()
    verified_task_digests: set[str] = set()
    verified_model_digests: set[str] = set()
    observations: dict[tuple[str, int], tuple[bool | None, int, int | None]] = {}
    observations_by_model: dict[str, dict[tuple[str, int],
        tuple[bool | None, int, int | None]]] = {}
    condition_opportunities_by_model: dict[str, dict[str, dict[
        tuple[str, int], tuple[bool | None, int, int | None]]]] = {}
    runs_by_model: dict[str, set[str]] = {}
    identities_by_model: dict[str, Mapping[str, Any]] = {}
    for record_id, acquisition in acquisitions:
        run_id = acquisition.get("run_id")
        try:
            if (not isinstance(run_id, str)
                    or re.fullmatch(r"devexp-run-[0-9a-f]{24}", run_id) is None):
                raise ValueError("retained_history_source_run_id_invalid")
            matches = list(cycle_index.glob(
                "*/resident-cognition/state/developmental_experiments/runs/"
                + run_id + ".json"))
            if len(matches) != 1:
                raise ValueError("retained_history_source_run_not_unique")
            run_file = matches[0]
            run_cycle = run_file.parents[4]
            if run_cycle.is_symlink() or cycle_index.resolve() not in run_cycle.resolve().parents:
                raise ValueError("retained_history_source_cycle_escape")

            def verify_invocation(observation: Mapping[str, Any]) -> Mapping[str, Any]:
                return verify_rootless_historical_invocation_receipt(
                    cycle_root=run_cycle,
                    receipt_id=observation["inference_receipt_id"],
                    receipt_digest=observation["inference_receipt_digest"],
                    expected_request_id=observation["request_id"],
                    expected_request_digest=observation["request_digest"],
                    expected_active_model_identity=observation[
                        "active_model_identity"],
                )

            store = DevelopmentalExperimentStore(
                run_cycle / "resident-cognition" / "state",
                invocation_verifier=verify_invocation)
            task_descriptor = acquisition.get("objective_task_descriptor")
            expected_task_digest = (task_descriptor.get("task_digest")
                if isinstance(task_descriptor, Mapping) else None)
            score_support = store.load_verified_task_family_score_support(
                run_id=run_id,
                expected_run_digest=acquisition.get("run_digest"),
                task_family_id=_FAMILY,
                expected_task_digest=expected_task_digest)
            identity = score_support["active_model_identity_projection"]
            wrappers = {item["condition_id"]: item
                for item in score_support["condition_scores"]}
            score = wrappers.get("history_present")
            if (not isinstance(score, Mapping)
                    or not isinstance(identity, Mapping) or not identity
                    or not isinstance(score_support.get(
                        "active_model_identity_digest"), str)):
                raise ValueError("retained_history_source_score_missing")
            verified_runs.add(run_id)
            verified_task_digests.add(str(score_support["task_digest"]))
            model_digest = score_support["active_model_identity_digest"]
            if set(wrappers) != set(_CONDITIONS):
                raise ValueError("retained_history_condition_scores_invalid")
            model_conditions = condition_opportunities_by_model.setdefault(
                model_digest, {condition: {} for condition in _CONDITIONS})
            planned_probes = score_support.get("probe_inputs")
            if not isinstance(planned_probes, list):
                raise ValueError("retained_history_condition_probe_plan_invalid")
            for condition_id in _CONDITIONS:
                condition_score = wrappers[condition_id]
                score_digest = condition_score.get("score_digest")
                probe_results = condition_score.get("examples")
                if (not isinstance(score_digest, str)
                        or not isinstance(probe_results, list)
                        or len(probe_results) != len(planned_probes)):
                    raise ValueError("retained_history_condition_score_projection_invalid")
                for planned_probe, probe_result in zip(planned_probes, probe_results):
                    if (not isinstance(probe_result, Mapping)
                            or type(planned_probe) is not int
                            or type(probe_result.get("probe_input")) is not int
                            or probe_result.get("probe_input") != planned_probe
                            or type(probe_result.get("evaluator_correct"))
                                not in {bool, type(None)}
                            or (probe_result.get("observed_answer") is not None
                                and type(probe_result.get("observed_answer")) is not int)):
                        raise ValueError("retained_history_condition_probe_invalid")
                    probe_input = probe_result["probe_input"]
                    key = (score_digest, probe_input)
                    projected = (probe_result["evaluator_correct"], probe_input,
                        probe_result.get("observed_answer"))
                    prior = model_conditions[condition_id].get(key)
                    if prior is not None and prior != projected:
                        raise ValueError("retained_history_condition_probe_conflict")
                    model_conditions[condition_id][key] = projected
            verified_model_digests.add(model_digest)
            runs_by_model.setdefault(model_digest, set()).add(run_id)
            identities_by_model[model_digest] = dict(identity)
            for row in acquisition["acquisition_examples"]:
                if (not isinstance(row, Mapping)
                        or row.get("source_condition") != "history_present"
                        or row.get("source_score_digest") != score.get("score_digest")
                        or type(row.get("probe_input")) is not int
                        or type(row.get("evaluator_correct")) not in {bool, type(None)}
                        or (row.get("observed_answer") is not None
                            and type(row.get("observed_answer")) is not int)):
                    raise ValueError("retained_history_source_example_binding_invalid")
                matches = [probe for probe in score.get("examples", [])
                    if isinstance(probe, Mapping)
                    and probe.get("probe_input") == row.get("probe_input")]
                if (len(matches) != 1
                        or matches[0].get("observed_answer")
                            != row.get("observed_answer")
                        or matches[0].get("evaluator_correct")
                            is not row.get("evaluator_correct")):
                    raise ValueError("retained_history_source_example_score_mismatch")
                key = (str(row["source_score_digest"]), row["probe_input"])
                projected = (row["evaluator_correct"], row["probe_input"],
                    row.get("observed_answer"))
                if key in observations and observations[key] != projected:
                    raise ValueError("retained_history_duplicate_example_conflict")
                observations[key] = projected
                model_observations = observations_by_model.setdefault(
                    model_digest, {})
                if (key in model_observations
                        and model_observations[key] != projected):
                    raise ValueError(
                        "retained_history_model_example_conflict")
                model_observations[key] = projected
        except Exception as exc:
            # Exception messages can include private paths or payload details;
            # the owner record ID and exception class are sufficient for this
            # answer-free aggregate audit report.
            errors[record_id] = type(exc).__name__

    pooled_support = _contrastive_positive_support(observations)
    if len(identities_by_model) > 1:
        pooled_support["positive_support_fit_status"] = (
            "not_projected_multiple_model_identity_groups")
    model_summaries = []
    for model_digest, model_observations in sorted(observations_by_model.items()):
        model_support = _contrastive_positive_support(model_observations)
        model_summaries.append({
            "model_identity_digest": model_digest,
            "source_run_count": len(runs_by_model.get(model_digest, set())),
            "unique_score_bound_example_count": len(model_observations),
            "verified_correct_example_count": sum(value[0] is True
                for value in model_observations.values()),
            "verified_incorrect_example_count": sum(value[0] is False
                for value in model_observations.values()),
            **model_support,
        })
    if (not acquisitions or not observations
            or len(verified_runs) != len({item.get("run_id")
                for _, item in acquisitions}) or errors):
        status = "source_lineage_incomplete"
    else:
        status = "source_lineage_verified"

    condition_opportunity_summaries = []
    if status != "source_lineage_verified":
        condition_opportunities_by_model = {}
    for model_digest, by_condition in sorted(condition_opportunities_by_model.items()):
        condition_summaries = {
            condition: {
                "verified_source_run_count": len(runs_by_model.get(model_digest, set())),
                "unique_score_bound_example_count": len(rows),
                "verified_correct_example_count": sum(
                    row[0] is True for row in rows.values()),
                "verified_incorrect_example_count": sum(
                    row[0] is False for row in rows.values()),
                "verified_unknown_outcome_count": sum(
                    row[0] is None for row in rows.values()),
                **_contrastive_positive_support(rows),
            }
            for condition, rows in by_condition.items()
        }
        all_condition_rows: dict[tuple[str, int],
            tuple[bool | None, int, int | None]] = {}
        for rows in by_condition.values():
            for key, row in rows.items():
                prior = all_condition_rows.get(key)
                if prior is not None and prior != row:
                    raise ValueError("retained_history_condition_union_conflict")
                all_condition_rows[key] = row
        condition_opportunity_summaries.append({
            "model_identity_digest": model_digest,
            "verified_source_run_count": len(runs_by_model.get(model_digest, set())),
            "per_condition": condition_summaries,
            "all_conditions_union": {
                "verified_source_run_count": len(runs_by_model.get(model_digest, set())),
                "unique_score_bound_example_count": len(all_condition_rows),
                "verified_correct_example_count": sum(
                    row[0] is True for row in all_condition_rows.values()),
                "verified_incorrect_example_count": sum(
                    row[0] is False for row in all_condition_rows.values()),
                "verified_unknown_outcome_count": sum(
                    row[0] is None for row in all_condition_rows.values()),
                **_contrastive_positive_support(all_condition_rows),
            },
            "interpretation":
                "verified_source_opportunity_only_not_added_to_resident_memory",
        })
    target_comparison: dict[str, Any] | None = None
    if target_run_receipt is not None:
        target_run = _read(target_run_receipt)
        target_body = {key: value for key, value in target_run.items()
            if key != "run_digest"}
        from sentientos.local_runtime_provisioning import semantic_digest
        target_identity = target_run.get("model_identity")
        target_arms = ("no_history", "raw_experience", "reflexion",
            "reflexion_check_allow_abstain", "reflexion_answer_check",
            "reflexion_formula_check_allow_abstain", "expel_insight", "autoguide",
            "plugmem_typed", "reasoningbank")
        target_calls = target_run.get("calls")
        call_fields = {"sequence", "arm", "prompt_digest", "request_id",
            "request_digest", "receipt_id", "receipt_digest", "receipt_status",
            "output_digest", "output_truncated", "fallback_occurred", "latency_ms"}
        digest_fields = ("run_preregistration_digest", "freeze_digest",
            "target_request_digest", "target_task_digest", "source_packet_digest",
            "induction_run_digest")
        valid_sha256 = lambda value: (isinstance(value, str)
            and re.fullmatch(r"(?:sha256:)?[0-9a-f]{64}", value) is not None)
        call_ids = ([call.get("request_id") for call in target_calls
            if isinstance(call, Mapping)] if isinstance(target_calls, list) else [])
        receipt_ids = ([call.get("receipt_id") for call in target_calls
            if isinstance(call, Mapping)] if isinstance(target_calls, list) else [])
        if (not isinstance(target_identity, Mapping)
                or not target_identity
                or not valid_sha256(target_identity.get("configuration_digest"))
                or not isinstance(target_identity.get("model_content_sha256"), str)
                or not valid_sha256(target_identity.get("model_content_sha256"))
                or not isinstance(target_identity.get("semantic_artifact_identity"), str)
                or not target_identity.get("semantic_artifact_identity")
                or not isinstance(target_identity.get("engine"), str)
                or not target_identity.get("engine")
                or target_run.get("schema_version")
                    != "sentientos.experience_induction_target_run_receipt:v4"
                or target_run.get("status") != "all_ten_target_calls_completed"
                or target_run.get("run_digest") != semantic_digest(target_body)
                or any(not valid_sha256(target_run.get(field))
                    for field in digest_fields)
                or not isinstance(target_run.get("run_id"), str)
                or not target_run.get("run_id")
                or set(target_run) != {"schema_version", "status", "run_id",
                    "run_preregistration_digest", "freeze_digest",
                    "target_request_digest", "target_task_digest",
                    "source_packet_digest", "induction_run_digest",
                    "model_identity", "planned_call_count", "arms", "calls",
                    "answer_key_read", "scoring_performed", "candidate_authority",
                    "resident_integration", "run_directory", "run_digest"}
                or target_run.get("answer_key_read") is not False
                or target_run.get("scoring_performed") is not False
                or target_run.get("candidate_authority") is not False
                or target_run.get("resident_integration") is not False
                or type(target_run.get("planned_call_count")) is not int
                or target_run["planned_call_count"] != len(target_arms)
                or target_run.get("arms") != list(target_arms)
                or not isinstance(target_calls, list)
                or len(target_calls) != len(target_arms)
                or any(not isinstance(call, Mapping)
                    or set(call) != call_fields
                    or call.get("sequence") != index
                    or call.get("arm") != arm
                    or call.get("receipt_status") != "admitted_completed"
                    or call.get("output_truncated") is not False
                    or call.get("fallback_occurred") is not False
                    or any(not valid_sha256(call.get(field))
                        for field in ("prompt_digest", "request_digest",
                            "receipt_digest", "output_digest"))
                    or not isinstance(call.get("request_id"), str)
                    or not call.get("request_id")
                    or not isinstance(call.get("receipt_id"), str)
                    or not call.get("receipt_id")
                    or type(call.get("latency_ms")) is not int
                    or call.get("latency_ms") < 0
                    for index, (arm, call) in enumerate(
                        zip(target_arms, target_calls), start=1))
                or len(set(call_ids)) != len(target_arms)
                or len(set(receipt_ids)) != len(target_arms)):
            raise ValueError("retained_history_target_run_receipt_invalid")
        artifact_fields = ("model_content_sha256",
            "semantic_artifact_identity", "engine")
        target_comparison = {
            "target_run_digest": target_run["run_digest"],
            "target_task_digest": target_run.get("target_task_digest"),
            "target_identity_digest": digest(dict(target_identity)),
            "target_receipt_identity_matches_source_group": digest(
                dict(target_identity)) in verified_model_digests,
            "source_identity_group_count": len(identities_by_model),
            "target_receipt_artifact_identity_matches_all_source_groups": bool(
                identities_by_model) and all(
                    all(identity.get(field) == target_identity.get(field)
                        for field in artifact_fields)
                    for identity in identities_by_model.values()),
            "target_receipt_configuration_match_count": sum(
                identity.get("configuration_digest")
                    == target_identity.get("configuration_digest")
                for identity in identities_by_model.values()),
            "configuration_transfer_required_by_receipt_metadata": bool(identities_by_model)
                and all(identity.get("configuration_digest")
                    != target_identity.get("configuration_digest")
                    for identity in identities_by_model.values()),
            "target_run_receipt_verification_posture": (
                "self_digest_and_exact_call_metadata_validated_invocation_receipts_not_reverified"),
            "answer_material_retained": False,
            "candidate_authority": False,
            "resident_integration": False,
        }
    report_body = {
        "schema_version": _REPORT_SCHEMA,
        "status": status,
        "audit_implementation_digest": _implementation_digest(),
        "source_cycle_id": source_cycle.name,
        "allowlist_digest": allowlist["allowlist_digest"],
        "allowlisted_record_count": len(record_ids),
        "reachable_record_count": len(reachable),
        "reachable_record_digests_verified": True,
        "record_admission_receipts_verified": len(verified_admission_receipts),
        "record_admission_receipt_set_digest": digest(
            sorted(verified_admission_receipts,
                key=lambda row: row["record_id"])),
        "task_family_id": _FAMILY,
        "acquisition_record_count": len(acquisitions),
        "distinct_source_run_count": len({item.get("run_id")
            for _, item in acquisitions}),
        "verified_source_run_count": len(verified_runs),
        "source_run_failure_count": len(errors),
        "source_run_failures": errors,
        "distinct_source_task_count": len(verified_task_digests),
        "distinct_source_model_identity_count": len(verified_model_digests),
        "source_model_identity_summaries": model_summaries,
        "all_condition_support_opportunity_status": (
            "verified_source_lineage"
            if status == "source_lineage_verified"
            else "withheld_incomplete_source_lineage"),
        "all_condition_support_opportunity_summaries":
            condition_opportunity_summaries,
        "target_identity_comparison": target_comparison,
        "unique_score_bound_example_count": len(observations),
        "verified_correct_example_count": sum(value[0] is True
            for value in observations.values()),
        "verified_incorrect_example_count": sum(value[0] is False
            for value in observations.values()),
        "verified_unknown_outcome_count": sum(value[0] is None
            for value in observations.values()),
        **pooled_support,
        "candidate_relation_retained": False,
        "answer_material_retained": False,
        "inference_performed": False,
        "authority": False,
        "learning_established": False,
    }
    return {**report_body, "report_digest": digest(report_body)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-cycle", type=Path, required=True)
    parser.add_argument("--cycle-index", type=Path, required=True)
    parser.add_argument("--allowlist", type=Path, required=True)
    parser.add_argument("--target-run-receipt", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if os.name == "nt":
        parser.error("retained-history lineage audit requires POSIX owner-only custody")
    _private_directory(args.output.parent)
    report = audit(source_cycle=args.source_cycle,
        cycle_index=args.cycle_index, allowlist_path=args.allowlist,
        target_run_receipt=args.target_run_receipt)
    if args.output.exists() or args.output.is_symlink():
        raise ValueError("retained_history_report_already_exists")
    descriptor = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write((json.dumps(report, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8"))
        stream.flush()
        os.fsync(stream.fileno())
    if args.output.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        args.output.unlink(missing_ok=True)
        raise ValueError("retained_history_report_not_private")
    print(json.dumps({"status": report["status"],
        "report_digest": report["report_digest"],
        "verified_source_run_count": report["verified_source_run_count"],
        "unique_score_bound_example_count": report[
            "unique_score_bound_example_count"],
        "output_path": str(args.output),
        "answer_material_retained": False}, sort_keys=True))


if __name__ == "__main__":
    main()
