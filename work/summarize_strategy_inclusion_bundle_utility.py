"""Summarize independently scored strategy exposure at bundle level.

This read-only CPU analysis accepts private protocol, task-plan, and
independent-score artifacts. It verifies their digest bindings, requires exact
owner-score agreement, checks disjoint task probes, and reports only aggregate
outcome classes. Co-exposed records remain a single evidence bundle; the
summary grants no memory refinement or retention authority.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
from typing import Any, Mapping


SCHEMA = "sentientos.strategy_inclusion_bundle_utility_summary:v1"
ARMS = ("strategy_included", "strategy_omitted")
SCORE_SCHEMA = "sentientos.strategy_inclusion_intervention_independent_score:v4"
PROTOCOL_SCHEMA = "sentientos.strategy_inclusion_intervention_protocol:v6"
_ROOT = Path(__file__).resolve().parents[1]
_SCORER = _ROOT / "tools" / "score_strategy_inclusion_pair_independent.py"


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=True, allow_nan=False).encode("ascii")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _read_private(path: Path, *, root: Path) -> tuple[dict[str, Any], bytes]:
    if path.is_symlink():
        raise ValueError("strategy_bundle_input_symlink_invalid")
    resolved = path.resolve(strict=True)
    if (not path.is_absolute() or path != resolved
            or root not in resolved.parents
            or not resolved.is_file()
            or resolved.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)
            or resolved.stat().st_size > 16_000_000):
        raise ValueError("strategy_bundle_input_custody_invalid")
    parent = resolved.parent
    while True:
        if parent.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
            raise ValueError("strategy_bundle_input_directory_not_private")
        if parent == root:
            break
        if root not in parent.parents:
            raise ValueError("strategy_bundle_input_outside_private_root")
        parent = parent.parent

    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("strategy_bundle_duplicate_json_key")
            result[key] = value
        return result

    raw = resolved.read_bytes()
    try:
        value = json.loads(raw.decode("utf-8"),
            object_pairs_hook=unique_object,
            parse_constant=lambda item: (_ for _ in ()).throw(
                ValueError("strategy_bundle_nonfinite_json_number")))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("strategy_bundle_input_json_invalid") from exc
    if not isinstance(value, dict):
        raise ValueError("strategy_bundle_input_object_required")
    return value, raw


def _task_plan_probe_values(plan: Mapping[str, Any], *, protocol: Mapping[str, Any]
        ) -> list[int]:
    if (plan.get("schema_version") not in {
            "sentientos.historical_examples_private_task_plan:v1",
            "sentientos.historical_examples_private_task_plan:v2",
            "sentientos.historical_examples_private_task_plan:v3"}
            or plan.get("authority") is not False
            or plan.get("task_digest") != protocol.get("task_digest")):
        raise ValueError("strategy_bundle_task_plan_binding_invalid")
    body = dict(plan)
    journal_digest = body.pop("journal_record_digest", None)
    if not isinstance(journal_digest, str) or _digest(body) != journal_digest:
        raise ValueError("strategy_bundle_task_journal_digest_invalid")
    plan_digest = body.pop("task_plan_digest", None)
    if (not isinstance(plan_digest, str) or _digest(body) != plan_digest
            or plan_digest != protocol.get("private_task_plan_digest")):
        raise ValueError("strategy_bundle_task_plan_digest_invalid")
    task = plan.get("task_specification")
    probes = task.get("probe_inputs") if isinstance(task, Mapping) else None
    if probes is None and isinstance(task, Mapping):
        single = task.get("probe_input")
        probes = [single] if type(single) is int else None
    if (not isinstance(probes, list) or not probes
            or any(type(value) is not int for value in probes)
            or len(probes) != len(set(probes))):
        raise ValueError("strategy_bundle_task_probe_inputs_invalid")
    return list(probes)


def _verify_entry(*, pair_id: str, protocol_path: Path,
        task_plan_path: Path, score_path: Path, root: Path,
        scorer_source_sha256: str) -> dict[str, Any]:
    protocol, protocol_raw = _read_private(protocol_path, root=root)
    task_plan, task_raw = _read_private(task_plan_path, root=root)
    score, score_raw = _read_private(score_path, root=root)
    protocol_body = dict(protocol)
    protocol_digest = protocol_body.pop("protocol_digest", None)
    if (protocol.get("schema_version") != PROTOCOL_SCHEMA
            or protocol_digest != _digest(protocol_body)
            or protocol.get("exact_pair_verified") is not True
            or protocol.get("owner_prompt_pair_composition_verified") is not True
            or protocol.get("inference_performed") is not False
            or protocol.get("learning_established") is not False
            or protocol.get("authority") is not False
            or protocol.get("conditions") not in (list(ARMS), list(reversed(ARMS)))
            or protocol.get("intervention")
                != "remove_only_top_level_accumulated_candidate_strategy"
            or protocol.get("changed_context_fields")
                != ["task_family_accumulated_candidate_strategy"]):
        raise ValueError("strategy_bundle_protocol_invalid")
    if (score.get("schema_version") != SCORE_SCHEMA
            or score.get("protocol_digest") != protocol_digest
            or score.get("private_task_plan_digest")
                != protocol.get("private_task_plan_digest")
            or score.get("owner_score_exact_match") is not True
            or score.get("learning_established") is not False
            or score.get("authority") is not False
            or score.get("scorer_source_sha256") != scorer_source_sha256):
        raise ValueError("strategy_bundle_independent_score_invalid")
    score_body = dict(score)
    score_digest = score_body.pop("independent_score_digest", None)
    if score_digest != _digest(score_body):
        raise ValueError("strategy_bundle_independent_score_digest_invalid")
    artifact_hashes = score.get("input_artifact_sha256")
    if (not isinstance(artifact_hashes, Mapping)
            or artifact_hashes.get("protocol") != _sha256(protocol_raw)
            or artifact_hashes.get("task_plan") != _sha256(task_raw)):
        raise ValueError("strategy_bundle_score_input_binding_invalid")

    probes = _task_plan_probe_values(task_plan, protocol=protocol)
    probe_bindings = protocol.get("probe_binding_digests")
    if not isinstance(probe_bindings, list) or len(probe_bindings) != len(probes):
        raise ValueError("strategy_bundle_probe_roster_invalid")
    expected_bindings = [_digest({
        "schema_version": "sentientos.objective_probe_binding:v1",
        "task_digest": protocol["task_digest"],
        "probe_index": index, "probe_input": probe,
    }) for index, probe in enumerate(probes)]
    if probe_bindings != expected_bindings:
        raise ValueError("strategy_bundle_probe_binding_invalid")

    outcomes = score.get("outcome_summary")
    paired = score.get("paired_probe_outcomes")
    if (not isinstance(outcomes, Mapping) or set(outcomes) != set(ARMS)
            or not isinstance(paired, list) or len(paired) != len(probes)):
        raise ValueError("strategy_bundle_score_outcomes_invalid")
    arm_counts: dict[str, dict[str, int]] = {}
    arm_outcomes: dict[str, list[dict[str, str]]] = {}
    for arm in ARMS:
        row = outcomes[arm]
        probe_rows = row.get("probe_outcomes") if isinstance(row, Mapping) else None
        if (not isinstance(probe_rows, list) or len(probe_rows) != len(probes)
                or any(not isinstance(item, Mapping)
                    or item.get("outcome") not in {"correct", "incorrect", "abstained"}
                    or item.get("probe_binding_digest") != probe_bindings[index]
                    for index, item in enumerate(probe_rows))):
            raise ValueError("strategy_bundle_arm_outcomes_invalid")
        counted = {label: sum(item["outcome"] == label for item in probe_rows)
            for label in ("correct", "incorrect", "abstained")}
        if (row.get("correct") != counted["correct"]
                or row.get("answered") != counted["correct"] + counted["incorrect"]
                or row.get("abstained") != counted["abstained"]):
            raise ValueError("strategy_bundle_arm_count_mismatch")
        arm_counts[arm] = counted
        arm_outcomes[arm] = [{
            "probe_binding_digest": item["probe_binding_digest"],
            "outcome": item["outcome"],
        } for item in probe_rows]

    transition_counts: dict[str, int] = {}
    relation_rows = score.get("paired_answer_relations")
    relation_counts: dict[str, int] = {
        "both_abstained": 0, "included_abstained": 0,
        "omitted_abstained": 0, "same_answer": 0,
        "different_answers": 0,
    }
    if (not isinstance(relation_rows, list) or len(relation_rows) != len(probes)):
        raise ValueError("strategy_bundle_paired_relations_invalid")
    for index, row in enumerate(paired):
        if (not isinstance(row, Mapping)
                or row.get("probe_binding_digest") != probe_bindings[index]
                or row.get("strategy_included") != arm_outcomes[
                    "strategy_included"][index]["outcome"]
                or row.get("strategy_omitted") != arm_outcomes[
                    "strategy_omitted"][index]["outcome"]):
            raise ValueError("strategy_bundle_paired_outcomes_invalid")
        key = row["strategy_included"] + "__" + row["strategy_omitted"]
        transition_counts[key] = transition_counts.get(key, 0) + 1
    for index, row in enumerate(relation_rows):
        if (not isinstance(row, Mapping)
                or row.get("probe_binding_digest") != probe_bindings[index]
                or row.get("answer_relation") not in {
                    "both_abstained", "included_abstained", "omitted_abstained",
                    "same_answer", "different_answers"}):
            raise ValueError("strategy_bundle_answer_relation_invalid")
        relation = row["answer_relation"]
        relation_counts[relation] = relation_counts.get(relation, 0) + 1
    if relation_counts != score.get("paired_answer_relation_counts"):
        raise ValueError("strategy_bundle_answer_relation_count_mismatch")
    confidence_counts = score.get("confidence_scored_counts")
    copy_counts = score.get("wrong_input_copy_answer_counts_by_arm")
    if (not isinstance(confidence_counts, Mapping)
            or set(confidence_counts) != set(ARMS)
            or not isinstance(copy_counts, Mapping)
            or set(copy_counts) != set(ARMS)
            or any(type(confidence_counts[arm]) is not int
                or not 0 <= confidence_counts[arm]
                    <= arm_counts[arm]["correct"] + arm_counts[arm]["incorrect"]
                or type(copy_counts[arm]) is not int
                or not 0 <= copy_counts[arm] <= arm_counts[arm]["incorrect"]
                for arm in ARMS)):
        raise ValueError("strategy_bundle_confidence_or_copy_counts_invalid")

    return {
        "pair_id": pair_id,
        "protocol_digest": protocol_digest,
        "independent_score_digest": score_digest,
        "task_digest": protocol["task_digest"],
        "task_family_id": protocol["task_family_id"],
        "target_model_identity_digest": protocol["target_model_identity_digest"],
        "history_set_digest": protocol["history_set_digest"],
        "strategy_digest": protocol["strategy_digest"],
        "history_record_digests": protocol["history_record_digests"],
        "probe_values_private": probes,
        "probe_count": len(probes),
        "outcomes_by_arm": arm_counts,
        "paired_outcome_transitions": transition_counts,
        "paired_answer_relations": relation_counts,
        "confidence_scored_counts": score.get("confidence_scored_counts"),
        "wrong_input_copy_answer_counts_by_arm": score.get(
            "wrong_input_copy_answer_counts_by_arm"),
        "protocol_raw_sha256": _sha256(protocol_raw),
        "task_plan_raw_sha256": _sha256(task_raw),
        "score_raw_sha256": _sha256(score_raw),
    }


def summarize(*, manifest_path: Path, output_path: Path) -> dict[str, Any]:
    if manifest_path.is_symlink() or output_path.is_symlink():
        raise ValueError("strategy_bundle_manifest_or_output_symlink_invalid")
    root = manifest_path.resolve(strict=True).parent.parent
    if root.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise ValueError("strategy_bundle_private_root_invalid")
    manifest, manifest_raw = _read_private(manifest_path, root=root)
    output_parent = output_path.parent.resolve(strict=True)
    if (output_path.parent.is_symlink()
            or output_parent.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)
            or root not in output_parent.parents):
        raise ValueError("strategy_bundle_output_directory_not_private")
    manifest_body = dict(manifest)
    manifest_digest = manifest_body.pop("manifest_digest", None)
    entries = manifest.get("entries")
    if (set(manifest) != {"schema_version", "entries",
                "answer_material_included", "manifest_digest"}
            or manifest.get("schema_version")
            != "sentientos.strategy_inclusion_bundle_utility_manifest:v1"
            or manifest_digest != _digest(manifest_body)
            or manifest.get("answer_material_included") is not False
            or not isinstance(entries, list) or len(entries) < 2
            or len(entries) > 32):
        raise ValueError("strategy_bundle_manifest_invalid")
    scorer_source_sha256 = _sha256(_SCORER.read_bytes())
    rows = []
    seen_ids: set[str] = set()
    for entry in entries:
        if (not isinstance(entry, Mapping)
                or set(entry) != {"pair_id", "protocol_path", "task_plan_path",
                    "score_path"}
                or not isinstance(entry.get("pair_id"), str)
                or not entry["pair_id"] or entry["pair_id"] in seen_ids
                or any(not isinstance(entry.get(key), str)
                    for key in ("protocol_path", "task_plan_path", "score_path"))):
            raise ValueError("strategy_bundle_manifest_entry_invalid")
        seen_ids.add(entry["pair_id"])
        rows.append(_verify_entry(pair_id=entry["pair_id"],
            protocol_path=Path(entry["protocol_path"]),
            task_plan_path=Path(entry["task_plan_path"]),
            score_path=Path(entry["score_path"]), root=root,
            scorer_source_sha256=scorer_source_sha256))

    identities = {
        field: {row[field] for row in rows}
        for field in ("task_family_id", "target_model_identity_digest",
            "history_set_digest", "strategy_digest")}
    if any(len(values) != 1 for values in identities.values()):
        raise ValueError("strategy_bundle_series_scope_mismatch")
    if len({row["task_digest"] for row in rows}) != len(rows):
        raise ValueError("strategy_bundle_task_digest_reused")
    all_probe_values = [value for row in rows for value in row[
        "probe_values_private"]]
    if len(set(all_probe_values)) != len(all_probe_values):
        raise ValueError("strategy_bundle_task_probes_overlap")

    aggregate = {arm: {label: sum(row["outcomes_by_arm"][arm][label]
        for row in rows) for label in ("correct", "incorrect", "abstained")}
        for arm in ARMS}
    aggregate_confidence = {arm: sum(
        row["confidence_scored_counts"].get(arm, 0) for row in rows)
        for arm in ARMS}
    aggregate_copy_errors = {arm: sum(
        row["wrong_input_copy_answer_counts_by_arm"].get(arm, 0)
        for row in rows) for arm in ARMS}
    transitions: dict[str, int] = {}
    answer_relations: dict[str, int] = {}
    for row in rows:
        for key, count in row["paired_outcome_transitions"].items():
            transitions[key] = transitions.get(key, 0) + count
        for key, count in row["paired_answer_relations"].items():
            answer_relations[key] = answer_relations.get(key, 0) + count

    bundle_body = {
        "task_family_id": next(iter(identities["task_family_id"])),
        "history_set_digest": next(iter(identities["history_set_digest"])),
        "history_record_digests": sorted(rows[0]["history_record_digests"]),
        "strategy_digest": next(iter(identities["strategy_digest"])),
    }
    if any(sorted(row["history_record_digests"])
            != bundle_body["history_record_digests"] for row in rows):
        raise ValueError("strategy_bundle_record_set_mismatch")
    summary_body = {
        "schema_version": SCHEMA,
        "status": "independently_scored_strategy_bundle_series_summarized",
        "manifest_digest": manifest_digest,
        "manifest_raw_sha256": _sha256(manifest_raw),
        "independent_scorer_source_sha256": scorer_source_sha256,
        "task_family_id": bundle_body["task_family_id"],
        "target_model_identity_digest": next(iter(identities[
            "target_model_identity_digest"])),
        "exposure_bundle_digest": _digest(bundle_body),
        "exposure_scope": (
            "registered_task_family_exact_model_identity_exact_history_set"),
        "pair_count": len(rows),
        "distinct_task_count": len({row["task_digest"] for row in rows}),
        "total_probe_count": sum(row["probe_count"] for row in rows),
        "history_record_count_in_bundle": len(
            bundle_body["history_record_digests"]),
        "history_record_digests_included_in_bundle_digest": True,
        "strategy_digest": bundle_body["strategy_digest"],
        "history_set_digest": bundle_body["history_set_digest"],
        "outcomes_by_arm": aggregate,
        "answered_count_by_arm": {arm: aggregate[arm]["correct"]
            + aggregate[arm]["incorrect"] for arm in ARMS},
        "confidence_scored_count_by_arm": aggregate_confidence,
        "wrong_input_copy_answer_count_by_arm": aggregate_copy_errors,
        "paired_outcome_transition_counts": transitions,
        "paired_answer_relation_counts": answer_relations,
        "pairs": [{key: row[key] for key in (
            "pair_id", "protocol_digest", "independent_score_digest",
            "task_digest", "probe_count", "outcomes_by_arm",
            "paired_outcome_transitions", "paired_answer_relations",
            "confidence_scored_counts",
            "wrong_input_copy_answer_counts_by_arm")}
            for row in rows],
        "interpretation": {
            "evidence_level": "co_exposed_strategy_and_history_bundle",
            "individual_record_utility_identified": False,
            "memory_utility_established": False,
            "retention_or_refinement_authority": False,
            "learning_established": False,
            "causal_effect_generalized": False,
            "answer_values_included": False,
            "answer_vectors_included": False,
            "target_inputs_included": False,
            "private_task_plans_opened_for_probe_disjointness": True,
            "model_inference_performed_by_summary": False,
            "authority": False,
        },
    }
    report = {**summary_body, "summary_digest": _digest(summary_body)}
    if output_path.exists() or output_path.is_symlink():
        raise ValueError("strategy_bundle_output_must_be_new")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(output_path, flags, stat.S_IRUSR | stat.S_IWUSR)
    with os.fdopen(fd, "wb") as stream:
        stream.write((json.dumps(report, sort_keys=True, separators=(",", ":"),
            ensure_ascii=True, allow_nan=False) + "\n").encode("ascii"))
        stream.flush()
        os.fsync(stream.fileno())
    directory_fd = os.open(output_parent, os.O_RDONLY
        | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)
    return {"status": report["status"], "summary_digest": report[
        "summary_digest"], "pair_count": report["pair_count"],
        "total_probe_count": report["total_probe_count"],
        "outcomes_by_arm": aggregate,
        "memory_utility_established": False,
        "authority": False, "output_path": str(output_path)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = summarize(manifest_path=args.manifest,
            output_path=args.output)
    except (OSError, TypeError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
