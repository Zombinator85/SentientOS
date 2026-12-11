"""Build a read-only, record-level summary from scored retrieval evidence.

This is a developmental analysis helper. Its output describes selection and
review-label associations within one evaluated cohort. It does not infer
causality, memory value, or authority to alter retained history.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from sentientos.local_model_authority import digest_payload
from sentientos.semantic_history_retrieval_evaluation import (
    _complete_record_labels,
    _validate_corpus_manifest,
    score_retrieval_comparison_cohort,
)


SCHEMA_VERSION = "sentientos.retrieval_record_evidence_summary:v2"
_STRATA = ("paraphrased_experience", "lexical_distractor",
    "no_applicable_history")
_CONDITIONS = ("lexical", "semantic")
_LABELS = ("relevant", "inapplicable", "neither")
_MAX_SELECTED_RECORDS = 20_000


def _verify_digest_envelope(value: Mapping[str, Any], *, field: str,
        error: str, excluded_fields: tuple[str, ...] = (),
        sha256_prefix: bool = False) -> str:
    supplied = value.get(field)
    excluded = {field, *excluded_fields}
    semantic = {key: item for key, item in value.items() if key not in excluded}
    expected_digest = digest_payload(semantic)
    if sha256_prefix:
        expected_digest = "sha256:" + expected_digest
    if (not isinstance(supplied, str)
            or re.fullmatch((r"sha256:[0-9a-f]{64}" if sha256_prefix
                else r"[0-9a-f]{64}"), supplied) is None
            or expected_digest != supplied):
        raise ValueError(error)
    return supplied


def summarize_retrieval_record_evidence(*, store: Any, cohort_id: str,
        annotations: Mapping[str, Any]) -> dict[str, Any]:
    """Summarize selection rates by independently reviewed record label.

    The saved cohort is reopened and the authoritative retrieval scorer is run
    against the supplied blinded annotations before any aggregation. The
    store is read-only on this path; this helper does not persist a result.

    Per-record detail is limited to records selected by at least one retrieval
    condition, and their IDs are replaced with digests. Separate aggregates
    count selected and unselected record-query pairs across the full frozen
    corpus, by reviewer label, context stratum, and retrieval condition. No
    pooled score or inferential statistic is supplied.
    """
    if (store is None or not isinstance(cohort_id, str)
            or not isinstance(annotations, Mapping)):
        raise ValueError("retrieval_record_evidence_input_invalid")
    cohort = store.load_retrieval_comparison_cohort(cohort_id)
    evaluation = score_retrieval_comparison_cohort(store,
        cohort_id=cohort_id, annotations=annotations)
    if not isinstance(cohort, Mapping):
        raise ValueError("retrieval_record_evidence_input_invalid")
    cohort_digest = _verify_digest_envelope(cohort, field="cohort_digest",
        error="retrieval_record_evidence_cohort_digest_invalid",
        excluded_fields=("cohort_id",), sha256_prefix=True)
    annotation_digest = _verify_digest_envelope(annotations,
        field="annotation_digest",
        error="retrieval_record_evidence_annotation_digest_invalid")
    evaluation_digest = _verify_digest_envelope(evaluation,
        field="evaluation_digest",
        error="retrieval_record_evidence_evaluation_digest_invalid")
    if (cohort.get("authority") is not False
            or cohort.get("generative_model_invoked") is not False
            or evaluation.get("authority") is not False
            or evaluation.get("learning_established") is not False
            or evaluation.get("effect_established") is not False
            or evaluation.get("label_posture") !=
                "external_dual_blinded_review_and_consensus_asserted"):
        raise ValueError("retrieval_record_evidence_posture_invalid")
    manifest_digest, manifest_records = _validate_corpus_manifest(
        cohort.get("corpus_manifest"),
        history_state_digest=cohort.get("history_state_digest"))
    question_digests = cohort.get("question_digests")
    strata = cohort.get("strata")
    outcomes = evaluation.get("per_query_outcomes")
    annotation_rows = annotations.get("annotations")
    if (not isinstance(question_digests, list)
            or not question_digests
            or len(question_digests) < 60
            or len(question_digests) > 255
            or not isinstance(strata, list)
            or len(strata) != len(question_digests)
            or any(item not in _STRATA for item in strata)
            or any(strata.count(stratum) != len(question_digests) // 3
                for stratum in _STRATA)
            or not isinstance(outcomes, list)
            or len(outcomes) != len(question_digests)
            or not isinstance(annotation_rows, list)
            or len(annotation_rows) != len(question_digests)
            or cohort.get("question_count") != len(question_digests)
            or cohort.get("corpus_manifest_digest") != manifest_digest
            or evaluation.get("schema_version") !=
                "sentientos.developmental_history_retrieval_evaluation:v12"
            or evaluation.get("cohort_id") != cohort.get("cohort_id")
            or evaluation.get("cohort_digest") != cohort_digest
            or evaluation.get("history_state_digest") !=
                cohort.get("history_state_digest")
            or evaluation.get("corpus_manifest_digest") != manifest_digest
            or evaluation.get("annotation_digest") != annotation_digest
            or evaluation.get("evaluation_protocol") !=
                cohort.get("evaluation_protocol")
            or annotations.get("cohort_id") != cohort.get("cohort_id")
            or annotations.get("cohort_digest") != cohort_digest
            or annotations.get("history_state_digest") !=
                cohort.get("history_state_digest")
            or annotations.get("corpus_manifest_digest") != manifest_digest
            or annotations.get("adjudication_packet_digest") !=
                evaluation.get("adjudication_packet_digest")
            or annotations.get("blinded_adjudication") is not True):
        raise ValueError("retrieval_record_evidence_binding_invalid")
    reviewer_digests = annotations.get("independent_reviewer_digests")
    agreement = annotations.get("independent_review_agreement")
    gate = evaluation.get("gate")
    if not isinstance(reviewer_digests, list):
        raise ValueError("retrieval_record_evidence_reviewers_invalid")
    if (len(reviewer_digests) != 2
            or any(not isinstance(item, str)
                or re.fullmatch(r"[0-9a-f]{64}", item) is None
                for item in reviewer_digests)
            or reviewer_digests != sorted(set(reviewer_digests))
            or not isinstance(agreement, Mapping)
            or evaluation.get("independent_review_agreement") != agreement
            or agreement.get("consensus_after_blind_review") is not True
            or evaluation.get("consensus_resolution") !=
                annotations.get("consensus_resolution")
            or not isinstance(gate, Mapping)):
        raise ValueError("retrieval_record_evidence_reviewers_invalid")

    selected_by_query: list[dict[str, set[str]]] = []
    selected_ids: set[str] = set()
    for index, (outcome, annotation) in enumerate(zip(outcomes, annotation_rows)):
        if (not isinstance(outcome, Mapping)
                or not isinstance(annotation, Mapping)
                or outcome.get("question_digest") != question_digests[index]
                or outcome.get("stratum") != strata[index]
                or annotation.get("question_digest") != question_digests[index]
                or annotation.get("reviewed_corpus_manifest_digest") !=
                    manifest_digest):
            raise ValueError("retrieval_record_evidence_query_binding_invalid")
        label_rows = annotation.get("record_labels")
        if not isinstance(label_rows, list):
            raise ValueError("retrieval_record_evidence_labels_invalid")
        selected: dict[str, set[str]] = {}
        for condition in _CONDITIONS:
            field = f"selected_record_ids_{condition}"
            raw_ids = outcome.get(field)
            if (not isinstance(raw_ids, list)
                    or any(not isinstance(record_id, str)
                        or record_id not in manifest_records for record_id in raw_ids)
                    or len(raw_ids) != len(set(raw_ids))):
                raise ValueError("retrieval_record_evidence_selection_invalid")
            selected[condition] = set(raw_ids)
            selected_count = outcome.get(f"selected_record_count_{condition}")
            if (type(selected_count) is not int
                    or selected_count != len(raw_ids)):
                raise ValueError(
                    "retrieval_record_evidence_selection_count_mismatch")
            selected_ids.update(raw_ids)
        selected_by_query.append(selected)
        if len(selected_ids) > _MAX_SELECTED_RECORDS:
            raise ValueError("retrieval_record_evidence_selected_record_limit")

    record_counts: dict[str, dict[str, Any]] = {}
    for record_id in sorted(selected_ids):
        record_digest = manifest_records[record_id]
        record_counts[record_id] = {
            "record_reference_digest": digest_payload({
                "record_id": record_id, "record_digest": record_digest}),
            "reviewed_query_count_by_stratum": {
                stratum: {label: 0 for label in _LABELS}
                for stratum in _STRATA},
            "selection_count_by_condition_and_stratum": {
                condition: {stratum: 0 for stratum in _STRATA}
                for condition in _CONDITIONS},
            "selected_label_count_by_condition_and_stratum": {
                condition: {stratum: {label: 0 for label in _LABELS}
                    for stratum in _STRATA}
                for condition in _CONDITIONS},
        }
    reviewed_pair_counts = {
        stratum: {label: 0 for label in _LABELS}
        for stratum in _STRATA}
    selected_pair_counts = {
        condition: {stratum: {label: 0 for label in _LABELS}
            for stratum in _STRATA}
        for condition in _CONDITIONS}
    for index, annotation in enumerate(annotation_rows):
        stratum = strata[index]
        partition = _complete_record_labels(annotation["record_labels"],
            records=manifest_records)
        for label in _LABELS:
            reviewed_pair_counts[stratum][label] += len(partition[label])
            for condition in _CONDITIONS:
                selected_pair_counts[condition][stratum][label] += len(
                    partition[label].intersection(
                        selected_by_query[index][condition]))
        labels = {record_id: label for label, record_ids in partition.items()
            for record_id in record_ids.intersection(selected_ids)}
        for record_id in selected_ids:
            record_counts[record_id]["reviewed_query_count_by_stratum"][
                stratum][labels[record_id]] += 1
            for condition in _CONDITIONS:
                if record_id in selected_by_query[index][condition]:
                    record_counts[record_id][
                        "selection_count_by_condition_and_stratum"][
                            condition][stratum] += 1
                    record_counts[record_id][
                        "selected_label_count_by_condition_and_stratum"][
                            condition][stratum][labels[record_id]] += 1

    records = sorted(record_counts.values(), key=lambda row:
        row["record_reference_digest"])
    selection_label_counts = {}
    for stratum in _STRATA:
        by_condition = {}
        for condition in _CONDITIONS:
            selected = selected_pair_counts[condition][stratum]
            reviewed = reviewed_pair_counts[stratum]
            if any(selected[label] > reviewed[label] for label in _LABELS):
                raise ValueError("retrieval_record_evidence_selection_exceeds_reviewed")
            by_condition[condition] = {
                "selected_record_query_pair_count_by_label": dict(selected),
                "not_selected_record_query_pair_count_by_label": {
                    label: reviewed[label] - selected[label]
                    for label in _LABELS},
            }
        selection_label_counts[stratum] = {
            "reviewed_record_query_pair_count_by_label": dict(
                reviewed_pair_counts[stratum]),
            "by_condition": by_condition,
        }
    summary = {
        "schema_version": SCHEMA_VERSION,
        "cohort_id": cohort.get("cohort_id"),
        "cohort_digest": cohort_digest,
        "history_state_digest": cohort.get("history_state_digest"),
        "corpus_manifest_digest": manifest_digest,
        "annotation_digest": annotation_digest,
        "evaluation_digest": evaluation_digest,
        "reviewed_query_count": len(question_digests),
        "corpus_record_count": len(manifest_records),
        "selected_record_count": len(records),
        "selection_label_counts_by_stratum": selection_label_counts,
        "selection_comparison_gate_status": gate.get("status"),
        "interpretation": {
            "evidence_type": "descriptive_selection_and_review_label_association",
            "causal_effect_established": False,
            "inferential_statistics_performed": False,
            "memory_utility_established": False,
            "learning_established": False,
            "retention_or_promotion_authority": False,
            "live_memory_writeback": False,
            "required_context": "interpret_counts_within_each_query_stratum",
            "record_level_details_include_only_selected_records": True,
            "aggregate_unselected_relevant_pairs_included": True,
        },
        "records": records,
        "authority": False,
    }
    return {**summary, "summary_digest": digest_payload(summary)}


__all__ = ["summarize_retrieval_record_evidence"]
